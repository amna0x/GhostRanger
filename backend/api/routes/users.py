from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import require_admin_token
from backend.app_context import dataset_manager, require_detector

router = APIRouter()


@router.get("/api/users")
def list_users() -> dict[str, Any]:
    det = require_detector()
    users = dataset_manager.active_users() or sorted(det.state.user_trust.keys())
    return {"users": [det.get_user_summary(u) for u in users]}


@router.get("/api/users/{user_id}")
def user_detail(user_id: str) -> dict[str, Any]:
    det = require_detector()
    summary = det.get_user_summary(user_id)
    if summary["events"] == 0:
        raise HTTPException(status_code=404, detail=f"No events for user {user_id}")
    summary["history"] = det.get_user_history(user_id)
    return summary


# Lock/unlock mutate detector state and gate downstream containment actions
# — treat them as privileged and require the admin token.
@router.post("/api/users/{user_id}/lock", dependencies=[Depends(require_admin_token)])
def lock_user(user_id: str) -> dict[str, Any]:
    return require_detector().lock_user(user_id)


@router.post("/api/users/{user_id}/unlock", dependencies=[Depends(require_admin_token)])
def unlock_user(user_id: str) -> dict[str, Any]:
    return require_detector().unlock_user(user_id)
