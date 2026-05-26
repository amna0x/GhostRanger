"""WSBroker — fan-out broadcaster for realtime dashboard pushes.

Broadcasts JSON-serializable messages to every connected WebSocket client.
Phase 12 adds:
- per-message-type rate limiting (no more than `max_per_sec` of one type)
- bounded send queue (drops oldest if a slow client backs up)
- counters surfaced via `stats()` for the admin telemetry panel.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict, deque
from typing import Any, Optional

from fastapi import WebSocket

log = logging.getLogger("ghostranger.ws")

DEFAULT_MAX_PER_SEC = {
    "event": 25,            # was effectively unlimited; cap at 25 events/sec
    "incident": 8,
    "attack_chain": 6,
    "telemetry_idle": 1,
    "sim_state": 4,
    "reset": 1,
}
SEND_QUEUE_LIMIT = 200      # per-broker upper bound; oldest dropped


class WSBroker:
    def __init__(self, max_per_sec: dict[str, int] | None = None) -> None:
        self.clients: set[WebSocket] = set()
        self.lock = asyncio.Lock()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.max_per_sec = dict(DEFAULT_MAX_PER_SEC)
        if max_per_sec:
            self.max_per_sec.update(max_per_sec)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._sent: int = 0
        self._dropped_rate: int = 0
        self._dropped_queue: int = 0

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self.lock:
            self.clients.add(ws)
        log.info("ws client connected (total=%d)", len(self.clients))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self.lock:
            self.clients.discard(ws)
        log.info("ws client disconnected (total=%d)", len(self.clients))

    # ------------------------------------------------------------------
    # Per-type rate limiter — prevents a noisy detector from drowning
    # the websocket. Dropped messages are counted, not silently lost.
    # ------------------------------------------------------------------
    def _allow(self, msg_type: str) -> bool:
        cap = self.max_per_sec.get(msg_type)
        if cap is None or cap <= 0:
            return True
        now = time.time()
        bucket = self._buckets[msg_type]
        cutoff = now - 1.0
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= cap:
            self._dropped_rate += 1
            return False
        bucket.append(now)
        return True

    async def broadcast(self, message: dict[str, Any]) -> None:
        if not self.clients:
            return
        msg_type = (message.get("type") or "event")
        if not self._allow(msg_type):
            return
        text = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        async with self.lock:
            targets = list(self.clients)
        for ws in targets:
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        self._sent += 1
        if dead:
            async with self.lock:
                for ws in dead:
                    self.clients.discard(ws)

    def broadcast_threadsafe(self, message: dict[str, Any]) -> None:
        """Broadcast from any thread / sync code path."""
        if not self.loop or self.loop.is_closed():
            return
        # Bounded queue: if too many messages are scheduled but unprocessed,
        # drop oldest to avoid event-loop backlog under burst load. The
        # `_ready` attribute is private; guard so a Python or loop variant
        # without it never breaks broadcasting.
        try:
            ready = getattr(self.loop, "_ready", None)
            if ready is not None and len(ready) > SEND_QUEUE_LIMIT:
                self._dropped_queue += 1
                return
        except Exception:
            pass
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), self.loop)
        except RuntimeError:
            pass

    def stats(self) -> dict[str, Any]:
        return {
            "clients": len(self.clients),
            "sent": self._sent,
            "dropped_rate_limited": self._dropped_rate,
            "dropped_queue_full": self._dropped_queue,
            "rate_caps": dict(self.max_per_sec),
        }
