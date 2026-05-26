from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.app_context import risk_intel

router = APIRouter()


@router.get("/api/breach-intel")
def get_breach_intel() -> dict[str, Any]:
    return risk_intel.snapshot()


@router.post("/api/breach-intel/reset")
def reset_breach_intel() -> dict[str, Any]:
    risk_intel.reset()
    return risk_intel.snapshot()
