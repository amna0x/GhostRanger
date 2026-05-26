"""Cooperative registry of in-flight SOC admin actions.

The SOC admin routes (disable/enable user, kill process) spawn `net.exe` or
otherwise touch the local OS. Those spawns get captured by telemetry's psutil
poll and the Windows EventLog 4688 reader, which would normally classify
`net user X /active:no` as a privilege-escalation-adjacent event and drop the
analyst's own trust score.

This registry lets the admin routes mark the command they are about to run as
analyst-initiated. Telemetry queries the registry before classification and
turns matched spawns into `soc_admin_action` events so they:

1. don't bleed trust off the analyst, and
2. still show up in the timeline tagged as deliberate containment activity.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class _Pending:
    signature: str
    expires_at: float
    label: str


class AdminPendingRegistry:
    """Thread-safe TTL set of upcoming admin spawns."""

    def __init__(self, ttl_sec: float = 8.0) -> None:
        self._lock = threading.Lock()
        self._items: list[_Pending] = []
        self._ttl = ttl_sec

    def mark(self, signature: str, label: str = "soc_admin_action") -> None:
        sig = (signature or "").lower().strip()
        if not sig:
            return
        with self._lock:
            self._prune_locked()
            self._items.append(_Pending(signature=sig, expires_at=time.time() + self._ttl, label=label))

    def consume(self, cmdline: str) -> str | None:
        """Return the admin-action label if the cmdline matches an in-flight
        admin spawn, else None. Matching items are removed."""
        if not cmdline:
            return None
        text = cmdline.lower()
        with self._lock:
            self._prune_locked()
            for i, item in enumerate(self._items):
                if item.signature in text:
                    self._items.pop(i)
                    return item.label
        return None

    def peek(self, cmdline: str) -> str | None:
        """Non-destructive variant of consume — useful when both telemetry and
        the eventlog reader may see the same spawn within the TTL window."""
        if not cmdline:
            return None
        text = cmdline.lower()
        with self._lock:
            self._prune_locked()
            for item in self._items:
                if item.signature in text:
                    return item.label
        return None

    def _prune_locked(self) -> None:
        now = time.time()
        self._items = [i for i in self._items if i.expires_at > now]


registry = AdminPendingRegistry()
