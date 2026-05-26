"""Determinism harness — replays the same dataset twice through the exact
load-active path and reports whether per-user trust is reproducible.

Accuracy here == reproducibility: a trustworthy detector must return the
SAME trust score for the SAME input every time.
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
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 400


def run_once() -> dict[str, float]:
    det = require_detector()
    # Mirror the exact in-app load-active path.
    det.reset(keep_users=dataset_manager.active_users())
    risk_intel.reset()
    raw = json.load(open(DATASET))
    events = raw if isinstance(raw, list) else raw["events"]
    events = events[:LIMIT]
    det.analyze_batch([_mark_log_input(e) for e in events])
    return {u: round(v, 4) for u, v in sorted(det.state.user_trust.items())}


def main() -> int:
    a = run_once()
    b = run_once()
    print("run1:", a)
    print("run2:", b)
    diffs = {u: (a.get(u), b.get(u)) for u in set(a) | set(b) if a.get(u) != b.get(u)}
    if diffs:
        print(f"\nNON-DETERMINISTIC — {len(diffs)} user(s) diverged:")
        for u, (x, y) in diffs.items():
            print(f"  {u}: {x} -> {y}  (delta {round((y or 0)-(x or 0),3)})")
        return 1
    print("\nDETERMINISTIC — identical across runs (100% reproducible).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
