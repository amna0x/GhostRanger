from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, status

from backend.api.auth import verify_ws_token
from backend.api.routes.dashboard_users import resolve_dashboard_user_ids
from backend.app_context import broker, dataset_manager, detector, sim_controller, risk_intel, telemetry

log = logging.getLogger("ghostranger.ws")
router = APIRouter()


@router.websocket("/ws/stream")
async def ws_stream(ws: WebSocket) -> None:
    # Browser WebSocket API can't set Authorization headers, so accept the
    # admin token via ?token=... query string. Reject before `accept()` so
    # unauthorized callers never see a 101 handshake.
    token = ws.query_params.get("token")
    try:
        ok = verify_ws_token(token)
    except HTTPException as exc:
        # 503 — backend has no token configured. Close instead of accepting.
        await ws.close(code=status.WS_1011_INTERNAL_ERROR, reason=exc.detail)
        return
    if not ok:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION, reason="invalid token")
        return
    await broker.connect(ws)
    try:
        if detector and sim_controller:
            try:
                live_users = resolve_dashboard_user_ids(sim_controller.mode)
                await ws.send_json({
                    "type": "snapshot",
                    "snapshot": detector.dashboard_snapshot(
                        risk_intel=risk_intel,
                        sim_status=sim_controller.status(),
                        dataset=dataset_manager.active_summary(),
                        mode=sim_controller.mode,
                        users=live_users,
                        telemetry_status=telemetry.status(),
                    ),
                })
            except Exception:
                # Initial snapshot failed (serialization or transient state)
                # — keep connection alive and let the client poll instead.
                pass
        while True:
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=20.0)
            except asyncio.TimeoutError:
                try:
                    await ws.send_json({"type": "ping", "ts": time.time()})
                except Exception:
                    break
    except WebSocketDisconnect:
        pass
    finally:
        await broker.disconnect(ws)
