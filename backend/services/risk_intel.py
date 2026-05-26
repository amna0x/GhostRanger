"""Risk Intelligence — drives the Breach Intel Panel (bingo-style risk grid).

Every event the detector produces carries `reasons` (off-hours, sensitive
download, etc.). RiskIntel maps those reasons into a fixed taxonomy of six
risk categories and tracks per-category state: active flag, hit count, and
last-evidence record. The dashboard polls /api/breach-intel and lights tiles
that have been hit within RISK_TILE_TTL_SEC.

Reasons → categories mapping is centralized in config.REASON_TO_CATEGORIES so
the taxonomy stays a single source of truth.
"""
from __future__ import annotations

import time
from typing import Any

from backend.config import REASON_TO_CATEGORIES, RISK_CATEGORIES, RISK_TILE_TTL_SEC


class RiskIntel:
    def __init__(self) -> None:
        self.state: dict[str, dict[str, Any]] = {
            cat: {"hits": 0, "last_ts": 0.0, "last_evidence": None}
            for cat in RISK_CATEGORIES
        }

    @staticmethod
    def _categories_for_reason(reason: str) -> list[str]:
        lowered = reason.lower()
        for fragment, cats in REASON_TO_CATEGORIES.items():
            if fragment in lowered:
                return cats
        return []

    def record_event(self, analysis: dict[str, Any]) -> list[str]:
        """Update tile state from a scored event. Returns the list of categories
        that lit up on this event (used to tag activity-feed entries)."""
        reasons = analysis.get("reasons") or []
        if not reasons:
            analysis["risk_categories"] = []
            return []
        triggered: set[str] = set()
        now = time.time()
        for reason in reasons:
            for cat in self._categories_for_reason(reason):
                triggered.add(cat)
                rec = self.state[cat]
                rec["hits"] += 1
                rec["last_ts"] = now
                rec["last_evidence"] = {
                    "reason": reason,
                    "user_id": analysis.get("user_id"),
                    "trust_score": analysis.get("trust_score"),
                    "status": analysis.get("status"),
                    "event_id": analysis.get("event_id"),
                    "timestamp": analysis.get("timestamp"),
                }
        analysis["risk_categories"] = sorted(triggered)
        return analysis["risk_categories"]

    def snapshot(self) -> dict[str, Any]:
        """Tile state for the dashboard. `active` = lit within TTL window."""
        now = time.time()
        tiles = []
        for cat in RISK_CATEGORIES:
            rec = self.state[cat]
            age = now - rec["last_ts"] if rec["last_ts"] else None
            active = age is not None and age <= RISK_TILE_TTL_SEC
            tiles.append({
                "category": cat,
                "active": active,
                "hits": rec["hits"],
                "age_sec": round(age, 1) if age is not None else None,
                "last_evidence": rec["last_evidence"],
            })
        return {
            "tiles": tiles,
            "active_count": sum(1 for t in tiles if t["active"]),
            "total_hits": sum(t["hits"] for t in tiles),
        }

    def reset(self) -> None:
        for cat in RISK_CATEGORIES:
            self.state[cat] = {"hits": 0, "last_ts": 0.0, "last_evidence": None}
