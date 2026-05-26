"""Detection logic. New detector code lands in this package directly.
The legacy detector lives in backend.services.detector and is exposed here
via lazy attribute access to avoid circular imports during boot."""
from backend.core.detector.baseline import (  # noqa: F401
    BaselineRegistry,
    EndpointBaseline,
    registry as baseline_registry,
)

__all__ = ["BaselineRegistry", "EndpointBaseline", "ThreatDetector", "baseline_registry"]


def __getattr__(name):
    if name == "ThreatDetector":
        from backend.services.detector import ThreatDetector
        return ThreatDetector
    raise AttributeError(f"module 'backend.core.detector' has no attribute {name!r}")
