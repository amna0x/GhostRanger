"""Telemetry ingestion entry points (multi-endpoint) + noise suppression."""
from backend.services.ingestion.suppression import (  # noqa: F401
    SuppressionEngine,
    engine as suppression_engine,
)

__all__ = ["SuppressionEngine", "suppression_engine"]
