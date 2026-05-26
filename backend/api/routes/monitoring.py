from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from backend.app_context import require_detector, telemetry
from backend.core.telemetry.endpoints import registry as endpoint_registry

router = APIRouter()


@router.get("/api/monitoring/firewall")
def get_firewall_events(limit: int = 50) -> dict[str, Any]:
    return {"events": require_detector().get_firewall_events(limit=limit), "state": telemetry.firewall.status()}


@router.get("/api/monitoring/files")
def get_file_history(limit: int = 50) -> dict[str, Any]:
    return {"events": require_detector().get_file_history(limit=limit)}


@router.get("/api/monitoring/telemetry")
def get_telemetry_status() -> dict[str, Any]:
    return telemetry.status()


@router.get("/api/correlation/chains")
def get_correlation_chains() -> dict[str, Any]:
    return {"chains": require_detector().get_attack_chains()}


@router.get("/api/endpoints")
def list_endpoints() -> dict[str, Any]:
    """Multi-endpoint fleet view for the admin SOC grid."""
    eps = endpoint_registry.snapshot()
    summary = {
        "total": len(eps),
        "online": sum(1 for e in eps if e["health"] == "online"),
        "stale": sum(1 for e in eps if e["health"] == "stale"),
        "offline": sum(1 for e in eps if e["health"] == "offline"),
        "open_alerts": sum(e["active_alerts"] for e in eps),
        "open_incidents": sum(e["active_incidents"] for e in eps),
    }
    return {"endpoints": eps, "summary": summary}


@router.get("/api/endpoints/{device_id}")
def get_endpoint(device_id: str) -> dict[str, Any]:
    ep = endpoint_registry.get(device_id)
    if ep is None:
        return {"endpoint": None}
    return {"endpoint": ep.to_dict()}


@router.get("/api/platform/health")
def platform_health() -> dict[str, Any]:
    """Aggregated platform health: ws stats + suppression + endpoint counts.

    Phase 12 — single panel an analyst can glance at to decide if the SOC
    itself is healthy (vs. the endpoints it monitors).
    """
    from backend.app_context import broker
    from backend.core.incidents import incident_engine
    from backend.core.telemetry.endpoints import registry as endpoint_registry
    from backend.services.ingestion import suppression_engine
    return {
        "ws": broker.stats(),
        "suppression": suppression_engine.status(),
        "incidents_open": len(incident_engine.open_incidents()),
        "endpoints": len(endpoint_registry.all()),
    }


@router.get("/api/suppression")
def suppression_status() -> dict[str, Any]:
    """Phase 6 — what the suppression engine is hiding from the analyst."""
    from backend.services.ingestion.suppression import engine as suppression_engine
    return suppression_engine.status()


@router.get("/api/baselines")
def list_baselines() -> dict[str, Any]:
    """Per-endpoint behavioral baseline snapshot — what the SOC has learned
    about this user/host's normal rhythm. Used by the analyst view to
    explain *why* something was or wasn't flagged."""
    from backend.core.detector.baseline import registry as baseline_registry
    return {"baselines": baseline_registry.snapshot()}


@router.get("/api/incidents")
def list_incidents() -> dict[str, Any]:
    """Active incidents for the timeline view (Phase 7)."""
    from backend.core.incidents import incident_engine
    return {"incidents": incident_engine.snapshot()}


@router.get("/api/incidents/{incident_id}")
def get_incident(incident_id: str) -> dict[str, Any]:
    from backend.core.incidents import incident_engine
    inc = incident_engine.get(incident_id)
    if inc is None:
        return {"incident": None}
    return {"incident": inc.to_dict()}
