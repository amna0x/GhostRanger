"""Behavioral baseline — learns what is normal for an endpoint over time.

Built for Phase 4. The detector falsely flags developer activity because
it judges every event in isolation. The baseline solves this by recording
per-endpoint observations of:

- active hours (which hours of day actually see activity)
- common tools (executable basenames frequently spawned)
- common ports (listening ports the user routinely opens)
- command frequency (how often each action_type occurs)

After enough observations have been gathered (`MIN_LEARN_EVENTS`), the
baseline can answer `is_within_baseline(event)`, which downstream code
uses to mark the event as safe-dev so trust impact is heavily damped.

This is NOT a security classifier. It does not decide "good" vs "bad".
It only decides "this looks like the user's usual rhythm" — explicit
suspicious actions (encoded PowerShell, firewall_disable, etc.) are
already excluded by the rule engine before this is consulted.

Persistence: in-memory only. Project scope is single-process FYP demo;
when we ship to multi-host the baseline can be backed by storage/.
"""
from __future__ import annotations

import threading
import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any

# Tunables — small numbers because FYP demos won't run for days.
MIN_LEARN_EVENTS = 25       # below this, baseline is unconfident → returns False
RECENT_ACTION_WINDOW = 200  # rolling sample size for action frequency
COMMON_TOOL_THRESHOLD = 3   # at least 3 sightings to count as "common"
COMMON_PORT_THRESHOLD = 2

# Hours of day that are NEVER considered baseline-quiet, regardless of
# observed activity — these are still rare enough that we don't want the
# learner to relax solely on past 03:00 sessions.
ALWAYS_OFF_HOURS = {2, 3, 4}

# Action types we never consider "baseline-safe" even if the user does
# them every day. Suspicious-by-nature signals must always be evaluated.
NEVER_BASELINE = {
    "encoded_command",
    "credential_dumping",
    "privilege_escalation",
    "firewall_disable",
    "antivirus_disable",
    "persistence_attempt",
    "service_creation",
    "scheduled_task",
    "remote_shell",
    "mass_deletion",
}


