from __future__ import annotations

from typing import Any

from datetime import datetime

from fastapi import APIRouter
from fastapi.responses import Response

from backend.api.schemas import ModeRequest, SimulationStartRequest
from backend.app_context import (
    assistant_agent,
    dataset_manager,
    full_state_refresh,
    require_detector,
    require_sim,
    risk_intel,
    sim_controller,
    telemetry,
)
from backend.services.docx_report import build_docx
from backend.services.report_generator import build_report
from backend.simulation.generator import generate_ghost_logs

router = APIRouter()


@router.post("/api/simulate")
def simulate(
    anomaly: bool = False,
    count: int = 1,
    severity: str = "auto",
    user_id: str | None = None,
) -> dict[str, Any]:
    """Manual injection endpoint. Stamps each event so the detector bypasses
    enterprise damping + dedup and the trust gauge actually moves.

    ``severity`` hints (``mild`` / ``chained`` / ``critical`` / ``normal``)
    control anomaly density. ``user_id`` pins injection to a specific user;
    when omitted, the live telemetry username (Real-Time / Live modes) or the
    worst-trust user (Demo / Enterprise) is used so the gauge visibly reacts.
    """
    det = require_detector()
    sim = require_sim()
    count = max(1, min(count, 200))
    if severity == "critical":
        pct = 1.0
        count = max(count, 3)
    elif severity == "chained":
        pct = 1.0
        count = max(count, 2)
    elif severity == "mild":
        pct = 0.6
    elif severity == "normal":
        pct = 0.0
    else:
        pct = 1.0 if anomaly else 0.0
    events = generate_ghost_logs(total_events=count, anomaly_pct=pct, quiet=True)

    # Pick a target so trust actually moves on the dashboard's focused user.
    if user_id:
        focus = user_id
    elif sim.is_live_mode:
        focus = telemetry.status().get("username") or None
    else:
        focus = (det.state.user_trust and min(det.state.user_trust, key=lambda u: det.state.user_trust[u])) or None

    for event in events:
        meta = event.setdefault("metadata", {})
        meta["system_mode"] = sim.mode
        meta["manual_injection"] = True
        meta["injection_severity"] = severity
        # Stamp the local endpoint so the per-endpoint trust tracker also moves.
        meta.setdefault("hostname", telemetry.hostname)
        if focus:
            event["user_id"] = focus
    results = det.analyze_batch(events)
    # Feed the Breach Intelligence tiles, same as /api/analyze and dataset
    # load. Without this, manual injection moved trust + alerts but left the
    # risk board stuck on STANDBY / 0 detections.
    for r in results:
        if not r.get("suppressed"):
            risk_intel.record_event(r)
    if det.broadcaster:
        try:
            det.broadcaster.broadcast_threadsafe({"type": "manual_injection", "count": len(results)})
        except Exception:
            pass
    return {"injected": len(results), "results": results, "focus_user": focus}


@router.post("/api/simulation/start")
async def simulation_start(req: SimulationStartRequest) -> dict[str, Any]:
    sim = require_sim()
    dataset_events = dataset_manager.active_events() if req.use_active_dataset else None
    duration = 0.0 if sim.is_live_mode else req.duration_sec
    return await sim.start(
        duration_sec=duration,
        tick_ms=req.tick_ms,
        start_pct=req.start_pct,
        end_pct=req.end_pct,
        reset_state=req.reset_state,
        dataset_events=dataset_events,
        dataset_users=dataset_manager.active_users(),
        seed=req.seed,
        deterministic=req.deterministic,
        compromised_user=req.compromised_user,
    )


@router.post("/api/simulation/stop")
async def simulation_stop() -> dict[str, Any]:
    return await require_sim().stop()


@router.get("/api/simulation/status")
def simulation_status() -> dict[str, Any]:
    return require_sim().status()


@router.get("/api/session/summary")
def session_summary() -> dict[str, Any]:
    det = require_detector()
    sim = require_sim()
    return sim.last_summary or det.get_session_summary()


@router.get("/api/session/report")
def session_report() -> dict[str, Any]:
    det = require_detector()
    sim = require_sim()
    summary = sim.last_summary or det.get_session_summary()
    detector_state = {"user_trust": dict(det.state.user_trust)}
    return build_report(summary, detector_state)


@router.get("/api/session/report.docx")
def session_report_docx(theme: str = "amber") -> Response:
    """Download the session report as a Word document.

    The DOCX renderer reuses the structured payload from `build_report` so the
    cover page, risk matrix, and findings stay in sync with the JSON / markdown
    versions of the same report.
    """
    det = require_detector()
    sim = require_sim()
    summary = sim.last_summary or det.get_session_summary()
    detector_state = {"user_trust": dict(det.state.user_trust)}
    report = build_report(summary, detector_state)
    payload = build_docx(report["structured"], theme=theme)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    filename = f"ghostranger-risk-assessment-{stamp}.docx"
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/api/system/mode")
async def set_system_mode(req: ModeRequest) -> dict[str, Any]:
    """Switch mode and reboot the dashboard environment.

    Stops any running simulation, clears detector + risk-intel state, resets
    assistant memory, and broadcasts a snapshot reset so connected clients
    re-render a clean dashboard before the new mode starts producing events.
    """
    sim = require_sim()
    previous_mode = sim.mode
    if previous_mode != req.mode:
        await full_state_refresh(dataset_manager.active_users())
        assistant_agent.reset_memory()
    status = sim.set_mode(req.mode)
    if req.mode in {"Live Monitoring Mode", "Real-Time Analysis", "Hybrid Mode"} and not sim.running:
        status = await sim.start(
            duration_sec=0.0,
            tick_ms=200,
            reset_state=False,
            dataset_events=None,
            dataset_users=dataset_manager.active_users(),
        )
    return {
        **status,
        "previous_mode": previous_mode,
        "reset_applied": previous_mode != req.mode,
        "active_dataset": dataset_manager.active_summary(),
    }


@router.post("/api/reset")
async def reset_all() -> dict[str, Any]:
    await full_state_refresh(dataset_manager.active_users())
    assistant_agent.reset_memory()
    return {
        "reset": True,
        "simulation_running": bool(sim_controller and sim_controller.running),
        "detector_loaded": require_detector() is not None,
        "active_dataset": dataset_manager.active_summary(),
        "telemetry": telemetry.status(),
    }
