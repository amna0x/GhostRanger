"""Incident engine — groups correlated suspicious events into Incident
objects with timeline, MITRE tags, and recommended actions.

Phase 7. The legacy detector emits isolated alerts; an analyst is left
piecing the story together by hand. Real SOC products (Falcon / Sentinel /
Splunk) raise *incidents* — multi-event narratives with severity rolled
up from constituents and a single status the analyst can triage.

Design:
- An incident is keyed by (device_id, family). `family` is a coarse class:
    * "powershell_abuse"      → encoded_command, suspicious script blocks
    * "privilege_escalation"  → priv-esc, token elevation, antivirus_disable
    * "persistence"           → service_creation, scheduled_task,
                                persistence_attempt, registry runs
    * "network_intrusion"     → remote_shell, suspicious_port, firewall_disable
    * "data_loss"             → mass_deletion, file_download of sensitive
    * "credential_attack"     → credential_dumping, repeated login fail
- Events that flow in via `observe()` are matched to a family. If an open
  incident for (device_id, family) exists, the event is appended to its
  timeline; otherwise a new incident is opened.
- Incident severity is the highest severity among its events.
- Incidents auto-close after `IDLE_CLOSE_SEC` of no new evidence.
- MITRE tags are derived from family (best-effort coarse mapping; richer
  tagging can come later from rule_engine annotations).
"""
from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable

IDLE_CLOSE_SEC = 180.0  # 3 minutes of quiet → auto-close
MAX_TIMELINE = 80
MAX_INCIDENTS = 200

SEVERITY_RANK = {
    "informational": 0,
    "low": 1,
    "medium": 2,
    "suspicious": 2,
    "high": 3,
    "critical": 4,
}

FAMILY_DEFINITIONS = {
    "powershell_abuse": {
        "title": "PowerShell Abuse",
        "actions": {"encoded_command", "command_exec"},
        "summary": "Encoded or obfuscated PowerShell activity observed.",
        "mitre": ["T1059.001", "T1027"],
        "recommended_actions": [
            "Review the decoded script blocks below before clearing the alert.",
            "If the script came from a non-developer process, isolate the host.",
            "Rotate the affected user's credentials if the script touched secrets.",
        ],
    },
    "privilege_escalation": {
        "title": "Privilege Escalation Attempt",
        "actions": {"privilege_escalation", "antivirus_disable"},
        "summary": "Process attempted to elevate privileges or disable host security controls.",
        "mitre": ["T1068", "T1562.001"],
        "recommended_actions": [
            "Confirm whether the user has a sanctioned admin window.",
            "Check parent process — Office spawning admin tools is high signal.",
            "Re-enable any tampered defender / firewall rule and re-image if uncertain.",
        ],
    },
    "persistence": {
        "title": "Persistence Mechanism",
        "actions": {"service_creation", "scheduled_task", "persistence_attempt"},
        "summary": "New autostart / persistence artefact was created.",
        "mitre": ["T1543", "T1547", "T1053.005"],
        "recommended_actions": [
            "Inspect the created service / task / registry run key.",
            "Compare hash of the binary to known-good baseline.",
            "Remove the artefact unless owned by sanctioned change ticket.",
        ],
    },
    "network_intrusion": {
        "title": "Suspicious Network Activity",
        "actions": {"remote_shell", "firewall_disable", "firewall_rule_change", "port_open"},
        "summary": "Remote shell, suspicious outbound port, or firewall change observed.",
        "mitre": ["T1021", "T1562.004", "T1071"],
        "recommended_actions": [
            "Review destination IP reputation for the connections in this incident.",
            "Restore firewall posture and block the destination at the perimeter.",
            "Capture a memory dump if persistence may have already landed.",
        ],
    },
    "data_loss": {
        "title": "Possible Data Exfiltration",
        "actions": {"mass_deletion", "file_download"},
        "summary": "Bulk file activity that resembles exfiltration or destructive intent.",
        "mitre": ["T1485", "T1567"],
        "recommended_actions": [
            "Snapshot the impacted volume before any cleanup.",
            "Cross-check with DLP / cloud egress logs.",
            "Notify data owner and security lead — confirm whether sanctioned.",
        ],
    },
    "credential_attack": {
        "title": "Credential Attack",
        "actions": {"credential_dumping"},
        "summary": "Credential-dumping or token theft pattern detected.",
        "mitre": ["T1003", "T1552"],
        "recommended_actions": [
            "Force credential rotation for the affected account.",
            "Review domain controllers for related lsass access.",
            "Hunt for lateral movement using the stolen credentials.",
        ],
    },
}


