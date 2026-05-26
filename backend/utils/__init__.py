"""Cross-cutting utilities: behavior profiles, command classifier,
rule engine, ML engine, risk intel.

Re-exports from backend.services for now. New shared helpers should live
here directly.
"""
from backend.services.behavior_profiles import (  # noqa: F401
    action_expected,
    display_username,
    is_sid,
    is_system_account,
    normalize_persona,
    resolve_sid,
    should_suppress_system_noise,
)
from backend.services.command_classifier import classify  # noqa: F401
from backend.services.rule_engine import (  # noqa: F401
    MITIGATIONS,
    SAFE_DEV_ACTIONS,
    SYSTEM_AREAS,
    RuleEngine,
)
from backend.services.ml_engine import MLEngine  # noqa: F401
from backend.services.risk_intel import RiskIntel  # noqa: F401

__all__ = [
    "action_expected",
    "classify",
    "display_username",
    "is_sid",
    "is_system_account",
    "MITIGATIONS",
    "MLEngine",
    "normalize_persona",
    "resolve_sid",
    "RiskIntel",
    "RuleEngine",
    "SAFE_DEV_ACTIONS",
    "should_suppress_system_noise",
    "SYSTEM_AREAS",
]
