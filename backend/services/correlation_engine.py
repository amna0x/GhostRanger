

"""CorrelationEngine — detects multi-step attack chains.

Tracks recent suspicious events per user inside a rolling time window. When
combinations matching well-known attack patterns appear (e.g. off-hours login
+ firewall disable + sensitive file delete), it emits an attack-chain record.
The frontend renders this as a cinematic correlated-threat banner.
"""
from __future__ import annotations

import time
from typing import Any

CHAIN_PATTERNS = [
    {
        "name": "Insider Exfiltration Chain",
        "tags": {"login_time_deviation", "abnormal_file_change", "firewall_modification"},
        "explanation": "Off-hours access combined with sensitive file movement and firewall modification — classic insider exfiltration pattern.",
        "severity": "critical",
    },
    {
        "name": "Privilege Takeover Chain",
        "tags": {"privilege_escalation", "suspicious_command", "unusual_directory_access"},
        "explanation": "Account elevated privileges and ran suspicious commands while accessing sensitive directories.",
        "severity": "critical",
    },
    {
        "name": "Recon Burst Chain",
        "tags": {"burst_activity", "access_frequency", "model_deviation"},
        "explanation": "Rapid burst of activity with broad recon footprint and ML deviation. Possible automated probing.",
        "severity": "high",
    },
    {
        "name": "Network Tamper Chain",
        "tags": {"firewall_modification", "suspicious_command"},
        "explanation": "Firewall altered while suspicious commands ran. Active tampering with network defenses.",
        "severity": "high",
    },
]

WINDOW_SEC = 60.0


class CorrelationEngine:
    def __init__(self) -> None:
        # user_id -> list[(ts, rule_name, event_id, status)]
        self.user_window: dict[str, list[tuple[float, str, str, str]]] = {}
        self.chains: list[dict[str, Any]] = []

    def reset(self) -> None:
        self.user_window.clear()
        self.chains.clear()

    def observe(self, analysis: dict[str, Any]) -> dict[str, Any] | None:
        user_id = analysis.get("user_id") or "unknown"
        rules = analysis.get("rules") or []
        if not rules:
            return None
        now = time.time()
        window = self.user_window.setdefault(user_id, [])
        for r in rules:
            window.append((now, r["rule"], analysis.get("event_id", ""), analysis.get("status", "")))
        # prune old
        cutoff = now - WINDOW_SEC
        self.user_window[user_id] = [w for w in window if w[0] >= cutoff]
        active_tags = {w[1] for w in self.user_window[user_id]}
        for pattern in CHAIN_PATTERNS:
            if pattern["tags"].issubset(active_tags):
                chain = {
                    "name": pattern["name"],
                    "user_id": user_id,
                    "severity": pattern["severity"],
                    "explanation": pattern["explanation"],
                    "tags": sorted(pattern["tags"]),
                    "started_at": min(w[0] for w in self.user_window[user_id] if w[1] in pattern["tags"]),
                    "last_event_id": analysis.get("event_id"),
                    "trust_score": analysis.get("trust_score"),
                    "timestamp": analysis.get("timestamp"),
                }
                # de-dupe per (user, name) within window
                key = (user_id, pattern["name"])
                self.chains = [c for c in self.chains if (c["user_id"], c["name"]) != key]
                self.chains.append(chain)
                return chain
        return None

    def snapshot(self, limit: int = 20) -> list[dict[str, Any]]:
        return list(reversed(self.chains))[:limit]
