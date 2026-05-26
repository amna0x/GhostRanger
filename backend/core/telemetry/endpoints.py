"""Endpoint registry — multi-endpoint SOC model.

An Endpoint is a single monitored machine. Each event flowing through the
system carries a `device_id`, and the registry tracks all endpoints we
have seen. Trust score, health status, and telemetry rate are rolled up
per endpoint so the admin grid can show the SOC fleet at a glance.

Phase 2 wiring:
- TelemetryEngine registers itself as the local endpoint on startup.
- Detector + StateManager update last_seen + trust on every recorded event.
- A new `/endpoints` API serves the registry to the admin grid.

Phase 11 will switch the in-process registry for a multi-source view that
also accepts events from remote agents (Live + Hybrid mode).
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal

HealthStatus = Literal["online", "stale", "offline"]


@dataclass
class Endpoint:
    device_id: str
    hostname: str
    username: str
    ip_address: str = "127.0.0.1"
    os: str = "unknown"
    persona: str = "user"
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    events_observed: int = 0
    # Bounded deque of timestamps for telemetry-rate calculation.
    _event_times: deque = field(default_factory=lambda: deque(maxlen=120))
    trust_score: float = 100.0
    active_alerts: int = 0
    active_incidents: int = 0
    tags: list[str] = field(default_factory=list)

    # --- Health ---
    def health(self, now: float | None = None) -> HealthStatus:
        now = now or time.time()
        delta = now - self.last_seen
        if delta < 30:
            return "online"
        if delta < 180:
            return "stale"
        return "offline"

    # --- Telemetry rate (events / minute, smoothed over the last 60s) ---
    def telemetry_rate(self, window_sec: float = 60.0) -> float:
        if not self._event_times:
            return 0.0
        cutoff = time.time() - window_sec
        count = sum(1 for t in self._event_times if t >= cutoff)
        return round(count * (60.0 / window_sec), 2)

    # --- Mutation ---
    def touch(self, ts: float | None = None) -> None:
        ts = ts or time.time()
        self.last_seen = ts
        self.events_observed += 1
        self._event_times.append(ts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": self.username,
            "ip_address": self.ip_address,
            "os": self.os,
            "persona": self.persona,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "events_observed": self.events_observed,
            "telemetry_rate_per_min": self.telemetry_rate(),
            "trust_score": round(self.trust_score, 1),
            "active_alerts": self.active_alerts,
            "active_incidents": self.active_incidents,
            "health": self.health(),
            "tags": list(self.tags),
        }


class EndpointRegistry:
    """Thread-safe registry of every endpoint the SOC has observed.

    Read-mostly: TelemetryEngine writes once per ingest tick, the API reads
    on every dashboard refresh. A single lock is sufficient at FYP scale.
    """

    # Containment tags that represent an analyst decision about the OS
    # account itself, not transient telemetry. They MUST survive a registry
    # reset, a re-evaluation, and telemetry re-registration — otherwise the
    # "Re-enable Account" button silently reverts to "Disable" after a
    # screen-lock / user-switch while analysis is running.
    _STICKY_TAGS = ("disabled", "deleted", "quarantined")

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._endpoints: dict[str, Endpoint] = {}
        # Durable, reset-proof account state keyed by lowercased username.
        self._disabled_users: set[str] = set()

    # --- Durable account containment state ---
    def set_account_disabled(self, username: str, disabled: bool) -> None:
        u = (username or "").strip().lower()
        if not u:
            return
        with self._lock:
            if disabled:
                self._disabled_users.add(u)
            else:
                self._disabled_users.discard(u)
            for ep in self._endpoints.values():
                if ep.username.lower() == u:
                    if disabled and "disabled" not in ep.tags:
                        ep.tags.append("disabled")
                    if not disabled and "disabled" in ep.tags:
                        ep.tags.remove("disabled")

    def is_account_disabled(self, username: str) -> bool:
        return (username or "").strip().lower() in self._disabled_users

    def _apply_sticky_locked(self, ep: Endpoint) -> None:
        if ep.username.lower() in self._disabled_users and "disabled" not in ep.tags:
            ep.tags.append("disabled")

    # --- Registration ---
    def register(
        self,
        device_id: str,
        hostname: str,
        username: str,
        *,
        ip_address: str = "127.0.0.1",
        os: str = "unknown",
        persona: str = "user",
        tags: Iterable[str] = (),
    ) -> Endpoint:
        with self._lock:
            ep = self._endpoints.get(device_id)
            if ep is None:
                ep = Endpoint(
                    device_id=device_id,
                    hostname=hostname,
                    username=username,
                    ip_address=ip_address,
                    os=os,
                    persona=persona,
                    tags=list(tags),
                )
                self._endpoints[device_id] = ep
            else:
                ep.hostname = hostname
                ep.username = username
                ep.ip_address = ip_address
                ep.os = os
                ep.persona = persona
                if tags:
                    # Merge — never drop sticky containment tags (a re-observed
                    # `net user X /add` used to clobber a 'disabled' tag here).
                    preserved = [t for t in ep.tags if t in self._STICKY_TAGS]
                    merged = list(dict.fromkeys([*preserved, *tags]))
                    ep.tags = merged
            self._apply_sticky_locked(ep)
            return ep

    # --- Per-event update ---
    def observe(self, event: dict[str, Any]) -> Endpoint | None:
        device_id = event.get("device_id") or event.get("endpoint_id")
        if not device_id:
            return None
        with self._lock:
            ep = self._endpoints.get(device_id)
            if ep is None:
                ep = Endpoint(
                    device_id=device_id,
                    hostname=event.get("hostname") or device_id,
                    username=event.get("username") or event.get("user_id") or "unknown",
                )
                self._endpoints[device_id] = ep
            self._apply_sticky_locked(ep)
            ep.touch()
            status = (event.get("status") or "").lower()
            if status and status not in {"normal", "info", "informational"}:
                ep.active_alerts = min(ep.active_alerts + 1, 9999)
            return ep

    # --- Bulk update from external scoring ---
    def update_trust(self, device_id: str, trust: float) -> None:
        with self._lock:
            ep = self._endpoints.get(device_id)
            if ep:
                ep.trust_score = max(0.0, min(100.0, float(trust)))

    def set_active_incidents(self, device_id: str, count: int) -> None:
        with self._lock:
            ep = self._endpoints.get(device_id)
            if ep:
                ep.active_incidents = max(0, int(count))

    def acknowledge_alerts(self, device_id: str) -> None:
        with self._lock:
            ep = self._endpoints.get(device_id)
            if ep:
                ep.active_alerts = 0

    # --- Read ---
    def get(self, device_id: str) -> Endpoint | None:
        with self._lock:
            return self._endpoints.get(device_id)

    def all(self) -> list[Endpoint]:
        with self._lock:
            return list(self._endpoints.values())

    def snapshot(self) -> list[dict[str, Any]]:
        return [ep.to_dict() for ep in self.all()]

    def reset(self) -> None:
        # Endpoints are transient and rebuilt on the next ingest. The analyst's
        # disable decision is NOT — keep _disabled_users so the containment
        # state survives a re-evaluation / state refresh.
        with self._lock:
            self._endpoints.clear()

    # --- Targeted removal ---
    def deregister_by_user(self, hostname: str, username: str) -> int:
        """Remove all endpoint rows matching (hostname, username). Used when
        a local OS account is observed as deleted via `net user X /delete`.
        Returns the number of rows removed."""
        removed = 0
        target = (username or "").lower()
        host = (hostname or "").lower()
        with self._lock:
            doomed = [
                dev for dev, ep in self._endpoints.items()
                if ep.username.lower() == target and ep.hostname.lower() == host
            ]
            for dev in doomed:
                self._endpoints.pop(dev, None)
                removed += 1
        return removed


# Module-level singleton — there is exactly one registry per process.
registry = EndpointRegistry()