@dataclass
class EndpointBaseline:
    device_id: str
    user_id: str = ""
    events_seen: int = 0
    started_at: float = field(default_factory=time.time)
    active_hours: Counter = field(default_factory=Counter)        # hour → count
    actions: Counter = field(default_factory=Counter)             # action_type → count
    tools: Counter = field(default_factory=Counter)               # exe basename → count
    ports: Counter = field(default_factory=Counter)               # port → count
    recent_actions: deque = field(default_factory=lambda: deque(maxlen=RECENT_ACTION_WINDOW))

    def observe(self, event: dict[str, Any]) -> None:
        self.events_seen += 1
        ts = event.get("timestamp")
        hour = _hour_from_ts(ts)
        if hour is not None:
            self.active_hours[hour] += 1
        vec = event.get("feature_vector") or {}
        action = (vec.get("action_type") or event.get("event_type") or "").lower()
        if action:
            self.actions[action] += 1
            self.recent_actions.append(action)
        meta = event.get("metadata") or {}
        exe = (meta.get("process_name") or meta.get("new_image") or "").lower()
        if exe:
            base = exe.replace("/", "\\").rsplit("\\", 1)[-1]
            if base:
                self.tools[base] += 1
        port = meta.get("port") or event.get("port")
        try:
            if port is not None:
                self.ports[int(port)] += 1
        except (TypeError, ValueError):
            pass

    # ------------------------------------------------------------------
    # Queries used by the detector / rule engine.
    # ------------------------------------------------------------------
    @property
    def confident(self) -> bool:
        return self.events_seen >= MIN_LEARN_EVENTS

    def is_active_hour(self, hour: int | None) -> bool:
        if hour is None:
            return False
        if hour in ALWAYS_OFF_HOURS:
            return False
        # Hours that account for at least 5% of seen activity are "active".
        if not self.active_hours:
            return False
        share = self.active_hours[hour] / max(1, sum(self.active_hours.values()))
        return share >= 0.05

    def is_common_tool(self, exe: str | None) -> bool:
        if not exe:
            return False
        base = exe.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return self.tools.get(base, 0) >= COMMON_TOOL_THRESHOLD

    def is_common_port(self, port: int | str | None) -> bool:
        try:
            p = int(port) if port is not None else None
        except (TypeError, ValueError):
            return False
        if p is None:
            return False
        return self.ports.get(p, 0) >= COMMON_PORT_THRESHOLD

    def action_frequency(self, action: str) -> float:
        if not self.recent_actions:
            return 0.0
        return self.recent_actions.count(action) / len(self.recent_actions)

    def is_within_baseline(self, event: dict[str, Any]) -> bool:
        """Return True if the event matches the user's learned rhythm.

        Used by the trust engine to lower DEV_DAMPING_FACTOR further on
        truly routine actions, and by the rule engine to skip noisy
        rules that would otherwise fire on legitimate workflows.
        """
        if not self.confident:
            return False
        # Hard exits: events the analyst has ALREADY scored as risky must
        # never be silently absorbed by baseline. The detector calls this
        # before its own severity computation, but synthetic events from
        # the simulator carry severity via metadata — honour it.
        sev = (event.get("severity") or (event.get("metadata") or {}).get("severity") or "").lower()
        if sev in {"high", "critical"}:
            return False
        meta = event.get("metadata") or {}
        if meta.get("is_dangerous"):
            return False
        # Synthetic anomaly events carry an explicit `anomaly` flag —
        # never treat them as baseline.
        if meta.get("anomaly") or meta.get("is_anomaly"):
            return False
        vec = event.get("feature_vector") or {}
        action = (vec.get("action_type") or event.get("event_type") or "").lower()
        if action in NEVER_BASELINE:
            return False
        ts = event.get("timestamp")
        hour = _hour_from_ts(ts)
        if hour is not None and not self.is_active_hour(hour):
            return False
        exe = meta.get("process_name") or meta.get("new_image")
        port = meta.get("port") or event.get("port")
        # If process or port is provided, require it to be in the
        # learned set. If neither is provided, baseline is satisfied
        # solely by hour + frequency check above.
        if exe and not self.is_common_tool(exe):
            return False
        if port and not self.is_common_port(port):
            return False
        # Frequency floor: at least 3% of recent activity must match.
        if action and self.action_frequency(action) < 0.03:
            return False
        return True

    def to_dict(self) -> dict[str, Any]:
        total = sum(self.active_hours.values()) or 1
        return {
            "device_id": self.device_id,
            "user_id": self.user_id,
            "events_seen": self.events_seen,
            "confident": self.confident,
            "started_at": self.started_at,
            "top_hours": [
                {"hour": h, "share": round(c / total, 3)}
                for h, c in self.active_hours.most_common(6)
            ],
            "top_actions": self.actions.most_common(6),
            "top_tools": self.tools.most_common(6),
            "top_ports": self.ports.most_common(6),
        }


class BaselineRegistry:
    """Holds one EndpointBaseline per device. Thread-safe single lock."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._baselines: dict[str, EndpointBaseline] = {}

    def get(self, device_id: str) -> EndpointBaseline:
        with self._lock:
            b = self._baselines.get(device_id)
            if b is None:
                b = EndpointBaseline(device_id=device_id)
                self._baselines[device_id] = b
            return b

    def observe(self, event: dict[str, Any]) -> EndpointBaseline | None:
        device_id = event.get("device_id") or event.get("endpoint_id")
        if not device_id:
            return None
        b = self.get(device_id)
        with self._lock:
            if not b.user_id:
                b.user_id = event.get("user_id") or event.get("username") or ""
            b.observe(event)
        return b

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [b.to_dict() for b in self._baselines.values()]

    def reset(self) -> None:
        with self._lock:
            self._baselines.clear()


def _hour_from_ts(ts: Any) -> int | None:
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        try:
            from datetime import datetime
            return datetime.fromtimestamp(float(ts)).hour
        except Exception:
            return None
    s = str(ts)
    # "2026-05-09T14:23:01.123456"
    if "T" in s and len(s) >= 13:
        hh = s[11:13]
        if hh.isdigit():
            return int(hh)
    return None


registry = BaselineRegistry()
