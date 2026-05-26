"""Pydantic request/response schemas. Imported by routers."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FeatureVector(BaseModel):
    action_type: str
    location_ip: str
    hour_of_day: int = Field(..., ge=0, le=23)
    day_of_week: int = Field(..., ge=0, le=6)
    resource_importance: int = Field(..., ge=1, le=10)
    session_duration_sec: int = Field(..., ge=0)


class EventData(BaseModel):
    event_id: str
    user_id: str
    timestamp: str | None = None
    feature_vector: FeatureVector
    metadata: dict[str, Any] = Field(default_factory=dict)


class BatchEventData(BaseModel):
    events: list[EventData]


class SimulationStartRequest(BaseModel):
    duration_sec: float = 45.0
    tick_ms: int = 800
    start_pct: float = 0.0
    end_pct: float = 0.55
    reset_state: bool = True
    use_active_dataset: bool = False
    seed: int | None = None
    deterministic: bool = True
    compromised_user: str | None = None


class DatasetSelectRequest(BaseModel):
    dataset_id: str


class DatasetUploadRequest(BaseModel):
    name: str
    description: str = ""
    events: list[dict[str, Any]]


class ModeRequest(BaseModel):
    mode: str


class AssistantRequest(BaseModel):
    message: str
    context: dict[str, Any] = Field(default_factory=dict)
