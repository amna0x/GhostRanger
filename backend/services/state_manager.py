"""StateManager — single source of truth for runtime SOC state.

Owns per-user trust, rolling activity, alerts, and helpers for resetting state
cleanly. ThreatDetector and SimController hold a reference to one instance.
Any reset now wipes here, eliminating ghost-state persistence bugs.
"""
from __future__ import annotations

from collections import Counter, deque
from datetime import datetime
from threading import Lock
from typing import Any, Iterable

from backend.config import (
    ACTIVITY_LIMIT,
    ALERTS_LIMIT,
    USER_HISTORY_LIMIT,
)
from backend.core.telemetry.endpoints import registry as endpoint_registry


class StateManager:
    def __init__(self) -> None:
        self.lock = Lock()
        self.session_started_at: str = datetime.now().isoformat()
        self.user_history: dict[str, deque] = {}
        self.user_trust: dict[str, float] = {}
        self.user_start_trust: dict[str, float] = {}
        self.locked_users: set[str] = set()
        self.alerts: deque = deque(maxlen=ALERTS_LIMIT)
        self.activity: deque = deque(maxlen=ACTIVITY_LIMIT)
        self.action_counter: Counter[str] = Counter()
        self.file_history: deque = deque(maxlen=ACTIVITY_LIMIT)
        self.firewall_events: deque = deque(maxlen=ACTIVITY_LIMIT)
        self.attack_chains: deque = deque(maxlen=64)
        self.recent_correlation_window: deque = deque(maxlen=400)

    def ensure_user(self, user_id: str) -> None:
        if user_id not in self.user_history:
            self.user_history[user_id] = deque(maxlen=USER_HISTORY_LIMIT)
        if user_id not in self.user_trust:
            self.user_trust[user_id] = 100.0
            self.user_start_trust[user_id] = 100.0

    def set_users(self, user_ids: Iterable[str]) -> None:
        for uid in user_ids:
            self.ensure_user(uid)

    def reset(self, keep_users: list[str] | None = None) -> None:
        with self.lock:
            self.session_started_at = datetime.now().isoformat()
            self.user_history.clear()
            self.user_trust.clear()
            self.user_start_trust.clear()
            self.locked_users.clear()
            self.alerts.clear()
            self.activity.clear()
            self.file_history.clear()
            self.firewall_events.clear()
            self.action_counter.clear()
            self.attack_chains.clear()
            self.recent_correlation_window.clear()
            if keep_users:
                for uid in keep_users:
                    self.ensure_user(uid)

    def record_activity(self, result: dict[str, Any]) -> None:
        action = (result.get("feature_vector") or {}).get("action_type", "")
        self.activity.appendleft(result)
        self.action_counter[action] += 1
        if action.startswith("firewall") or action == "port_open":
            self.firewall_events.appendleft(result)
        if action in {"file_create", "file_modify", "file_delete", "file_download"}:
            self.file_history.appendleft(result)
        if result.get("status") and result["status"] != "Normal":
            self.alerts.appendleft(result)
        # Multi-endpoint roll-up — keeps fleet view in sync with reality.
        endpoint_registry.observe(result)

    def push_history(self, user_id: str, snapshot: dict[str, Any]) -> None:
        self.ensure_user(user_id)
        self.user_history[user_id].append(snapshot)

    def recent_for_user(self, user_id: str, limit: int = 12) -> list[dict[str, Any]]:
        return [e for e in list(self.activity) if e.get("user_id") == user_id][:limit]
