"""MLEngine — Isolation Forest inference layer.

Loads model artifacts once. Pure scoring; no rules, no trust, no state.
"""
from __future__ import annotations

import warnings
from typing import Any

import joblib
import pandas as pd

from backend.config import (
    FEATURE_COLS,
    LE_ACTION_FILE,
    LE_IP_FILE,
    MODEL_FILE,
    SCALER_FILE,
)

warnings.filterwarnings("ignore", category=UserWarning)


class MLEngine:
    def __init__(self) -> None:
        self.model = joblib.load(MODEL_FILE)
        self.le_action = joblib.load(LE_ACTION_FILE)
        self.le_ip = joblib.load(LE_IP_FILE)
        self.scaler = joblib.load(SCALER_FILE)

    def _encode(self, encoder, value: str) -> int:
        try:
            return int(encoder.transform([value])[0])
        except ValueError:
            return -1

    def score(self, vector: dict[str, Any]) -> dict[str, float]:
        stable = {col: vector.get(col) for col in FEATURE_COLS}
        df = pd.DataFrame([stable])[FEATURE_COLS]
        df["action_type"] = self._encode(self.le_action, str(vector.get("action_type", "")))
        df["location_ip"] = self._encode(self.le_ip, str(vector.get("location_ip", "")))
        raw = float(self.model.decision_function(df)[0])
        anomaly_score = round(max(0.0, min(1.0, 0.5 - raw)), 4)
        model_trust = float(self.scaler.transform([[raw]])[0][0])
        model_trust = round(max(0.0, min(100.0, model_trust)), 2)
        return {"raw_score": raw, "anomaly_score": anomaly_score, "model_trust": model_trust}
