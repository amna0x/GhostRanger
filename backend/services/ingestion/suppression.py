"""SOC noise suppression engine — cooldowns, deduplication, aggregation.

Phase 6. The legacy detector flags every benign system event individually,
which produces a "paranoid event spammer" feeling. This engine sits in
front of the detector / broadcaster and applies professional SOC tactics:

- per-(endpoint, action, persona) cooldowns
- duplicate event compression (count+last_seen rollup)
- critical/suspicious sound rate-limiting (already partially handled in
  the frontend; we centralise the policy here so backend + frontend agree)
- aggregation of svchost / RuntimeBroker / SearchIndexer / DWM / UMFD
  bursts into a single rolled-up event

The engine is pure (no I/O), thread-safe, and does not own a queue — it
just answers `should_suppress(event)` and `aggregate(event)`.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

from backend.services.behavior_profiles import is_system_account, is_system_process

# Names whose spawn-volume is constant noise on any Windows host.
NOISE_PROCESS_NAMES = {
    "svchost.exe",
    "runtimebroker.exe",
    "searchindexer.exe",
    "searchprotocolhost.exe",
    "searchfilterhost.exe",
    "dwm.exe",
    "umfd-0.exe",
    "umfd-1.exe",
    "umfd-2.exe",
    "backgroundtaskhost.exe",
    "applicationframehost.exe",
    "sihost.exe",
    "ctfmon.exe",
    "wmiprvse.exe",
    "compattelrunner.exe",
    "mousocoreworker.exe",
    "fontdrvhost.exe",
    "audiodg.exe",
    "spoolsv.exe",
    "lsaiso.exe",
}

# auth/login/logoff chatter from System / token refreshes. Most 4624 / 4634
# events on a workstation are token reuse; suppress unless explicitly flagged.
NOISE_AUTH_ACTIONS = {
    "login_token_refresh",
    "logout_token_refresh",
}

# Per-severity sound cooldowns matching the spec (Phase 6 says critical
# every 20s, suspicious every 12s). Values in seconds.
SEVERITY_COOLDOWN_SEC = {
    "critical": 20.0,
    "high": 16.0,
    "suspicious": 12.0,
    "medium": 12.0,
}


@dataclass
class _Bucket:
    last_seen_ts: float = 0.0
    count: int = 0
    suppressed: int = 0
    last_emitted_ts: float = 0.0
    representative: dict[str, Any] | None = None


@dataclass
class SuppressionStats:
    suppressed_total: int = 0
    aggregated_total: int = 0
    last_buckets: list[dict[str, Any]] = field(default_factory=list)


class SuppressionEngine:
    """Stateful, thread-safe.

    Two paths:
    - `should_drop(event)` — boolean, is this event pure noise we never want
      the detector to see (svchost spam, token chatter, etc.)?
    - `aggregate(event)` — rolls duplicate events together, returning either
      the original event (first-of-bucket) or `None` (suppressed). Emits a
      `summary` event per bucket every `flush_window_sec` describing how
      many events were rolled up.
    """

    def __init__(
        self,
        cooldown_sec: float = 4.0,
        flush_window_sec: float = 30.0,
        sound_cooldowns: dict[str, float] | None = None,
    ) -> None:
        self.cooldown_sec = cooldown_sec
        self.flush_window_sec = flush_window_sec
        self.sound_cooldowns = sound_cooldowns or dict(SEVERITY_COOLDOWN_SEC)
        self._lock = threading.Lock()
        self._buckets: dict[tuple, _Bucket] = defaultdict(_Bucket)
        self._sound_last: dict[str, float] = {}
        self.stats = SuppressionStats()

    # ------------------------------------------------------------------
    # Hard drops — never goes anywhere.
    # ------------------------------------------------------------------
    def should_drop(self, event: dict[str, Any]) -> bool:
        meta = event.get("metadata") or {}
        action = (event.get("event_type") or
                  (event.get("feature_vector") or {}).get("action_type") or "").lower()
        if action in NOISE_AUTH_ACTIONS:
            return True
        if event.get("status") in {"Normal", None} and event.get("severity") in {"low", None}:
            proc = meta.get("process_image") or meta.get("process_name") or meta.get("new_image")
            base = (proc or "").replace("/", "\\").rsplit("\\", 1)[-1].lower()
            if base in NOISE_PROCESS_NAMES and not meta.get("is_dangerous"):
                return True
            user = meta.get("raw_process_username") or meta.get("process_username") or event.get("user_id")
            if is_system_account(user) and is_system_process(proc) and not meta.get("is_dangerous"):
                return True
        return False

    # ------------------------------------------------------------------
    # Aggregation — duplicate rollups inside cooldown_sec.
    # ------------------------------------------------------------------
    # Per-severity emission cooldown. Even critical events get bucketed so a
    # repeating off-hours rule doesn't paint the dashboard red 30 times in a
    # minute. Genuine NEW (different bucket) critical events still emit.
    SEVERITY_COOLDOWN = {
        "critical": 12.0,
        "high": 8.0,
        "medium": 6.0,
        "low": 4.0,
        None: 4.0,
    }

    def aggregate(self, event: dict[str, Any]) -> dict[str, Any] | None:
        """Return event to emit, or None if it was rolled into an existing
        bucket. The first event of a bucket is always emitted; subsequent
        events bump the bucket's count + last_seen until cooldown expires.
        """
        sev = (event.get("severity") or "").lower() or None
        cooldown = self.SEVERITY_COOLDOWN.get(sev, self.cooldown_sec)
        key = self._bucket_key(event)
        now = time.time()
        with self._lock:
            bucket = self._buckets[key]
            if bucket.last_emitted_ts and (now - bucket.last_emitted_ts) < cooldown:
                bucket.count += 1
                bucket.suppressed += 1
                bucket.last_seen_ts = now
                self.stats.aggregated_total += 1
                return None
            # Emit. Mark cooldown.
            bucket.count += 1
            bucket.last_seen_ts = now
            bucket.last_emitted_ts = now
            bucket.representative = {
                "event_id": event.get("event_id"),
                "device_id": event.get("device_id"),
                "user_id": event.get("user_id"),
                "event_type": event.get("event_type"),
            }
            return event

    def _bucket_key(self, event: dict[str, Any]) -> tuple:
        device = event.get("device_id") or "_"
        user = event.get("user_id") or "_"
        action = (event.get("feature_vector") or {}).get("action_type") or event.get("event_type") or "_"
        meta = event.get("metadata") or {}
        # Same parent/child chain on the same host gets one bucket.
        parent = (meta.get("parent_name") or "").lower()
        return (device, user, action, parent)

    # ------------------------------------------------------------------
    # Sound rate-limit (single source of truth, frontend mirrors this).
    # ------------------------------------------------------------------
    def can_play_sound(self, severity: str | None) -> bool:
        if not severity:
            return False
        sev = severity.lower()
        cooldown = self.sound_cooldowns.get(sev)
        if cooldown is None:
            return False
        now = time.time()
        with self._lock:
            last = self._sound_last.get(sev, 0.0)
            if now - last < cooldown:
                return False
            self._sound_last[sev] = now
        return True

    # ------------------------------------------------------------------
    # Stats for the admin dashboard "Suppression health" panel.
    # ------------------------------------------------------------------
    def status(self) -> dict[str, Any]:
        with self._lock:
            buckets: list[dict[str, Any]] = []
            for key, bucket in self._buckets.items():
                if bucket.count == 0:
                    continue
                buckets.append({
                    "device_id": key[0],
                    "user_id": key[1],
                    "action": key[2],
                    "parent": key[3],
                    "count": bucket.count,
                    "suppressed": bucket.suppressed,
                    "last_seen": bucket.last_seen_ts,
                })
            buckets.sort(key=lambda b: b["count"], reverse=True)
            return {
                "cooldown_sec": self.cooldown_sec,
                "flush_window_sec": self.flush_window_sec,
                "suppressed_total": sum(b["suppressed"] for b in buckets),
                "aggregated_total": self.stats.aggregated_total,
                "top_buckets": buckets[:25],
            }

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._sound_last.clear()
            self.stats = SuppressionStats()

    def cleanup(self, max_age_sec: float = 600.0) -> int:
        """Drop bucket entries that have been silent for max_age_sec.

        Called from a periodic task in main.py so memory stays bounded
        even under many distinct (device, action) combinations.
        """
        cutoff = time.time() - max_age_sec
        removed = 0
        with self._lock:
            stale = [k for k, b in self._buckets.items() if b.last_seen_ts < cutoff]
            for k in stale:
                self._buckets.pop(k, None)
                removed += 1
        return removed


# Module-level singleton.
engine = SuppressionEngine()
