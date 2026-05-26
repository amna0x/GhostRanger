"""SimController — async simulation + live monitoring engine.

Two distinct modes:
- Demo Mode / Enterprise Simulation: synthesized events on a fixed cadence,
  optionally replaying an active dataset.
- Live Monitoring Mode: drives TelemetryEngine, polls real local signals,
  and ONLY emits events when telemetry produced one. No fake fallback.

The Live mode loop runs continuously until stop() is called — no hidden
duration timeout silently shutting it off.
"""
from __future__ import annotations

import asyncio
import copy
import logging
import time
import uuid
from datetime import datetime
from random import Random
from typing import Any

from backend.config import (
    DEMO_COMPROMISED_USER,
    DEMO_DEFAULT_SEED,
    DEMO_STAGE_TIMINGS,
    RANDOM_STATE,
    SIM_DEFAULT_DURATION_SEC,
    SIM_DEFAULT_TICK_MS,
    SIM_RAMP_END_PCT,
    SIM_RAMP_START_PCT,
    SYSTEM_MODES,
)
from backend.services.detector import ThreatDetector
from backend.services.risk_intel import RiskIntel
from backend.services.telemetry_engine import TelemetryEngine
from backend.simulation.generator import generate_one_event


log = logging.getLogger("ghostranger.sim")


