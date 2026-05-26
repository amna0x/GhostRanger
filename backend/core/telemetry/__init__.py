"""Telemetry package exports.

Keep ``TelemetryEngine`` lazy: ``telemetry_engine`` imports the endpoint
registry from this package, so eager re-exporting creates a circular import
when tests import the engine directly.
"""
from backend.core.telemetry.endpoints import Endpoint, EndpointRegistry, registry  # noqa: F401

__all__ = ["Endpoint", "EndpointRegistry", "TelemetryEngine", "registry"]


def __getattr__(name: str):
    if name == "TelemetryEngine":
        from backend.services.telemetry_engine import TelemetryEngine

        return TelemetryEngine
    raise AttributeError(name)
