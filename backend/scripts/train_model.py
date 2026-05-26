"""Train Isolation Forest on synthetic logs and persist artifacts to MODEL_DIR.

Run:
    python -m backend.scripts.train_model
"""
import json

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import LabelEncoder, MinMaxScaler

from backend.config import (
    CONTAMINATION,
    DATA_PATH,
    FEATURE_COLS,
    LE_ACTION_FILE,
    LE_IP_FILE,
    MODEL_DIR,
    MODEL_FILE,
    RANDOM_STATE,
    SCALER_FILE,
    TRAIN_SAMPLE_CSV,
)


def train_and_save_model(data_path=DATA_PATH) -> None:
    print("Loading data...")
    with open(data_path, "r") as f:
        data = json.load(f)

    df = pd.DataFrame([e["feature_vector"] for e in data])[FEATURE_COLS]

    print("Encoding categorical features...")
    le_action = LabelEncoder()
    le_ip = LabelEncoder()
    df["action_type"] = le_action.fit_transform(df["action_type"])
    df["location_ip"] = le_ip.fit_transform(df["location_ip"])

    print("Training Isolation Forest...")
    model = IsolationForest(contamination=CONTAMINATION, random_state=RANDOM_STATE)
    model.fit(df)

    raw_scores = model.decision_function(df)
    scaler = MinMaxScaler(feature_range=(0, 100))
    df["trust_score"] = scaler.fit_transform(raw_scores.reshape(-1, 1)).round(2)
    df["anomaly_label"] = model.predict(df[FEATURE_COLS])

    print("Saving artifacts...")
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_FILE)
    joblib.dump(le_action, LE_ACTION_FILE)
    joblib.dump(le_ip, LE_IP_FILE)
    joblib.dump(scaler, SCALER_FILE)

    df.to_csv(TRAIN_SAMPLE_CSV, index=False)
    print(f"Done. Artifacts -> {MODEL_DIR}")

    print("\nTop 5 worst anomalies (lowest trust):")
    print(df.sort_values(by="trust_score").head(5)[
        ["trust_score", "hour_of_day", "resource_importance", "session_duration_sec"]
    ])


if __name__ == "__main__":
    train_and_save_model()
