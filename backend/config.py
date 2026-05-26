"""GhostRanger - shared configuration. Single source of truth for paths, domain
constants, ML hyperparameters, scoring thresholds, and risk taxonomy.

Importing modules:
    backend.simulation.generator   (USERS, RESOURCES, ACTIONS, IPs, hours)
    backend.services.detector      (FEATURE_COLS, thresholds, history limits)
    backend.services.risk_intel    (RISK_CATEGORIES, REASON_TO_CATEGORIES)
    backend.services.sim_controller(SIM_* defaults)
    backend.train_model            (MODEL_DIR, CONTAMINATION, RANDOM_STATE)
    backend.main                   (ALLOWED_ORIGINS, USERS)
"""
from pathlib import Path

# --- Paths ---
BACKEND_DIR = Path(__file__).parent
ROOT_DIR = BACKEND_DIR.parent


def _first_existing(path_options: list[Path], required_files: list[str] | None = None) -> Path:
    for path in path_options:
        if not path.exists():
            continue
        if required_files and not all((path / file_name).exists() for file_name in required_files):
            continue
        return path
    return path_options[0]


def _first_existing_file(path_options: list[Path]) -> Path:
    for path in path_options:
        if path.exists():
            return path
    return path_options[0]


MODEL_ARTIFACTS = [
    "isolation_forest.pkl",
    "le_action.pkl",
    "le_ip.pkl",
    "score_scaler.pkl",
]

MODEL_DIR = _first_existing(
    [BACKEND_DIR / "models", ROOT_DIR / "models"],
    required_files=MODEL_ARTIFACTS,
)
DATA_PATH = _first_existing_file([
    BACKEND_DIR / "datasets" / "synthetic_logs.json",
    BACKEND_DIR / "synthetic_logs.json",
    ROOT_DIR / "synthetic_logs.json",
])
TRAIN_SAMPLE_CSV = _first_existing_file([
    BACKEND_DIR / "datasets" / "training_results_sample.csv",
    BACKEND_DIR / "training_results_sample.csv",
    ROOT_DIR / "training_results_sample.csv",
])

MODEL_FILE = MODEL_DIR / "isolation_forest.pkl"
LE_ACTION_FILE = MODEL_DIR / "le_action.pkl"
LE_IP_FILE = MODEL_DIR / "le_ip.pkl"
SCALER_FILE = MODEL_DIR / "score_scaler.pkl"
DATASET_DIR = BACKEND_DIR / "datasets"
MONITOR_ROOT = ROOT_DIR / "live_watch"

# --- Simulation domain ---
USERS = [f"ghost_{i:02d}" for i in range(1, 11)]

RESOURCES = {
    "public_readme.txt": 1,
    "quarterly_report.pdf": 3,
    "employee_directory.csv": 5,
    "payroll_2026.xlsx": 8,
    "server_root_config.yaml": 10,
}

# Normal baseline favors routine assets; anomalies carry sensitive-resource pressure.
RESOURCE_WEIGHTS = {
    "public_readme.txt": 0.44,
    "quarterly_report.pdf": 0.34,
    "employee_directory.csv": 0.22,
    "payroll_2026.xlsx": 0.0,
    "server_root_config.yaml": 0.0,
}

ACTIONS = [
    "file_access",
    "login",
    "logout",
    "file_download",
    "system_query",
    "file_create",
    "file_modify",
    "file_delete",
    "privilege_escalation",
    "firewall_disable",
    "firewall_rule_change",
    "port_open",
    "command_exec",
]
ACTION_WEIGHTS = [0.48, 0.08, 0.07, 0.12, 0.05, 0.06, 0.06, 0.02, 0.01, 0.005, 0.005, 0.005, 0.025]
NORMAL_ACTION_WEIGHTS = [0.60, 0.06, 0.05, 0.13, 0.04, 0.05, 0.05, 0.005, 0.0, 0.0, 0.0, 0.0, 0.005]

NORMAL_IP = "192.168.1.5"
ANOMALY_IPS = ["10.0.0.99", "203.0.113.42", "198.51.100.7"]
SUSPICIOUS_PORTS = [22, 23, 3389, 4444, 5900, 8080]
SUSPICIOUS_COMMANDS = ["whoami", "net user", "powershell -enc", "curl exfil", "chmod 777", "scp payroll"]

WORK_HOUR_START = 9
WORK_HOUR_END = 18
NORMAL_WORK_HOUR_START = 10
NORMAL_WORK_HOUR_END = 16

# --- Model + scoring ---
FEATURE_COLS = [
    "action_type",
    "location_ip",
    "hour_of_day",
    "day_of_week",
    "resource_importance",
    "session_duration_sec",
]

CONTAMINATION = 0.01
RANDOM_STATE = 42

# Trust score display bands (0-100) are defined ONLY in backend/core/severity.py
# (TRUST_BANDS): Normal >= 75, Suspicious 40-75, Critical < 40. The constants
# below mirror those edges for any non-display consumer; severity.py stays the
# single source of truth for the on-screen badge.
THRESHOLD_CRITICAL = 40        # trust < 40  -> Critical Threat
THRESHOLD_NORMAL_FLOOR = 75    # trust >= 75 -> Normal
THRESHOLD_SUSPICIOUS = 75      # legacy alias (Suspicious upper edge)
# Auto-recovery lockdown floor. Independent of the display bands by design:
# once trust drops to this score it cannot auto-heal — only operator unlock.
CRITICAL_LOCK_FLOOR = 60.0

