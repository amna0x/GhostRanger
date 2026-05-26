# GhostRanger Architecture

Current runtime:

```text
Telemetry / Simulation
  -> ThreatDetector
  -> ML + Rules
  -> Trust + Correlation + RiskIntel
  -> WebSocket Broker
  -> User Dashboard + Admin SOC Dashboard
```

Trust bands:

| Band | Range | Color | Meaning |
|---|---:|---|---|
| Normal | 81-100 | Green | baseline behavior |
| Suspicious | 56-80 | Amber | analyst review |
| Critical Threat | 0-55 | Red | containment review |

Important files:

- `backend/core/severity.py` is backend severity source of truth.
- `frontend/src/lib/severity.js` mirrors backend thresholds.
- `backend/services/telemetry_engine.py` normalizes local endpoint telemetry.
- `backend/services/rule_engine.py` owns deterministic high-signal detections.
- `backend/services/report_generator.py` builds grounded executive reports.
- `frontend/src/pages/Dashboard.jsx` is end-user dashboard.
- `frontend/src/pages/admin/AdminDashboard.jsx` is admin/SOC dashboard.

See:

- `ADMIN_DASHBOARD.md`
- `TELEMETRY_FLOW.md`
- `REPORTING_SYSTEM.md`
- `DEMO_GUIDE.md`
