from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from backend.api.schemas import DatasetSelectRequest, DatasetUploadRequest
from backend.app_context import (
    dataset_manager,
    full_state_refresh,
    require_detector,
    risk_intel,
)

router = APIRouter()


def _mark_log_input(event: dict[str, Any]) -> dict[str, Any]:
    marked = dict(event)
    metadata = dict(marked.get("metadata") or {})
    metadata.setdefault("system_mode", "Enterprise Mode")
    metadata["log_input"] = True
    metadata.setdefault("telemetry_source", "log_input")
    marked["metadata"] = metadata
    return marked


@router.get("/api/datasets")
def list_datasets() -> dict[str, Any]:
    return dataset_manager.list_datasets()


@router.post("/api/datasets/select")
async def select_dataset(req: DatasetSelectRequest) -> dict[str, Any]:
    try:
        selected = dataset_manager.select(req.dataset_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Dataset {req.dataset_id} not found")
    await full_state_refresh(dataset_manager.active_users())
    return {"active": selected, "datasets": dataset_manager.list_datasets()["datasets"]}


@router.post("/api/datasets/upload")
async def upload_dataset(req: DatasetUploadRequest) -> dict[str, Any]:
    if not req.events:
        raise HTTPException(status_code=422, detail="events cannot be empty")
    required = {"event_id", "user_id", "feature_vector"}
    for idx, ev in enumerate(req.events):
        if not isinstance(ev, dict):
            raise HTTPException(status_code=422, detail=f"Event {idx} is not an object.")
        missing = required - set(ev.keys())
        if missing:
            raise HTTPException(
                status_code=422,
                detail=f"Event {idx} missing keys: {sorted(missing)}",
            )
    selected = dataset_manager.upload(req.name, req.events, req.description)
    await full_state_refresh(dataset_manager.active_users())
    return {"active": selected, "datasets": dataset_manager.list_datasets()["datasets"]}


@router.post("/api/datasets/load-active")
def load_active_dataset(limit: int = 120, reset_state: bool = True) -> dict[str, Any]:
    det = require_detector()
    if reset_state:
        det.reset(keep_users=dataset_manager.active_users())
        risk_intel.reset()
    # Cap raised so the full ground-truth file (6400 events) is scored end to
    # end — a 5000 cap silently dropped the last ~1400 events, so the live UI
    # disagreed with the accuracy harness.
    events = dataset_manager.active_events(limit=max(1, min(limit, 20000)))
    results = det.analyze_batch([_mark_log_input(event) for event in events])
    for r in results:
        risk_intel.record_event(r)
    return {"loaded": len(results), "active": dataset_manager.active_summary(), "results": results[:30]}