# Trust evolution knobs (TrustEngine).
# TRUST_DECAY_DAMPER reduced from 0.55 → 0.30 so demos don't flap to red on
# minor signals; real attacks still drop trust because high/critical findings
# bypass is_safe_dev and the dedup window only damps SAME-rule repeats.
TRUST_DECAY_DAMPER = 0.30
TRUST_RECOVERY_RATE = 0.18      # bumped so trust returns to 100 faster on quiet ticks
TRUST_ML_WEIGHT = 0.08
TRUST_LOCKED_CEILING = 35.0

# Dev workstation profile — when active, dev-tooling commands and night-owl
# hours are tolerated. Hours widened so 24/7 work doesn't trip dev-off-hours.
DEV_PROFILE_ENABLED = True
DEV_PROFILE_HOUR_START = 0
DEV_PROFILE_HOUR_END = 23
DEV_DAMPING_FACTOR = 0.20       # firmer dampening of routine dev workflows
RULE_DEDUP_WINDOW_SEC = 90.0    # 30s → 90s so the same rule doesn't pile on
RULE_DEDUP_DAMPER = 0.10        # repeated-rule hits damped to 10% (was 25%)

# History + alert deque caps
USER_HISTORY_LIMIT = 50
ALERTS_LIMIT = 100
ACTIVITY_LIMIT = 1000

# --- Simulation controller defaults ---
SIM_DEFAULT_TICK_MS = 800           # one event every 800ms
SIM_DEFAULT_DURATION_SEC = 45       # full ramp lasts 45s
SIM_RAMP_START_PCT = 0.0            # start fully normal
SIM_RAMP_END_PCT = 0.55             # end with 55% events anomalous
SYSTEM_MODES = [
    "Demo Mode",              # synthetic users + scripted attack — deterministic
    "Real-Time Analysis",   # real telemetry only — visible live feed
    "Enterprise Mode",        # enterprise trust damping with synthetic replay
    "Enterprise Simulation",  # large dataset replay — synthetic
    "Live Monitoring Mode",   # real telemetry only — no synthetic injection
    "Hybrid Mode",            # real telemetry + simulated attacker side-by-side
]
LIVE_ONLY_MODES = {"Live Monitoring Mode", "Real-Time Analysis"}
HYBRID_MODES = {"Hybrid Mode"}

# --- Demo determinism ---
# Default seed used by Demo Mode so the same attack story plays every time.
DEMO_DEFAULT_SEED = 20260507
# User who is "the compromised account" in the default demo storyline.
DEMO_COMPROMISED_USER = "ghost_05"
# Stage timings (seconds since start) used by SimController demo storyline.
DEMO_STAGE_TIMINGS = {
    "baseline_until_sec": 8.0,
    "drift_until_sec": 22.0,
    "escalation_until_sec": 45.0,
}

# --- Risk taxonomy (Breach Intel Panel) ---
# Six categories the dashboard tile-grid maps to.
RISK_CATEGORIES = [
    "Credential Abuse",
    "Insider Threat",
    "Data Exfiltration",
    "Behavioral Anomaly",
    "Unusual Access Pattern",
    "Privilege Misuse",
    "Firewall Tampering",
    "File Integrity Risk",
]

# Maps detector reason fragments → risk categories.
# Multi-mapping is intentional: one reason can light up multiple tiles.
# Keys are matched case-insensitively as substrings against reason text.
REASON_TO_CATEGORIES = {
    "off-hours activity":              ["Unusual Access Pattern", "Behavioral Anomaly"],
    "outside expected work hours":     ["Unusual Access Pattern", "Behavioral Anomaly"],
    "high-sensitivity resource":       ["Privilege Misuse"],
    "abnormally short session":        ["Behavioral Anomaly"],
    "unrecognized ip":                 ["Credential Abuse", "Insider Threat"],
    "non-standard ip":                 ["Unusual Access Pattern"],
    "download of sensitive file":      ["Data Exfiltration", "Insider Threat"],
    "sensitive file download":         ["Data Exfiltration", "Insider Threat"],
    "privilege escalation":            ["Privilege Misuse", "Insider Threat"],
    "firewall":                        ["Firewall Tampering", "Privilege Misuse"],
    "suspicious port":                 ["Firewall Tampering", "Unusual Access Pattern"],
    "abnormal file":                   ["File Integrity Risk", "Insider Threat"],
    "burst activity":                  ["Behavioral Anomaly", "Insider Threat"],
    "suspicious command":              ["Credential Abuse", "Privilege Misuse"],
    "antivirus":                       ["Privilege Misuse", "Behavioral Anomaly"],
    "service creation":                ["Privilege Misuse", "Insider Threat"],
    "scheduled-task":                  ["Privilege Misuse", "Behavioral Anomaly"],
    "startup persistence":             ["Privilege Misuse", "Insider Threat"],
    "connection enumeration":          ["Unusual Access Pattern", "Behavioral Anomaly"],
}

# How long a tile stays "active" (lit) after its last evidence event, in seconds.
RISK_TILE_TTL_SEC = 25

# --- CORS ---
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]
