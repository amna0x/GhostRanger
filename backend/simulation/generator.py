"""Deterministic synthetic behavioral log generator."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from random import Random

from backend.config import (
    ACTIONS,
    ANOMALY_IPS,
    DATA_PATH,
    DATASET_DIR,
    NORMAL_ACTION_WEIGHTS,
    NORMAL_IP,
    NORMAL_WORK_HOUR_END,
    NORMAL_WORK_HOUR_START,
    RANDOM_STATE,
    RESOURCE_WEIGHTS,
    RESOURCES,
    SUSPICIOUS_COMMANDS,
    SUSPICIOUS_PORTS,
    USERS,
)

ARCHETYPES = [
    "off_hours_intruder",
    "data_hoarder",
    "rapid_recon",
    "privilege_abuse",
    "firewall_tamper",
    "file_integrity_attack",
    "suspicious_command",
]


def _normal_event(now: datetime, rng: Random) -> dict:
    resource_name = rng.choices(
        list(RESOURCE_WEIGHTS.keys()),
        weights=list(RESOURCE_WEIGHTS.values()),
    )[0]
    action = rng.choices(ACTIONS, weights=NORMAL_ACTION_WEIGHTS)[0]
    if action in {"login", "logout"}:
        resource_name = "public_readme.txt"
        duration = rng.randint(180, 1200)
    elif action == "system_query":
        resource_name = rng.choice(["public_readme.txt", "quarterly_report.pdf"])
        duration = rng.randint(240, 1400)
    elif action == "file_download":
        resource_name = rng.choice(["public_readme.txt", "quarterly_report.pdf", "employee_directory.csv"])
        duration = rng.randint(420, 1800)
    elif action == "command_exec":
        resource_name = "public_readme.txt"
        duration = rng.randint(180, 900)
    else:
        duration = rng.randint(420, 2800)
    return {
        "ts": now - timedelta(days=rng.randint(0, 14), hours=rng.randint(0, 23)),
        "action": action,
        "ip": NORMAL_IP,
        "hour": rng.randint(NORMAL_WORK_HOUR_START, NORMAL_WORK_HOUR_END),
        "day": rng.randint(0, 4),
        "resource": resource_name,
        "importance": RESOURCES[resource_name],
        "duration": duration,
        "metadata": {
            "file_name": resource_name,
            "status": "success",
            "directory": "/corp/shared",
            "command": "dir" if action == "command_exec" else None,
        },
    }


def _anomaly_event(now: datetime, archetype: str, rng: Random) -> dict:
    base = _normal_event(now, rng)
    if archetype == "off_hours_intruder":
        base["hour"] = rng.choice([1, 2, 3, 4, 23])
        base["ip"] = rng.choice(ANOMALY_IPS)
        base["duration"] = rng.randint(20, 120)
    elif archetype == "data_hoarder":
        base["action"] = "file_download"
        base["resource"] = "payroll_2026.xlsx" if rng.random() < 0.5 else "server_root_config.yaml"
        base["importance"] = RESOURCES[base["resource"]]
        base["duration"] = rng.randint(30, 200)
    elif archetype == "rapid_recon":
        base["action"] = "system_query"
        base["duration"] = rng.randint(5, 30)
        base["importance"] = rng.randint(7, 10)
    elif archetype == "privilege_abuse":
        base["action"] = "privilege_escalation"
        base["resource"] = "server_root_config.yaml"
        base["importance"] = 10
        base["duration"] = rng.randint(10, 90)
    elif archetype == "firewall_tamper":
        base["action"] = rng.choice(["firewall_disable", "firewall_rule_change", "port_open"])
        base["resource"] = "server_root_config.yaml"
        base["importance"] = 10
        base["metadata"]["port"] = rng.choice(SUSPICIOUS_PORTS)
        base["metadata"]["rule_change"] = rng.choice(["allow inbound", "disable logging", "open admin port"])
    elif archetype == "file_integrity_attack":
        base["action"] = rng.choice(["file_create", "file_modify", "file_delete"])
        base["resource"] = rng.choice(["payroll_2026.xlsx", "server_root_config.yaml"])
        base["importance"] = RESOURCES[base["resource"]]
        base["duration"] = rng.randint(15, 160)
        base["metadata"]["directory"] = rng.choice(["/etc/security", "/finance/payroll", "/srv/app/config"])
    elif archetype == "suspicious_command":
        base["action"] = "command_exec"
        base["duration"] = rng.randint(4, 55)
        base["importance"] = rng.randint(7, 10)
        base["metadata"]["command"] = rng.choice(SUSPICIOUS_COMMANDS)
        base["metadata"]["directory"] = rng.choice(["/tmp", "/etc", "/var/log"])
    base["metadata"]["file_name"] = base["resource"]
    base["metadata"]["archetype"] = archetype
    return base


def generate_one_event(
    anomaly: bool = False,
    user_id: str | None = None,
    now: datetime | None = None,
    rng: Random | None = None,
) -> dict:
    """Single event used by SimController for per-tick streaming."""
    rng = rng or Random(RANDOM_STATE)
    now = now or datetime.now()
    raw = _anomaly_event(now, rng.choice(ARCHETYPES), rng) if anomaly else _normal_event(now, rng)
    metadata = {k: v for k, v in raw["metadata"].items() if v is not None}
    if anomaly:
        # Mark synthetic anomaly events so the baseline learner cannot
        # absorb them as "routine" — otherwise repeated demo runs train
        # the system to ignore the very attacks it is supposed to detect.
        metadata["anomaly"] = True
        metadata["is_anomaly"] = True
        metadata["synthetic"] = True
    return {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id or rng.choice(USERS),
        "feature_vector": {
            "action_type": raw["action"],
            "location_ip": raw["ip"],
            "hour_of_day": raw["hour"],
            "day_of_week": raw["day"],
            "resource_importance": raw["importance"],
            "session_duration_sec": raw["duration"],
        },
        "metadata": metadata,
    }


def generate_ghost_logs(
    total_events: int = 5000,
    anomaly_pct: float = 0.01,
    quiet: bool = False,
    users: list[str] | None = None,
    seed: int = RANDOM_STATE,
) -> list[dict]:
    """Bulk generation used by training pipeline + manual inject endpoint."""
    if not quiet:
        print(f"GhostRanger sim: {total_events} events ({anomaly_pct:.1%} anomalies)")
    rng = Random(seed)
    cohort = users or USERS
    return [
        generate_one_event(
            anomaly=rng.random() < anomaly_pct,
            user_id=rng.choice(cohort),
            rng=rng,
        )
        for _ in range(total_events)
    ]


def build_dataset(name: str, users: list[str], total_events: int, anomaly_pct: float, seed: int) -> dict:
    events = generate_ghost_logs(total_events, anomaly_pct, quiet=True, users=users, seed=seed)
    compromised = users[-2:]
    suspicious = users[-4:-2] if len(users) >= 4 else users[-1:]
    for idx, event in enumerate(events):
        uid = event["user_id"]
        persona = (
            "compromised_account" if uid in compromised
            else "suspicious_insider" if uid in suspicious
            else "normal_employee"
        )
        if uid in compromised and idx % 3 == 0:
            event = generate_one_event(anomaly=True, user_id=uid, rng=Random(seed + idx))
            persona = "compromised_account"
        elif uid in suspicious and idx % 5 == 0:
            event = generate_one_event(anomaly=True, user_id=uid, rng=Random(seed + idx))
            persona = "suspicious_insider"
        event["metadata"]["persona"] = persona
        events[idx] = event
    return {
        "id": name,
        "name": name.replace("_", " ").title(),
        "users": users,
        "events": events,
        "description": f"{len(users)} users with normal, suspicious insider, and compromised account behavior.",
    }


def write_demo_datasets() -> None:
    DATASET_DIR.mkdir(exist_ok=True)
    datasets = [
        build_dataset("demo_7_users", USERS[:7], 5200, 0.18, RANDOM_STATE + 7),
        build_dataset("enterprise_7_users", USERS[:7], 5400, 0.20, RANDOM_STATE + 21),
        build_dataset("enterprise_10_users", USERS[:10], 6400, 0.16, RANDOM_STATE + 10),
    ]
    for dataset in datasets:
        path = DATASET_DIR / f"{dataset['id']}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dataset, f, indent=2)


if __name__ == "__main__":
    write_demo_datasets()
    final_data = generate_ghost_logs(5000)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(final_data, f, indent=2)
    print(f"Generated {len(final_data)} events -> {DATA_PATH}")
