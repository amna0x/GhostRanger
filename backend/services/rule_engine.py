"""RuleEngine — explainable behavioral rules with dev-profile awareness.

Key behavior:
- Off-hours uses adaptive window (dev profile widens 7-23) and emits
  "outside typical activity window" wording with reduced impact.
- Safe dev actions (ide_activity, source_control, build_process,
  package_management, developer_tool, backend_server) get a much smaller
  rule footprint so a developer using a terminal stays "Normal".
- Truly dangerous commands still escalate via the dangerous-command path
  in `command_classifier`.
"""
from __future__ import annotations

from typing import Any

from backend.config import (
    ANOMALY_IPS,
    DEV_PROFILE_ENABLED,
    DEV_PROFILE_HOUR_END,
    DEV_PROFILE_HOUR_START,
    NORMAL_IP,
    SUSPICIOUS_COMMANDS,
    SUSPICIOUS_PORTS,
    WORK_HOUR_END,
    WORK_HOUR_START,
)
from backend.services.behavior_profiles import action_expected, normalize_persona


MITIGATIONS = {
    "off_hours_activity": "Confirm user works late shifts or weekend; raise if unexpected.",
    "access_frequency": "Throttle session and queue events for SOC review.",
    "unusual_directory_access": "Inspect directory permissions and audit recent reads.",
    "privilege_escalation": "Revoke elevated tokens and require manager approval.",
    "firewall_modification": "Restore baseline firewall policy and preserve audit logs.",
    "abnormal_file_change": "Snapshot affected files and check integrity history.",
    "burst_activity": "Rate-limit account and flag for analyst review.",
    "suspicious_command": "Capture command history and isolate the endpoint if confirmed.",
    "antivirus_disable": "Re-enable endpoint protection and preserve Defender/security logs.",
    "service_creation": "Review new service binary path, signer, and creation account.",
    "scheduled_task": "Disable unauthorized scheduled task and inspect persistence indicators.",
    "persistence_attempt": "Remove persistence entry and verify startup/run keys.",
    "model_deviation": "Compare event with learned baseline; monitor next events.",
    "lateral_movement": "Quarantine source host and review network logs.",
    "rapid_deletion": "Snapshot file system and verify backup integrity.",
    "network_recon": "Confirm administrative intent; review adjacent connection attempts.",
    "remote_shell": "Validate SSH target and account intent; inspect auth logs if unexpected.",
    "role_mismatch": "Confirm whether this tool is expected for the user's role.",
    "credential_dumping": "Isolate endpoint and rotate credentials; preserve memory and Security logs.",
    "mass_deletion": "Pause destructive process and verify backup integrity.",
}

SYSTEM_AREAS = {
    "off_hours_activity": "Identity and Access",
    "access_frequency": "Behavior Analytics",
    "unusual_directory_access": "Data Access",
    "privilege_escalation": "Privilege Management",
    "firewall_modification": "Network Firewall",
    "abnormal_file_change": "File Integrity",
    "burst_activity": "Endpoint Activity",
    "suspicious_command": "Command Execution",
    "antivirus_disable": "Endpoint Protection",
    "service_creation": "Windows Services",
    "scheduled_task": "Task Scheduler",
    "persistence_attempt": "Persistence",
    "model_deviation": "ML Anomaly Model",
    "lateral_movement": "Network Path",
    "rapid_deletion": "File Integrity",
    "network_recon": "Network Reconnaissance",
    "remote_shell": "Remote Access",
    "role_mismatch": "Role Baseline",
    "credential_dumping": "Credential Access",
    "mass_deletion": "File Integrity",
}

