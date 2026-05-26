from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.api.schemas import BatchEventData, EventData
from backend.api.routes.dashboard_users import resolve_dashboard_user_ids
from backend.app_context import require_detector, require_sim, dataset_manager, risk_intel, telemetry

router = APIRouter()


def _mark_log_input(event: dict[str, Any]) -> dict[str, Any]:
    marked = dict(event)
    metadata = dict(marked.get("metadata") or {})
    metadata.setdefault("system_mode", "Enterprise Mode")
    metadata["log_input"] = True
    metadata.setdefault("telemetry_source", "log_input")
    marked["metadata"] = metadata
    return marked


@router.post("/api/analyze")
def analyze(event: EventData) -> dict[str, Any]:
    det = require_detector()
    result = det.analyze_event(_mark_log_input(event.model_dump()))
    risk_intel.record_event(result)
    return result


@router.post("/api/analyze/batch")
def analyze_batch(payload: BatchEventData) -> dict[str, Any]:
    det = require_detector()
    results = det.analyze_batch([_mark_log_input(e.model_dump()) for e in payload.events])
    for r in results:
        risk_intel.record_event(r)
    return {"count": len(results), "results": results}


@router.get("/api/alerts")
def get_alerts(limit: int = 20) -> dict[str, Any]:
    return {"alerts": require_detector().get_alerts(limit=limit)}


@router.get("/api/activity")
def get_activity(limit: int = 30) -> dict[str, Any]:
    return {"activity": require_detector().get_activity(limit=limit)}


@router.get("/api/metrics")
def get_metrics() -> dict[str, Any]:
    return require_detector().get_behavioral_metrics()


@router.get("/api/dashboard")
def dashboard(focus_user: str | None = None) -> dict[str, Any]:
    det = require_detector()
    sim = require_sim()
    live_users = resolve_dashboard_user_ids(sim.mode)
    return det.dashboard_snapshot(
        risk_intel=risk_intel,
        sim_status=sim.status(),
        focus_user=focus_user,
        dataset=dataset_manager.active_summary(),
        mode=sim.mode,
        users=live_users,
        session_summary=sim.last_summary,
        telemetry_status=telemetry.status(),
    )