def _classify_family(event: dict[str, Any]) -> str | None:
    action = (event.get("event_type") or
              (event.get("feature_vector") or {}).get("action_type") or "").lower()
    if not action:
        return None
    for family, defn in FAMILY_DEFINITIONS.items():
        if action in defn["actions"]:
            return family
    return None


@dataclass
class Incident:
    incident_id: str
    family: str
    title: str
    affected_endpoint: str
    hostname: str
    user_id: str
    severity: str = "medium"
    summary: str = ""
    mitre_tags: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    timeline: deque = field(default_factory=lambda: deque(maxlen=MAX_TIMELINE))
    closed: bool = False
    closed_at: float | None = None
    ai_summary: str | None = None

    @property
    def event_count(self) -> int:
        return len(self.timeline)

    def append(self, event: dict[str, Any]) -> None:
        self.timeline.append({
            "event_id": event.get("event_id"),
            "timestamp": event.get("timestamp"),
            "action": event.get("event_type"),
            "severity": event.get("severity"),
            "status": event.get("status"),
            "reasons": (event.get("reasons") or [])[:3],
            "command": (event.get("metadata") or {}).get("command"),
        })
        self.last_seen = time.time()
        # Roll up severity (max-of)
        sev = (event.get("severity") or "low").lower()
        if SEVERITY_RANK.get(sev, 0) > SEVERITY_RANK.get(self.severity, 0):
            self.severity = sev

    def to_dict(self) -> dict[str, Any]:
        return {
            "incident_id": self.incident_id,
            "family": self.family,
            "title": self.title,
            "affected_endpoint": self.affected_endpoint,
            "hostname": self.hostname,
            "user_id": self.user_id,
            "severity": self.severity,
            "summary": self.summary,
            "mitre_tags": list(self.mitre_tags),
            "recommended_actions": list(self.recommended_actions),
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "event_count": self.event_count,
            "timeline": list(self.timeline),
            "closed": self.closed,
            "closed_at": self.closed_at,
            "ai_summary": self.ai_summary,
        }


class IncidentEngine:
    def __init__(self, idle_close_sec: float = IDLE_CLOSE_SEC) -> None:
        self.idle_close_sec = idle_close_sec
        self._lock = threading.Lock()
        # (device_id, family) → currently-open incident
        self._open: dict[tuple[str, str], Incident] = {}
        # All incidents (open + closed), bounded
        self._history: deque[Incident] = deque(maxlen=MAX_INCIDENTS)

    # ------------------------------------------------------------------
    # Ingest
    # ------------------------------------------------------------------
    def observe(self, event: dict[str, Any]) -> Incident | None:
        if event.get("suppressed"):
            return None
        family = _classify_family(event)
        if family is None:
            return None
        device_id = event.get("device_id") or "_"
        key = (device_id, family)
        with self._lock:
            self._maybe_close_idle_locked()
            inc = self._open.get(key)
            if inc is None:
                defn = FAMILY_DEFINITIONS[family]
                inc = Incident(
                    incident_id=str(uuid.uuid4()),
                    family=family,
                    title=defn["title"],
                    affected_endpoint=event.get("hostname") or device_id,
                    hostname=event.get("hostname") or "",
                    user_id=event.get("user_id") or "",
                    summary=defn["summary"],
                    mitre_tags=list(defn["mitre"]),
                    recommended_actions=list(defn["recommended_actions"]),
                )
                self._open[key] = inc
                self._history.append(inc)
            inc.append(event)
            return inc

    # ------------------------------------------------------------------
    # Auto-close (called on every observe + on snapshot read)
    # ------------------------------------------------------------------
    def _maybe_close_idle_locked(self) -> None:
        now = time.time()
        to_close = [k for k, inc in self._open.items() if (now - inc.last_seen) > self.idle_close_sec]
        for k in to_close:
            inc = self._open.pop(k)
            inc.closed = True
            inc.closed_at = now

    # ------------------------------------------------------------------
    # Read API
    # ------------------------------------------------------------------
    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            self._maybe_close_idle_locked()
            # Newest first.
            return [inc.to_dict() for inc in sorted(self._history, key=lambda i: i.last_seen, reverse=True)]

    def get(self, incident_id: str) -> Incident | None:
        with self._lock:
            for inc in self._history:
                if inc.incident_id == incident_id:
                    return inc
            return None

    def open_incidents(self) -> list[Incident]:
        with self._lock:
            self._maybe_close_idle_locked()
            return list(self._open.values())

    def reset(self) -> None:
        with self._lock:
            self._open.clear()
            self._history.clear()


# Module-level singleton — used by app_context.
engine = IncidentEngine()
