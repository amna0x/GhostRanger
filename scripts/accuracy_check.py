"""Persona-band accuracy harness.

The enterprise dataset carries a hidden ground truth in metadata.persona:
  normal_employee     -> should stay healthy (not critical)
  suspicious_insider   -> should read as suspicious
  compromised_account  -> should read as critical

We replay the FULL file exactly like the in-app load-active path, then check
each user's final trust band against the expected band for its persona.
Accuracy = correct users / total users. Runs twice to also assert the score
is reproducible (a "random" detector is worthless however accurate once).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.api.routes.datasets import _mark_log_input
from backend.app_context import dataset_manager, risk_intel, require_detector

DATASET = "backend/datasets/enterprise_10_users.json"
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 6400

# Expected band per persona. Bands: healthy >=61, suspicious 35-75, critical <=40.
# Ranges overlap on purpose — we only fail a user if it lands in the clearly
# wrong zone (e.g. a normal employee gone critical, or a compromised account
# still healthy).
def correct(persona: str, trust: float) -> bool:
    if persona == "normal_employee":
        return trust >= 55.0
    if persona == "suspicious_insider":
        return 20.0 <= trust <= 80.0
    if persona == "compromised_account":
        return trust <= 45.0
    return True


def run_once() -> tuple[dict[str, float], dict[str, str]]:
    det = require_detector()
    det.reset(keep_users=dataset_manager.active_users())
    risk_intel.reset()
    raw = json.load(open(DATASET))
    ev = raw if isinstance(raw, list) else raw["events"]
    persona = {}
    for e in ev:
        persona.setdefault(e["user_id"], (e.get("metadata") or {}).get("persona"))
    det.analyze_batch([_mark_log_input(e) for e in ev[:LIMIT]])
    trust = {u: round(v, 2) for u, v in sorted(det.state.user_trust.items())}
    return trust, persona


REPRO_TOLERANCE = 0.05


def _drift(a: dict[str, float], b: dict[str, float]) -> dict[str, tuple[float, float]]:
    keys = set(a) | set(b)
    return {
        k: (a.get(k), b.get(k))
        for k in keys
        if k not in a or k not in b or abs(a[k] - b[k]) > REPRO_TOLERANCE
    }


def main() -> int:
    t1, persona = run_once()
    t2, _ = run_once()
    drift = _drift(t1, t2)
    reproducible = not drift

    rows = []
    hits = 0
    for u in sorted(t1):
        p = persona.get(u, "?")
        ok = correct(p, t1[u])
        hits += ok
        rows.append((u, p, t1[u], "OK" if ok else "WRONG"))

    acc = round(100 * hits / len(t1), 1) if t1 else 0.0
    print(f"events={LIMIT}  accuracy={acc}%  ({hits}/{len(t1)})  reproducible={reproducible}")
    for u, p, tr, v in rows:
        print(f"  {u:9s} {p:20s} trust={tr:6.2f}  {v}")
    if not reproducible:
        print(f"  ! scores differ between runs by > {REPRO_TOLERANCE}:", drift)
    return 0 if (acc >= 90.0 and reproducible) else 1


if __name__ == "__main__":
    sys.exit(main())
