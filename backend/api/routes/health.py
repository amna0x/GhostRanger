from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.app_context import broker, dataset_manager, detector, sim_controller, telemetry
from backend.config import SYSTEM_MODES
from backend.core.severity import serialize_bands

router = APIRouter()


@router.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok" if detector is not None else "degraded",
        "service": "GhostRanger",
        "version": "3.0.0",
        "detector_loaded": detector is not None,
        "simulation_running": bool(sim_controller and sim_controller.running),
        "active_dataset": dataset_manager.active_id,
        "mode": sim_controller.mode if sim_controller else "Demo Mode",
        "modes": SYSTEM_MODES,
        "telemetry": telemetry.status(),
        "ws_clients": len(broker.clients),
        "trust_bands": serialize_bands(),
    }


@router.get("/api/")
@router.get("/")
def root() -> dict[str, Any]:
    return {"service": "GhostRanger API", "docs": "/docs", "health": "/api/health", "ws": "/ws/stream"}
