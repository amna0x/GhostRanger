# GhostUser - Session Context

Persistent state for AI-Powered Insider Threat Detection System.

## Project Snapshot

- Goal: simulate and detect insider threats via behavioral anomaly detection.
- Event: Gomal DevArena 2026. See `Rules.md`.
- Stack: FastAPI, scikit-learn Isolation Forest, Pandas/NumPy, React, Tailwind, Recharts.
- Core story: real-time trust degradation with explainable reasons + breach-intelligence risk board.

## Architecture

```text
Simulation Engine -> AI Detector -> Risk Intelligence -> FastAPI REST API -> React Dashboard
```

```text
backend/config.py                 # constants, paths, thresholds, risk taxonomy
backend/simulation/generator.py   # normal baseline + anomaly archetypes
backend/train_model.py            # Isolation Forest training
backend/services/detector.py      # scoring, trust, alerts, activity, metrics
backend/services/risk_intel.py    # breach-intelligence tile state
backend/services/sim_controller.py # async demo ramp simulator
backend/main.py                   # FastAPI app + REST routes
models/                           # pickled model, encoders, scaler

frontend/src/api/client.js
frontend/src/hooks/usePoll.js
frontend/src/pages/Dashboard.jsx
frontend/src/services/dashboardSummary.js
frontend/src/components/*
```

## Done

- [x] FastAPI backend with schema-first REST endpoints.
- [x] Synthetic simulator with normal baseline + anomaly archetypes: off-hours intruder, data hoarder, rapid recon.
- [x] Isolation Forest training pipeline + persisted artifacts.
- [x] Inference engine outputs anomaly score, trust score, status, reasons.
- [x] Rolling user history, activity stream, alert queue, behavioral metrics.
- [x] Async `Start Simulation` flow: normal -> gradual anomaly ramp -> trust drop.
- [x] Breach Intelligence Panel: six risk tiles, dynamic evidence, TTL glow.
- [x] React dashboard: trust command center, live feed, alert stack, timeline, metrics rail, user matrix.
- [x] Frontend structure includes `api/`, `components/`, `hooks/`, `pages/`, `services/`.
- [x] README created with structure, endpoint list, example JSON, run steps, improvements.
- [x] Caveman plugin added repo-local and global marketplace.

## Latest Fixes

- Fixed `backend/config.py` model path resolver. Empty `backend/models/` no longer masks real root `models/`.
- Tuned simulator baseline. Normal stream now avoids sensitive root config, anomalous `system_query`, and edge-hour noise.
- Lowered suspicious threshold to `55` for cleaner demo: normal stays stable, anomalies still alert.
- Added `risk_categories` to analysis objects so activity/alerts match risk-board activation.
- Refactored frontend composition into `frontend/src/pages/Dashboard.jsx`.

## Stabilization pass (2026-05-06)

- Removed legacy root duplicates: `Event.py`, `ai_module.py`, `train_model.py`, `config.py`, `__pycache__`. Only `backend/` versions remain.
- Consolidated artifacts: moved `models/*.pkl`, `synthetic_logs.json`, `training_results_sample.csv` under `backend/`.
- `main.py` now a thin launcher: `from backend.main import app` + `uvicorn.run` entry.
- `backend/api/__init__.py` reduced to namespace marker (was a duplicate FastAPI app).
- `backend/main.py` hardened:
  - Request logging middleware (`METHOD path -> status (Xms)`).
  - Three exception handlers: `RequestValidationError` (422), `HTTPException`, `Exception` (500). Uniform JSON envelope.
  - Detector load failure → degraded mode: `/api/health` reports `degraded`, dependent routes return 503 instead of crashing.
  - Added `/` and `/api/` root endpoints with docs pointer.
- Frontend `client.js` rewritten: structured error objects (`kind`, `status`, `payload`), full endpoint coverage (`getActivity`, `getMetrics`, `getBreachIntel`, `analyzeBatch`, `simulationStatus`, etc.).
- Frontend resilience: red banner in `Dashboard.jsx` when API unreachable; sim start/stop swallow errors so UI doesn't crash.
- Trust meter SVG circle now animates: `transition: stroke-dashoffset 700ms ease`.
- Added `ARCHITECTURE.md` — one-page layer-contracts doc for Best Architecture award.

## Verification

- Backend import: `from backend.main import app` passes.
- Direct route smoke:
  - 5 normal events -> `Normal`, `0` active risk tiles.
  - 5 anomaly events -> `Suspicious`, `4` active risk tiles.
- Score sample:
  - 100 normal events: average trust about `78`, only few under `55`.
  - 100 anomaly events: average trust about `35`, most under `55`.
- Frontend build: `npm.cmd run build` passes.
- Build warning: Recharts bundle over 500 KB. Acceptable for hackathon; code-split later if needed.
- FastAPI `TestClient` unavailable because `httpx` package missing. Direct route smoke used instead.

## Active Work

- [ ] Pitch script: problem -> live demo -> architecture -> business value.
- [ ] Architecture diagram for deck: Simulation -> Sklearn -> FastAPI -> React.
- [ ] Rehearse full demo on laptop: `start.bat`, dashboard, Start Simulation.
- [ ] Optional: CSV export for alerts.
- [ ] Optional: WebSocket stream instead of polling.
- [ ] Optional: role-aware user baselines.

## Run

Backend:

```bash
uvicorn backend.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm run dev
```

Windows:

```bat
start.bat
```

Pre-seed:

```bat
seed-demo.bat
```

Open:

```text
Dashboard: http://localhost:5173
API docs:  http://localhost:8000/docs
```

## Handoff Notes

- Use `C:\Users\amnak\AppData\Local\Python\bin\python.exe`; Windows Store `python.exe` alias may fail.
- PowerShell may block `npm.ps1`; use `npm.cmd`.
- Vite/esbuild build may require escalation because helper spawn can hit sandbox `EPERM`.
- Caveman mode active until user says `stop caveman` or `normal mode`.