# Severity / impact tuned smaller. Critical and high still real, but no single
# event yanks the score by 22 anymore.
RULE_IMPACTS = {
    "off_hours_activity":              {"severity": "low",      "impact": -0.6},
    "off_hours_activity_dev":          {"severity": "low",      "impact": -0.05},
    "unusual_directory_access_ip":     {"severity": "high",     "impact": -5.0},
    "model_deviation_ip":              {"severity": "low",      "impact": -1.5},
    "unusual_directory_access_imp":    {"severity": "medium",   "impact": -2.5},
    "burst_activity_short":            {"severity": "medium",   "impact": -2.5},
    "abnormal_file_change_dl":         {"severity": "high",     "impact": -6.0},
    "privilege_escalation":            {"severity": "critical", "impact": -12.0},
    "firewall_modification":           {"severity": "critical", "impact": -11.0},
    "firewall_modification_high":      {"severity": "high",     "impact": -7.0},
    "firewall_port":                   {"severity": "high",     "impact": -4.0},
    "abnormal_file_change":            {"severity": "high",     "impact": -5.5},
    "rapid_deletion":                  {"severity": "high",     "impact": -5.0},
    "suspicious_command":              {"severity": "critical", "impact": -10.0},
    "antivirus_disable":               {"severity": "critical", "impact": -12.0},
    "service_creation":                {"severity": "critical", "impact": -10.0},
    "scheduled_task":                  {"severity": "critical", "impact": -10.0},
    "persistence_attempt":             {"severity": "critical", "impact": -11.0},
    "access_frequency":                {"severity": "medium",   "impact": -3.0},
    "model_deviation":                 {"severity": "medium",   "impact": -2.5},
    "network_recon":                   {"severity": "medium",   "impact": -2.0},
    "remote_shell":                    {"severity": "high",     "impact": -5.0},
    "remote_shell_dev":                {"severity": "medium",   "impact": -2.0},
    "role_mismatch":                   {"severity": "low",      "impact": -0.8},
    "role_mismatch_strong":            {"severity": "medium",   "impact": -2.0},
    "credential_dumping":              {"severity": "critical", "impact": -12.0},
    "mass_deletion":                   {"severity": "high",     "impact": -7.0},
}


# Semantic action types that classify as safe dev workflow (mirrors classifier).
SAFE_DEV_ACTIONS = {
    "system_noise",
    "ide_activity",
    "source_control",
    "build_process",
    "package_management",
    "developer_tool",
    "backend_server",
}

# Generic process volume actions that MUST NOT alone trigger suspicious rules.
# Volume of these is normal Windows / dev runtime noise. They only matter when
# combined with a dangerous signal (cmdline pattern, ancestry, etc.).
VOLUME_ONLY_ACTIONS = {
    "system_noise",
    "process_spawn",
    "ide_activity",
    "source_control",
    "build_process",
    "package_management",
    "developer_tool",
    "backend_server",
    # Analyst-initiated containment actions (disable/enable/account ops the
    # local SOC operator runs) — volume of these must never fire suspicious-
    # behaviour rules. The detector marks them with action_type=soc_admin_action.
    "soc_admin_action",
}

# Actions that count as dangerous-evidence when looking back over recent events.
DANGEROUS_RECENT_ACTIONS = {
    "command_exec",
    "encoded_command",
    "credential_dumping",
    "mass_deletion",
    "privilege_escalation",
    "firewall_disable",
    "firewall_rule_change",
    "antivirus_disable",
    "service_creation",
    "scheduled_task",
    "persistence_attempt",
    "remote_shell",
    "port_open",
}


def _is_local_ip(ip: str | None) -> bool:
    if not ip:
        return False
    s = str(ip).strip()
    return (
        s.startswith("127.")
        or s.startswith("10.")
        or s.startswith("192.168.")
        or s.startswith("169.254.")
        or s == "::1"
        or s == "0.0.0.0"
    )


def _is_off_hours(hour: int) -> tuple[bool, bool]:
    """Returns (is_strict_off_hours, is_dev_off_hours)."""
    strict_off = hour < WORK_HOUR_START or hour > WORK_HOUR_END
    if not DEV_PROFILE_ENABLED:
        return strict_off, False
    dev_off = hour < DEV_PROFILE_HOUR_START or hour > DEV_PROFILE_HOUR_END
    # If under dev profile we never call it "strict off" — only dev-window-off.
    return False, dev_off


