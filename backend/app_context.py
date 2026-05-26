"""Service singletons + accessor helpers.

Routers import services through here so route modules stay free of wiring
concerns. `main.py` initializes everything once during module load.
"""
from __future__ import annotations

import logging

from fastapi import HTTPException

from backend.core.incidents import incident_engine as incidents
from backend.services.assistant_agent import AssistantAgent
from backend.services.correlation_engine import CorrelationEngine
from backend.services.dataset_manager import DatasetManager
from backend.services.detector import ThreatDetector
from backend.services.risk_intel import RiskIntel
from backend.services.sim_controller import SimController
from backend.services.state_manager import StateManager
from backend.services.telemetry_engine import TelemetryEngine
from backend.services.ws_broker import WSBroker


log = logging.getLogger("ghostranger")


state = StateManager()
correlation = CorrelationEngine()
broker = WSBroker()

try:
    detector: ThreatDetector | None = ThreatDetector(state=state, correlation=correlation)
    detector.broadcaster = broker
    log.info("ThreatDetector loaded")
except Exception as exc:
    log.error("ThreatDetector failed to load — running in degraded mode: %s", exc)
    detector = None

risk_intel = RiskIntel()
dataset_manager = DatasetManager()
assistant_agent = AssistantAgent()
telemetry = TelemetryEngine()
sim_controller = SimController(detector, risk_intel, telemetry=telemetry, broadcaster=broker) if detector else None


def seed_dataset_users() -> None:
    if not detector:
        return
    users = dataset_manager.active_users() or []
    detector.state.set_users(users)


seed_dataset_users()


def require_detector() -> ThreatDetector:
    if detector is None:
        raise HTTPException(status_code=503, detail="Detection engine unavailable. Run train_model.py to generate model artifacts.")
    return detector


def require_sim() -> SimController:
    if sim_controller is None:
        raise HTTPException(status_code=503, detail="Simulation controller unavailable (detector not loaded).")
    return sim_controller


async def full_state_refresh(dataset_users: list[str] | None = None) -> None:
    if sim_controller and sim_controller.running:
        await sim_controller.stop()
    if sim_controller:
        sim_controller.last_summary = None
        sim_controller.dataset_events = []
        sim_controller.dataset_users = dataset_users or []
        sim_controller.dataset_index = 0
    if detector:
        detector.reset(keep_users=dataset_users)
    risk_intel.reset()
    broker.broadcast_threadsafe({"type": "reset", "reason": "dataset/full"})