class SimController:
    def __init__(
        self,
        detector: ThreatDetector,
        risk_intel: RiskIntel,
        telemetry: TelemetryEngine | None = None,
        broadcaster=None,
    ) -> None:
        self.detector = detector
        self.risk_intel = risk_intel
        self.telemetry = telemetry or TelemetryEngine()
        self.broadcaster = broadcaster
        self.task: asyncio.Task | None = None
        self.started_at: float | None = None
        self.duration_sec: float = 0.0
        self.tick_ms: int = SIM_DEFAULT_TICK_MS
        self.start_pct: float = SIM_RAMP_START_PCT
        self.end_pct: float = SIM_RAMP_END_PCT
        self.events_emitted: int = 0
        self.mode: str = "Demo Mode"
        self.dataset_events: list[dict[str, Any]] = []
        self.dataset_users: list[str] = []
        self.dataset_index: int = 0
        self.rng = Random(RANDOM_STATE)
        self.seed: int = RANDOM_STATE
        self.deterministic: bool = True
        self.compromised_user: str = DEMO_COMPROMISED_USER
        self.last_summary: dict[str, Any] | None = None
        self.last_telemetry_warning: str | None = None

    @property
    def running(self) -> bool:
        return self.task is not None and not self.task.done()

    @property
    def is_live_mode(self) -> bool:
        return self.mode in {"Live Monitoring Mode", "Real-Time Analysis"}

    @property
    def is_hybrid_mode(self) -> bool:
        return self.mode == "Hybrid Mode"

    @property
    def allows_synthetic(self) -> bool:
        """True iff this mode is allowed to inject synthesized events.

        Live Monitoring is real-only — synthetic injection is disabled.
        Demo, Enterprise, and Hybrid all allow synthetic events.
        """
        return not self.is_live_mode

    def _current_anomaly_pct(self) -> float:
        if self.started_at is None or self.duration_sec <= 0:
            return self.start_pct
        elapsed = time.time() - self.started_at
        progress = min(1.0, elapsed / self.duration_sec)
        return self.start_pct + progress * (self.end_pct - self.start_pct)

    @staticmethod
    def _fresh_event(event: dict[str, Any]) -> dict[str, Any]:
        cloned = copy.deepcopy(event)
        cloned["event_id"] = str(uuid.uuid4())
        cloned["timestamp"] = datetime.now().isoformat()
        return cloned

    def _stamp_endpoint(self, event: dict[str, Any]) -> dict[str, Any]:
        """Ensure every emitted event carries the local endpoint id so the
        registry's per-endpoint trust + alert counters move during demo
        and enterprise replays, not only on real telemetry."""
        if not event.get("device_id"):
            event["device_id"] = self.telemetry.device_id
        if not event.get("hostname"):
            event["hostname"] = self.telemetry.hostname
        event.setdefault("metadata", {})["system_mode"] = self.mode
        return event

    def _next_event(self, pct: float) -> dict[str, Any] | None:
        """Returns next event to analyze, or None when live mode has nothing.

        Hybrid Mode interleaves real telemetry with synthetic attacker events:
        priority is given to real events on every tick, and a synthetic event
        is mixed in roughly every other empty tick so the analyst sees both.
        """
        if self.is_live_mode:
            event = self.telemetry.poll(self.rng)
            if event is not None:
                event.setdefault("metadata", {})["system_mode"] = self.mode
            return event

        if self.is_hybrid_mode:
            real = self.telemetry.poll(self.rng)
            if real is not None:
                real.setdefault("metadata", {})["system_mode"] = self.mode
                return real
            # Inject a synthetic attacker event ~50% of empty ticks. Stamp
            # the local endpoint id so the registry's per-endpoint trust
            # actually moves when the synthetic attack lands.
            if self.rng.random() < 0.5:
                ev = generate_one_event(
                    anomaly=self.rng.random() < max(pct, 0.4),
                    user_id=self.compromised_user,
                    rng=self.rng,
                )
                self._stamp_endpoint(ev)
                ev.setdefault("metadata", {})["telemetry_source"] = "hybrid_synthetic"
                return ev
            return None

        if self.dataset_events:
            event = self.dataset_events[self.dataset_index % len(self.dataset_events)]
            self.dataset_index += 1
            return self._stamp_endpoint(self._fresh_event(event))

        # Demo storyline: deterministic by default. The compromised user takes
        # roughly 60% of anomalies during the escalation phase, so the same
        # attack story plays every time.
        elapsed = (time.time() - self.started_at) if self.started_at else 0.0
        in_escalation = elapsed >= DEMO_STAGE_TIMINGS["drift_until_sec"]
        is_anomaly = self.rng.random() < pct

        target_user = None
        if self.dataset_users:
            if is_anomaly and in_escalation and self.compromised_user in self.dataset_users:
                # Bias 70% of anomalies during escalation to the compromised account.
                target_user = self.compromised_user if self.rng.random() < 0.7 else self.rng.choice(self.dataset_users)
            else:
                target_user = self.rng.choice(self.dataset_users)
        else:
            if is_anomaly and in_escalation:
                target_user = self.compromised_user
            else:
                target_user = self.compromised_user if self.rng.random() < 0.4 else None

        ev = generate_one_event(
            anomaly=is_anomaly,
            user_id=target_user,
            rng=self.rng,
        )
        return self._stamp_endpoint(ev)

    async def _run(self) -> None:
        try:
            tick = self.tick_ms / 1000.0
            quiet_ticks = 0
            while True:
                try:
                    pct = self._current_anomaly_pct()
                    # _next_event runs blocking PowerShell (Get-WinEvent) in
                    # live/hybrid mode. Running it inline froze the event loop
                    # for seconds, delaying every WebSocket push (including
                    # manual-injection rows). Offload to a worker thread so the
                    # loop stays free and broadcasts go out immediately. Calls
                    # remain sequential (awaited), so telemetry state is never
                    # touched concurrently.
                    event = await asyncio.to_thread(self._next_event, pct)
                    if event is not None:
                        analysis = self.detector.analyze_event(event)
                        if not analysis.get("suppressed"):
                            self.risk_intel.record_event(analysis)
                            self.events_emitted += 1
                            quiet_ticks = 0
                    else:
                        quiet_ticks += 1
                        if self.is_live_mode and quiet_ticks % 10 == 0:
                            self.last_telemetry_warning = (
                                "Live telemetry idle. Place files in live_watch/ "
                                "or run a process to trigger real events."
                            )
                            if self.broadcaster:
                                self.broadcaster.broadcast_threadsafe({
                                    "type": "telemetry_idle",
                                    "message": self.last_telemetry_warning,
                                    "telemetry": self.telemetry.status(),
                                })
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    log.exception("sim tick failed: %s", exc)

                if self.started_at and self.duration_sec > 0 and (time.time() - self.started_at) >= self.duration_sec:
                    break
                await asyncio.sleep(tick)
        except asyncio.CancelledError:
            raise
        finally:
            log.info("sim loop exited (emitted=%d, mode=%s)", self.events_emitted, self.mode)

    async def start(
        self,
        duration_sec: float = SIM_DEFAULT_DURATION_SEC,
        tick_ms: int = SIM_DEFAULT_TICK_MS,
        start_pct: float = SIM_RAMP_START_PCT,
        end_pct: float = SIM_RAMP_END_PCT,
        reset_state: bool = True,
        dataset_events: list[dict[str, Any]] | None = None,
        dataset_users: list[str] | None = None,
        seed: int | None = None,
        deterministic: bool = True,
        compromised_user: str | None = None,
    ) -> dict[str, Any]:
        await self.stop()

        if reset_state:
            self.detector.reset(keep_users=dataset_users)
            self.risk_intel.reset()

        # Live + Hybrid run continuously regardless of caller's duration.
        if self.is_live_mode or self.is_hybrid_mode:
            duration_sec = 0.0

        self.duration_sec = float(duration_sec)
        self.tick_ms = int(tick_ms)
        self.start_pct = float(start_pct)
        self.end_pct = float(end_pct)
        self.events_emitted = 0
        self.dataset_events = dataset_events or []
        self.dataset_users = dataset_users or []
        self.dataset_index = 0
        self.deterministic = bool(deterministic)
        if not deterministic:
            import random as _r
            self.seed = _r.randint(1, 2**31 - 1)
        else:
            self.seed = int(seed) if seed is not None else DEMO_DEFAULT_SEED
        self.rng = Random(self.seed)
        self.compromised_user = compromised_user or DEMO_COMPROMISED_USER
        self.last_summary = None
        self.last_telemetry_warning = None
        self.started_at = time.time()
        if self.is_live_mode or self.is_hybrid_mode:
            # Refresh telemetry baseline so first poll reports new events only.
            self.telemetry.snapshot = self.telemetry._take_snapshot()
            self.telemetry.known_pids = self.telemetry._current_pids()
        self.task = asyncio.create_task(self._run())
        if self.broadcaster:
            self.broadcaster.broadcast_threadsafe({"type": "sim_state", "running": True, "mode": self.mode})
        return self.status()

    async def stop(self) -> dict[str, Any]:
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
        if self.started_at:
            self.last_summary = self.detector.get_session_summary()
        self.task = None
        self.started_at = None
        self.duration_sec = 0.0
        if self.broadcaster:
            self.broadcaster.broadcast_threadsafe({"type": "sim_state", "running": False, "mode": self.mode})
        return self.status()

    def status(self) -> dict[str, Any]:
        elapsed = (time.time() - self.started_at) if self.started_at else 0.0
        remaining = max(0.0, self.duration_sec - elapsed) if self.started_at and self.duration_sec > 0 else None
        anomaly_pct = self._current_anomaly_pct()
        if anomaly_pct < 0.15:
            phase = "Baseline Monitoring"
        elif anomaly_pct < 0.35:
            phase = "Behavior Drift"
        else:
            phase = "Escalation"
        if self.is_live_mode:
            phase = "Live Monitoring"
        return {
            "running": self.running,
            "elapsed_sec": round(elapsed, 1),
            "duration_sec": self.duration_sec,
            "remaining_sec": round(remaining, 1) if remaining is not None else None,
            "tick_ms": self.tick_ms,
            "current_anomaly_pct": round(anomaly_pct, 3),
            "phase": phase,
            "events_emitted": self.events_emitted,
            "mode": self.mode,
            "dataset_replay": bool(self.dataset_events),
            "continuous": self.duration_sec <= 0,
            "last_summary": self.last_summary,
            "telemetry": self.telemetry.status(),
            "telemetry_warning": self.last_telemetry_warning,
            "seed": self.seed,
            "deterministic": self.deterministic,
            "compromised_user": self.compromised_user,
        }

    def set_mode(self, mode: str) -> dict[str, Any]:
        self.mode = mode if mode in SYSTEM_MODES else "Demo Mode"
        return self.status()
