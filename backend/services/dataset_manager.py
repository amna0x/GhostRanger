"""Dataset registry for demo, uploaded, and generated log sources."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from backend.config import DATASET_DIR
from backend.simulation.generator import write_demo_datasets


class DatasetManager:
    def __init__(self) -> None:
        DATASET_DIR.mkdir(exist_ok=True)
        if not any(DATASET_DIR.glob("*.json")):
            write_demo_datasets()
        self.active_id = self._first_dataset_id()

    def _first_dataset_id(self) -> str | None:
        files = sorted(DATASET_DIR.glob("*.json"))
        return files[0].stem if files else None

    def _path(self, dataset_id: str) -> Path:
        safe = "".join(ch for ch in dataset_id if ch.isalnum() or ch in {"_", "-"})
        return DATASET_DIR / f"{safe}.json"

    def _load(self, dataset_id: str) -> dict[str, Any]:
        path = self._path(dataset_id)
        if not path.exists():
            raise FileNotFoundError(dataset_id)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            data = {"id": dataset_id, "name": dataset_id, "events": data}
        data.setdefault("id", dataset_id)
        data.setdefault("name", dataset_id.replace("_", " ").title())
        data.setdefault("events", [])
        data.setdefault("users", sorted({e.get("user_id") for e in data["events"] if e.get("user_id")}))
        return data

    @staticmethod
    def _stats(data: dict[str, Any]) -> dict[str, Any]:
        events = data.get("events", [])
        status = Counter((e.get("metadata") or {}).get("persona", "unknown") for e in events)
        actions = Counter((e.get("feature_vector") or {}).get("action_type", "unknown") for e in events)
        users = sorted({e.get("user_id") for e in events if e.get("user_id")})
        critical_actions = {"privilege_escalation", "firewall_disable", "firewall_rule_change", "port_open", "file_delete"}
        return {
            "events": len(events),
            "users": len(users),
            "personas": dict(status),
            "top_actions": actions.most_common(6),
            "critical_seed_events": sum(1 for e in events if (e.get("feature_vector") or {}).get("action_type") in critical_actions),
        }

    def list_datasets(self) -> dict[str, Any]:
        datasets = []
        for path in sorted(DATASET_DIR.glob("*.json")):
            data = self._load(path.stem)
            datasets.append({
                "id": data["id"],
                "name": data["name"],
                "description": data.get("description", ""),
                "active": data["id"] == self.active_id,
                "stats": self._stats(data),
            })
        return {"active_id": self.active_id, "datasets": datasets}

    def active_summary(self) -> dict[str, Any] | None:
        if not self.active_id:
            return None
        data = self._load(self.active_id)
        return {
            "id": data["id"],
            "name": data["name"],
            "description": data.get("description", ""),
            "stats": self._stats(data),
            "users": data.get("users", []),
        }

    def active_users(self) -> list[str]:
        summary = self.active_summary()
        return summary.get("users", []) if summary else []

    def select(self, dataset_id: str) -> dict[str, Any]:
        data = self._load(dataset_id)
        self.active_id = data["id"]
        return self.active_summary()

    def upload(self, name: str, events: list[dict[str, Any]], description: str = "") -> dict[str, Any]:
        dataset_id = name.lower().strip().replace(" ", "_")[:60] or "uploaded_dataset"
        payload = {
            "id": dataset_id,
            "name": name,
            "description": description or "Uploaded JSON log file.",
            "events": events,
            "users": sorted({e.get("user_id") for e in events if e.get("user_id")}),
        }
        with open(self._path(dataset_id), "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        self.active_id = dataset_id
        return self.active_summary()

    def active_events(self, limit: int | None = None) -> list[dict[str, Any]]:
        if not self.active_id:
            return []
        events = self._load(self.active_id).get("events", [])
        return events[:limit] if limit else events
