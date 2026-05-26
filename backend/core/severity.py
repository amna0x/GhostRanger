"""Canonical trust bands and severity resolution.

User-facing model (aligned with the behavioral-rate ground-truth bands the
detector converges to, so the badge on screen matches measured accuracy):
  trust >= 75        = Normal               (benign baseline accounts)
  40 <= trust < 75   = Suspicious           (insider / drift — review)
  trust <  40        = Critical Threat      (compromised — containment)

The TrustEngine lockdown floor (config.CRITICAL_LOCK_FLOOR) is independent of
these display bands; it governs auto-recovery, not the badge.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Band:
    key: str
    label: str
    short: str
    minimum: float
    maximum: float
    color: str
    tone: str
    description: str
    posture: str
    rating: str


TRUST_BANDS: tuple[Band, ...] = (
    Band(
        key="normal",
        label="Normal",
        short="Normal",
        minimum=75.0,
        maximum=100.0,
        color="#34d399",
        tone="safe",
        description="Behavior aligned with learned baseline. Trust >= 75.",
        posture="Posture is healthy.",
        rating="LOW",
    ),
    Band(
        key="suspicious",
        label="Suspicious",
        short="Suspicious",
        minimum=40.0,
        maximum=74.99,
        color="#f59e0b",
        tone="watch",
        description="Trust drifted to 40-75. Analyst review recommended.",
        posture="Behavior drift detected.",
        rating="MEDIUM",
    ),
    Band(
        key="critical",
        label="Critical Threat",
        short="CRITICAL THREAT",
        minimum=0.0,
        maximum=39.99,
        color="#fb7185",
        tone="danger",
        description="Trust collapsed below 40. Containment required.",
        posture="Containment required.",
        rating="HIGH",
    ),
)


SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
SEVERITY_RANK_FROM_BAND = {"normal": 0, "suspicious": 1, "critical": 2}


def band_for(trust: float) -> Band:
    for band in TRUST_BANDS:
        if band.minimum <= trust <= band.maximum:
            return band
    return TRUST_BANDS[-1]


def status_label(trust: float) -> str:
    return band_for(trust).short


def status_key(trust: float) -> str:
    return band_for(trust).key


def severity_rank(severity: str) -> int:
    return SEVERITY_RANK.get((severity or "low").lower(), 0)


_INFORMATIONAL_RULES = {
    "off_hours_activity",
    "off_hours_activity_dev",
    "role_mismatch",
}


def resolve_status(
    trust: float,
    findings: list[dict[str, Any]] | None = None,
    has_critical_chain: bool = False,
) -> dict[str, Any]:
    findings = findings or []
    base_band = band_for(trust)
    # If the only findings are informational (off-hours, role mismatch),
    # never escalate the badge above Normal regardless of accumulated trust
    # drift. Prevents demo-time false-flag walls.
    informational_only = bool(findings) and all(
        (f.get("rule") in _INFORMATIONAL_RULES) and (f.get("severity") in {"low", None})
        for f in findings
    )
    worst = max((severity_rank(f.get("severity", "low")) for f in findings), default=0)

    if has_critical_chain or worst >= SEVERITY_RANK["critical"]:
        forced = TRUST_BANDS[2]
    elif worst >= SEVERITY_RANK["medium"] and base_band.key == "normal":
        forced = TRUST_BANDS[1]
    else:
        forced = base_band

    final = forced if SEVERITY_RANK_FROM_BAND[forced.key] >= SEVERITY_RANK_FROM_BAND[base_band.key] else base_band
    # Informational-only findings (off-hours, role mismatch) should not lift a
    # Normal-band trust into Suspicious/Critical. They must NOT, however, mask
    # a genuinely critical trust score as Normal — a user sitting at 49 trust
    # is still in containment regardless of which rule produced the latest tick.
    if informational_only and final.key != "normal" and base_band.key == "normal":
        final = TRUST_BANDS[0]
    return {
        "status": final.short,
        "label": final.label,
        "key": final.key,
        "color": final.color,
        "tone": final.tone,
        "description": final.description,
        "posture": final.posture,
        "rating": final.rating,
        "trust": trust,
        "trust_band": base_band.key,
    }


def overall_session_rating(
    trust_scores: list[float],
    critical_events: int,
    chains: list[dict[str, Any]] | None = None,
) -> str:
    chains = chains or []
    if critical_events > 0 or any(c.get("severity") == "critical" for c in chains):
        return "CRITICAL"
    worst_trust = min(trust_scores) if trust_scores else 100.0
    if worst_trust < 40 or any(c.get("severity") == "high" for c in chains):
        return "HIGH"
    if worst_trust < 75:
        return "MEDIUM"
    return "LOW"


def serialize_bands() -> list[dict[str, Any]]:
    return [
        {
            "key": b.key,
            "label": b.label,
            "short": b.short,
            "minimum": b.minimum,
            "maximum": b.maximum,
            "color": b.color,
            "tone": b.tone,
            "description": b.description,
            "posture": b.posture,
            "rating": b.rating,
        }
        for b in TRUST_BANDS
    ]