class RuleEngine:
    @staticmethod
    def evaluate(
        event: dict[str, Any],
        model_trust: float,
        recent_for_user: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        recent_for_user = recent_for_user or []
        vector = event["feature_vector"]
        meta = event.get("metadata", {}) or {}
        action = vector.get("action_type", "")
        hour = int(vector.get("hour_of_day", 12))
        importance = int(vector.get("resource_importance", 1))
        duration = int(vector.get("session_duration_sec", 0))
        ip = vector.get("location_ip")
        directory = str(meta.get("directory", ""))
        command = str(meta.get("command", "")).lower()
        is_safe_dev = bool(meta.get("is_safe_dev")) or action in SAFE_DEV_ACTIONS
        is_dangerous = bool(meta.get("is_dangerous"))

        findings: list[dict[str, Any]] = []

        def add(rule_key: str, why: str) -> None:
            cfg = RULE_IMPACTS[rule_key]
            display_rule = {
                "off_hours_activity_dev": "off_hours_activity",
                "unusual_directory_access_ip": "unusual_directory_access",
                "unusual_directory_access_imp": "unusual_directory_access",
                "model_deviation_ip": "model_deviation",
                "burst_activity_short": "burst_activity",
                "abnormal_file_change_dl": "abnormal_file_change",
                "firewall_modification_high": "firewall_modification",
                "firewall_port": "firewall_modification",
                "remote_shell_dev": "remote_shell",
                "role_mismatch_strong": "role_mismatch",
            }.get(rule_key, rule_key)
            findings.append({
                "rule": display_rule,
                "severity": cfg["severity"],
                "trust_impact": cfg["impact"],
                "why": why,
                "mitigation": MITIGATIONS.get(display_rule, "Continue monitoring."),
                "system_area": SYSTEM_AREAS.get(display_rule, "Behavior Analytics"),
            })

        persona = normalize_persona(meta.get("persona") or event.get("persona"))
        reputation = str(meta.get("reputation") or "unknown").lower()
        role_expected = action_expected(persona, action, reputation)
        # Routine knowledge-worker file/session activity. Every persona in this
        # dataset is an office_worker — so per-event file-importance rules fired
        # uniformly on ALL users and bled everyone to zero, hiding the real
        # signal. These ops are baseline; the genuinely dangerous actions
        # (privesc / firewall / dangerous command / encoded) are NOT in this
        # set, still fire for everyone, and the trust engine's danger-RATE band
        # is what separates a compromised account from a normal employee.
        ROUTINE_BENIGN_ACTIONS = {
            "file_access", "file_create", "file_modify", "file_delete",
            "file_download", "file_copy", "file_read", "system_query",
            "login", "logout",
        }
        routine_benign = (
            role_expected and not is_dangerous and action in ROUTINE_BENIGN_ACTIONS
        )
        if not role_expected and not is_dangerous and action not in {"system_noise", "process_spawn"}:
            key = (
                "role_mismatch_strong"
                if persona in {"office_worker", "guest"} and action in {"network_enum", "connection_enum", "remote_shell"}
                else "role_mismatch"
            )
            add(key, f"`{action}` is unusual for persona `{persona}`.")

        # Off-hours — adaptive window, gentle wording, low impact.
        # Volume-only actions (process_spawn / system_noise / ide / git / npm)
        # MUST NOT spawn off-hours findings — a developer working at 1AM
        # using git should not see "CRITICAL THREAT" walls of process_spawn.
        strict_off, dev_off = _is_off_hours(hour)
        if action not in VOLUME_ONLY_ACTIONS:
            if strict_off and not is_safe_dev:
                add("off_hours_activity", f"Activity at {hour:02d}:00 is outside typical activity window.")
            elif dev_off and not is_safe_dev and (is_dangerous or action in DANGEROUS_RECENT_ACTIONS):
                # Only emit dev-off-hours when paired with a real signal.
                add("off_hours_activity_dev", f"Activity at {hour:02d}:00 is past the developer-profile window — minor signal.")

        if ip in ANOMALY_IPS:
            add("unusual_directory_access_ip", f"Event came from unrecognized IP {ip}.")
        elif ip and ip != NORMAL_IP and not _is_local_ip(ip):
            add("model_deviation_ip", f"IP {ip} differs from learned corporate baseline.")

        if importance >= 8 and not is_safe_dev and not routine_benign:
            add("unusual_directory_access_imp", "High-sensitivity resource was accessed.")

        # Burst-on-short-session: only fire for command_exec or other action types
        # that carry semantic weight. Pure volume actions (process_spawn /
        # system_noise / dev tooling) must never trigger this on duration alone.
        if (duration < 60
                and action not in {"login", "logout"}
                and not is_safe_dev
                and action not in VOLUME_ONLY_ACTIONS
                and (is_dangerous or action in DANGEROUS_RECENT_ACTIONS)):
            add("burst_activity_short", f"Session lasted only {duration}s — consistent with scripted activity.")

        if action == "file_download" and importance >= 7 and not routine_benign:
            add("abnormal_file_change_dl", "Sensitive file download creates exfiltration risk.")

        if action == "privilege_escalation":
            add("privilege_escalation", "Account attempted privilege escalation.")

        if action in {"firewall_disable", "firewall_rule_change", "port_open"}:
            port = meta.get("port")
            is_critical = action == "firewall_disable" or port in SUSPICIOUS_PORTS
            key = "firewall_modification" if is_critical else "firewall_modification_high"
            add(key, f"Firewall event `{action}` changed network exposure.")
            if port in SUSPICIOUS_PORTS and not is_critical:
                add("firewall_port", f"Suspicious port {port} was opened.")

        if action in {"file_create", "file_modify", "file_delete"} and (
            directory.startswith(("/etc", "/srv"))
            or (importance >= 8 and not routine_benign)
        ):
            add("abnormal_file_change", f"Critical file operation `{action}` under {directory or 'sensitive path'}.")

        # Rapid deletion burst (file_delete x N inside recent window).
        if action == "file_delete":
            recent_deletes = sum(1 for e in recent_for_user if e.get("feature_vector", {}).get("action_type") == "file_delete")
            if recent_deletes >= 3:
                add("rapid_deletion", f"Rapid deletion burst — {recent_deletes + 1} deletes in recent window.")

        if action == "remote_shell":
            key = "remote_shell_dev" if persona == "developer" and ("127.0.0.1" in command or "localhost" in command) else "remote_shell"
            add(key, "SSH/remote shell activity observed; validate target and intent.")

        if action == "credential_dumping":
            add("credential_dumping", "Credential dumping behavior or tooling detected.")

        if action == "mass_deletion":
            add("mass_deletion", "Mass deletion or destructive command pattern observed.")

        if action == "encoded_command":
            add("suspicious_command", "Encoded PowerShell or base64 shell execution detected.")

        # Truly suspicious command — classifier-flagged or matches legacy list.
        if (action == "command_exec" and (is_dangerous or any(sig in command for sig in SUSPICIOUS_COMMANDS))):
            target_user = meta.get("target_user")
            target_op = meta.get("target_user_op")
            if target_user:
                verb = "removed" if target_op == "delete" else "created"
                add("suspicious_command", f"Account `{target_user}` was {verb} via `{command[:80]}`.")
            else:
                add("suspicious_command", f"Command `{command[:80]}` matches known suspicious behavior.")

        if action == "antivirus_disable":
            add("antivirus_disable", "Endpoint antivirus or real-time protection was disabled.")

        if action == "service_creation":
            add("service_creation", "Command attempted suspicious service creation or reconfiguration.")

        if action == "scheduled_task":
            add("scheduled_task", "Command attempted scheduled-task creation for persistence.")

        if action == "persistence_attempt":
            add("persistence_attempt", "Command attempted startup persistence through registry or run keys.")

        if action == "connection_enum":
            add("network_recon", "Connection enumeration command observed; possible recon if not expected.")

        if len(recent_for_user) >= 8 and not is_safe_dev and action not in VOLUME_ONLY_ACTIONS:
            # Burst frequency only matters when paired with at least one
            # genuinely dangerous signal in the recent window. Volume of dev /
            # system-noise activity must NOT degrade trust by itself.
            # Analyst-initiated containment events are also excluded from the
            # "dangerous" tally — they shouldn't tar the operator with their
            # own routine response actions.
            recent_actions = [
                (e.get("feature_vector") or {}).get("action_type") for e in recent_for_user
            ]
            recent_dangerous = sum(
                1 for a in recent_actions
                if a in DANGEROUS_RECENT_ACTIONS and a != "soc_admin_action"
            )
            recent_dangerous += sum(
                1 for e in recent_for_user
                if bool((e.get("metadata") or {}).get("is_dangerous"))
                and not bool((e.get("metadata") or {}).get("analyst_initiated"))
            )
            if recent_dangerous >= 1:
                add("access_frequency", "Burst of events combined with a dangerous signal in the recent window.")

        if model_trust < 30 and not is_safe_dev:
            add("model_deviation", "Isolation Forest scored this event far from learned baseline.")

        return findings
