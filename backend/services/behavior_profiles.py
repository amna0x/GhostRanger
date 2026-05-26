"""Role-aware behavior profiles and Windows identity/noise helpers."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Any


PERSONAS = {"developer", "office_worker", "administrator", "analyst", "guest"}

DEVELOPER_ACTIONS = {
    "ide_activity",
    "source_control",
    "build_process",
    "package_management",
    "developer_tool",
    "backend_server",
    "process_spawn",
    "system_noise",
}

ADMIN_ACTIONS = {
    "service_creation",
    "firewall_rule_change",
    "process_enum",
    "network_enum",
    "connection_enum",
    "file_copy",
}

SHELL_ACTIONS = {
    "command_exec",
    "encoded_command",
    "remote_shell",
    "network_enum",
    "connection_enum",
    "process_enum",
}

SYSTEM_ACCOUNTS = {
    "system",
    "local service",
    "network service",
    "nt authority\\system",
    "nt authority\\local service",
    "nt authority\\network service",
}

SYSTEM_USER_PREFIXES = ("dwm-", "umfd-")

SYSTEM_PROCESS_NAMES = {
    "svchost.exe",
    "runtimebroker.exe",
    "searchindexer.exe",
    "backgroundtaskhost.exe",
}

SID_RE = re.compile(r"^S-\d-\d+(?:-\d+)+$", re.IGNORECASE)


def normalize_persona(value: str | None) -> str:
    if not value:
        return "office_worker"
    raw = value.strip().lower()
    aliases = {
        "normal_employee": "office_worker",
        "employee": "office_worker",
        "compromised_account": "office_worker",
        "suspicious_insider": "office_worker",
        "admin": "administrator",
        "soc": "analyst",
    }
    persona = aliases.get(raw, raw)
    return persona if persona in PERSONAS else "office_worker"


def infer_live_persona(username: str | None = None) -> str:
    env = os.getenv("GHOST_PERSONA") or os.getenv("GHOSTRANGER_PERSONA")
    if env:
        return normalize_persona(env)
    user = (username or "").lower()
    if "admin" in user:
        return "administrator"
    if any(token in user for token in ("analyst", "soc", "sec")):
        return "analyst"
    # Local live mode is commonly run on a developer workstation; keep default calm.
    return "developer"


def persona_for_event(event: dict[str, Any]) -> str:
    meta = event.get("metadata") or {}
    return normalize_persona(meta.get("persona") or event.get("persona"))


# Routine knowledge-worker actions. An office_worker doing these is baseline
# behavior, NOT a role mismatch — flagging every file_download / system_query
# as anomalous drowned benign users in per-event trust bleed so they could
# never reach the recovery path. Genuinely dangerous actions are deliberately
# excluded here (privilege_escalation, command_exec, firewall_*, encoded_*,
# remote_shell, credential_dumping) so they still surface for every persona;
# their *frequency* is what the trust engine's danger-rate band judges.
OFFICE_WORKER_ACTIONS = {
    "login", "logout", "file_access", "file_create", "file_modify",
    "file_copy", "file_download", "file_delete", "system_query",
    "file_read", "print", "email", "browse",
}


def action_expected(persona: str, action: str, reputation: str | None = None) -> bool:
    persona = normalize_persona(persona)
    rep = (reputation or "").lower()
    if action in {"login", "logout", "file_access", "file_create", "file_modify", "file_copy"}:
        return True
    if action in OFFICE_WORKER_ACTIONS and persona in {"office_worker", "guest", "developer", "administrator", "analyst"}:
        return True
    if persona == "developer":
        return action in DEVELOPER_ACTIONS or rep in {"trusted", "common"}
    if persona == "administrator":
        return action in ADMIN_ACTIONS or action in {"command_exec", "process_spawn"} or rep in {"trusted", "common"}
    if persona == "analyst":
        return action in {"network_enum", "connection_enum", "process_enum", "process_spawn"} or rep in {"trusted", "common"}
    if persona == "guest":
        return action in {"login", "logout", "file_access"}
    if action in DEVELOPER_ACTIONS - {"system_noise"}:
        return False
    return action not in SHELL_ACTIONS and rep == "trusted"


def is_sid(value: str | None) -> bool:
    return bool(value and SID_RE.match(value.strip()))


_WELL_KNOWN_SIDS: dict[str, str] = {
    "S-1-5-18": "SYSTEM",
    "S-1-5-19": "LOCAL SERVICE",
    "S-1-5-20": "NETWORK SERVICE",
    "S-1-1-0": "Everyone",
    "S-1-5-32-544": "Administrators",
    "S-1-5-32-545": "Users",
    "S-1-5-32-546": "Guests",
}


@lru_cache(maxsize=512)
def resolve_sid(value: str) -> tuple[str, bool]:
    """Resolve Windows SID to username.

    Resolution order: well-known SID table, pywin32 LookupAccountSid, then
    PowerShell SecurityIdentifier.Translate as a no-dependency fallback so a
    plain Python install on Windows still produces a readable username.
    """
    sid = (value or "").strip()
    if not is_sid(sid):
        return sid, False
    if sid in _WELL_KNOWN_SIDS:
        return _WELL_KNOWN_SIDS[sid], True
    try:
        import win32security  # type: ignore

        sid_obj = win32security.ConvertStringSidToSid(sid)
        name, domain, _ = win32security.LookupAccountSid(None, sid_obj)
        if name:
            return name, True
    except Exception:
        pass
    try:
        import subprocess
        out = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                f'(New-Object System.Security.Principal.SecurityIdentifier("{sid}")).Translate([System.Security.Principal.NTAccount]).Value',
            ],
            capture_output=True, text=True, timeout=3,
        )
        if out.returncode == 0:
            name = (out.stdout or "").strip().splitlines()[-1] if out.stdout else ""
            if name:
                # PowerShell returns DOMAIN\name; strip domain for display.
                return name.split("\\")[-1], True
    except Exception:
        pass
    return "unknown_sid", False


def display_username(value: str | None) -> str:
    if not value:
        return "unknown"
    text = str(value).strip()
    if is_sid(text):
        return resolve_sid(text)[0]
    return text.split("\\")[-1] if "\\" in text else text


def is_system_account(value: str | None) -> bool:
    if not value:
        return False
    text = str(value).strip().lower()
    short = text.split("\\")[-1]
    return text in SYSTEM_ACCOUNTS or short in SYSTEM_ACCOUNTS or short.startswith(SYSTEM_USER_PREFIXES)


def is_system_process(name: str | None) -> bool:
    if not name:
        return False
    base = str(name).replace("/", "\\").rsplit("\\", 1)[-1].lower()
    return base in SYSTEM_PROCESS_NAMES


def should_suppress_system_noise(
    username: str | None,
    process_name: str | None,
    action: str,
    is_dangerous: bool = False,
) -> bool:
    if is_dangerous:
        return False
    if action in {"encoded_command", "firewall_disable", "privilege_escalation", "credential_dumping", "persistence_attempt"}:
        return False
    return is_system_account(username) or is_system_process(process_name)
