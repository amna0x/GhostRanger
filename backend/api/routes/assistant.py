from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from backend.api.schemas import AssistantRequest
from backend.app_context import assistant_agent, dataset_manager, require_detector, require_sim, risk_intel, telemetry
from backend.services.assistant_agent import CHAT_INTENT, SOC_INTENT

router = APIRouter()


@router.post("/api/assistant/chat")
def assistant_chat(req: AssistantRequest) -> dict[str, Any]:
    intent = assistant_agent.classify_intent(req.message)
    context = _context_for_intent(intent, req.context)
    return assistant_agent.reply(req.message, context)


@router.post("/api/assistant/stream")
def assistant_stream(req: AssistantRequest) -> StreamingResponse:
    intent = assistant_agent.classify_intent(req.message)
    context = _context_for_intent(intent, req.context)

    def generate():
        # The response status is already 200 once the first chunk is sent, so
        # a provider failure mid-stream would otherwise just close the socket
        # silently. Catch and emit a sentinel error frame the client can
        # surface to the analyst.
        try:
            for chunk in assistant_agent.stream_chunks(req.message, context):
                yield f"data: {_json_safe(chunk)}\n\n"
        except Exception as exc:
            import json
            yield f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/api/assistant/reset")
def assistant_reset() -> dict[str, Any]:
    assistant_agent.reset_memory()
    return {"memory_cleared": True}


@router.get("/api/assistant/status")
def assistant_status() -> dict[str, Any]:
    return assistant_agent.status()


@router.post("/api/assistant/reload")
def assistant_reload() -> dict[str, Any]:
    assistant_agent.reload()
    return assistant_agent.status()


@router.post("/api/assistant/probe")
def assistant_probe() -> dict[str, Any]:
    return assistant_agent.probe()


@router.post("/api/assistant/selftest")
def assistant_selftest() -> dict[str, Any]:
    return assistant_agent.selftest()


def _json_safe(text: str) -> str:
    import json
    return json.dumps(text)


def _context_for_intent(intent: str, requested_context: dict[str, Any]) -> dict[str, Any]:
    if intent == CHAT_INTENT:
        return {"intent": CHAT_INTENT, "tone": (requested_context or {}).get("tone", "simple")}
    return _dashboard_context(requested_context or {})


def _dashboard_context(requested_context: dict[str, Any]) -> dict[str, Any]:
    det = require_detector()
    sim = require_sim()
    focus_user = requested_context.get("focus_user")
    live_users = [telemetry.status()["username"]] if sim.is_live_mode else dataset_manager.active_users()
    snapshot = det.dashboard_snapshot(
        risk_intel=risk_intel,
        sim_status=sim.status(),
        focus_user=focus_user,
        dataset=dataset_manager.active_summary(),
        mode=sim.mode,
        users=live_users,
        session_summary=sim.last_summary,
        telemetry_status=telemetry.status(),
    )
    snapshot["intent"] = SOC_INTENT
    snapshot["tone"] = requested_context.get("tone", "simple")
    return snapshot
