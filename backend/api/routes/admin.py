"""Admin SOC actions — analyst-triggered containment.

Endpoints:
- POST /api/admin/users/{username}/disable    -> `net user X /active:no`
- POST /api/admin/users/{username}/enable     -> `net user X /active:yes`
- POST /api/admin/process/{pid}/kill          -> psutil terminate, then kill
- GET  /api/admin/audit                       -> recent admin-action log

Every action emits a synthetic SOC event via the broker so the live activity
stream + the audit endpoint both see the action with attribution = analyst.
"""
from __future__ import annotations

import os
import platform
import subprocess
import time
import uuid
from collections import deque
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import require_admin_token
from backend.app_context import broker, telemetry
from backend.core.admin_pending import registry as admin_pending
from backend.core.telemetry.endpoints import registry as endpoint_registry


def _is_access_denied(stderr: str) -> bool:
    """Windows `net user ...` rejects unelevated callers with 'System error 5'."""
    if not stderr:
        return False
    needle = stderr.lower()
    return "system error 5" in needle or "access is denied" in needle

try:
    import psutil  # type: ignore
    _PSUTIL = True
except Exception:
    _PSUTIL = False


# Every endpoint in this router is privileged — apply the bearer-token
# guard once at the router level instead of decorating each route.
router = APIRouter(dependencies=[Depends(require_admin_token)])

# Bounded audit log so the SOC view can show the last N admin actions.
_AUDIT: deque[dict[str, Any]] = deque(maxlen=200)

# Hard safety net — accounts that can NEVER be disabled or deleted by SOC
# actions, no matter what the UI sends. Case-insensitive. Populated from
# the GHOSTRANGER_PROTECTED_ACCOUNTS env var (comma-separated). Falls back
# to a minimal default that always includes `administrator`.
def _load_protected_accounts() -> set[str]:
    raw = os.getenv("GHOSTRANGER_PROTECTED_ACCOUNTS", "")
    names = {n.strip().lower() for n in raw.split(",") if n.strip()}
    names.add("administrator")
    return names


PROTECTED_ACCOUNTS = _load_protected_accounts()


def _guard_protected(username: str, action: str) -> None:
    if (username or "").strip().lower() in PROTECTED_ACCOUNTS:
        raise HTTPException(
            status_code=403,
            detail=f"'{username}' is a protected account and cannot be {action}.",
        )


def _record(action: str, target: str, ok: bool, detail: str = "") -> dict[str, Any]:
    entry = {
        "timestamp": datetime.now().isoformat(),
        "action": action,
        "target": target,
        "ok": ok,
        "detail": detail,
        "analyst": telemetry.status().get("username") or "analyst",
    }
    _AUDIT.appendleft(entry)
    return entry


def _emit_admin_event(action: str, target: str, ok: bool, detail: str) -> None:
    """Push the action into the live event stream so the SOC timeline shows
    it next to the attacker behavior that motivated it."""
    actor = telemetry.status().get("username") or "analyst"
    event = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "user_id": actor,
        "device_id": telemetry.status().get("device_id"),
        "hostname": telemetry.status().get("hostname"),
        "username": actor,
        "event_type": f"admin_{action}",
        "source": "soc_admin",
        "severity": "info" if ok else "medium",
        "status": "Normal" if ok else "Suspicious",
        "feature_vector": {
            "action_type": f"admin_{action}",
            "location_ip": "127.0.0.1",
            "hour_of_day": datetime.now().hour,
            "day_of_week": datetime.now().weekday(),
            "resource_importance": 5,
            "session_duration_sec": 1,
        },
        "metadata": {
            "telemetry_source": "soc_admin",
            "admin_action": action,
            "admin_target": target,
            "admin_ok": ok,
            "admin_detail": detail,
            "analyst": actor,
            "classifier_tag": "admin_action",
        },
        "reasons": [f"Analyst {action} -> {target}"],
    }
    try:
        broker.broadcast_threadsafe({"type": "event", "event": event})
    except Exception:
        pass


def _is_windows() -> bool:
    return platform.system().lower() == "windows"


@router.get("/api/admin/audit")
def get_audit() -> dict[str, Any]:
    return {"audit": list(_AUDIT)}


def _run_net_user(username: str, flag: str) -> subprocess.CompletedProcess[str]:
    """Mark the upcoming spawn as analyst-initiated, then run `net user`.

    Telemetry + EventLog readers consult the admin-pending registry before
    classifying child processes; any match is downgraded to `soc_admin_action`
    so the analyst's own trust score isn't punished for the containment.
    """
    admin_pending.mark(f"net user {username.lower()} {flag.lower()}", label="soc_admin_action")
    admin_pending.mark(f"net.exe user {username.lower()} {flag.lower()}", label="soc_admin_action")
    return subprocess.run(
        ["net", "user", username, flag],
        capture_output=True, text=True, timeout=8,
    )


@router.post("/api/admin/users/{username}/disable")
def disable_user(username: str) -> dict[str, Any]:
    if not _is_windows():
        raise HTTPException(status_code=400, detail="net user is Windows-only.")
    if not username or any(c in username for c in (" ", "&", "|", ";", "`", "\n", "\r")):
        raise HTTPException(status_code=400, detail="Invalid username.")
    _guard_protected(username, "disabled")
    try:
        # /active:no — a freshly provisioned account keeps its sign-in tile,
        # and selecting it shows the exact administrator message
        # "Your account has been disabled. Please see your system
        # administrator." Reversed by enable via /active:yes.
        out = _run_net_user(username, "/active:no")
    except Exception as exc:
        entry = _record("disable_user", username, False, str(exc))
        _emit_admin_event("disable_user", username, False, str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ok = out.returncode == 0
    detail = (out.stdout or out.stderr or "").strip()
    if _is_access_denied(out.stderr):
        entry = _record("disable_user", username, False, "access_denied")
        _emit_admin_event("disable_user", username, False, "Access denied — relaunch backend as Administrator.")
        raise HTTPException(
            status_code=403,
            detail="Access denied (System error 5). Relaunch the backend as Administrator to issue net user commands.",
        )
    if ok:
        # Durable, reset-proof — survives re-evaluation, telemetry
        # re-registration, and screen-lock / user-switch.
        try:
            endpoint_registry.set_account_disabled(username, True)
            for ep in endpoint_registry.all():
                if ep.username.lower() == username.lower() and "active" in ep.tags:
                    ep.tags.remove("active")
        except Exception:
            pass
    entry = _record("disable_user", username, ok, detail)
    _emit_admin_event("disable_user", username, ok, detail)
    if not ok:
        raise HTTPException(status_code=500, detail=detail or "net user failed")
    return {"ok": True, "audit": entry}


@router.post("/api/admin/users/{username}/enable")
def enable_user(username: str) -> dict[str, Any]:
    if not _is_windows():
        raise HTTPException(status_code=400, detail="net user is Windows-only.")
    if not username or any(c in username for c in (" ", "&", "|", ";", "`", "\n", "\r")):
        raise HTTPException(status_code=400, detail="Invalid username.")
    try:
        # Re-activate, and clear any expiry a previous build may have set.
        out = _run_net_user(username, "/active:yes")
        if out.returncode == 0:
            _run_net_user(username, "/expires:never")
    except Exception as exc:
        _record("enable_user", username, False, str(exc))
        _emit_admin_event("enable_user", username, False, str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ok = out.returncode == 0
    detail = (out.stdout or out.stderr or "").strip()
    if _is_access_denied(out.stderr):
        _record("enable_user", username, False, "access_denied")
        _emit_admin_event("enable_user", username, False, "Access denied — relaunch backend as Administrator.")
        raise HTTPException(
            status_code=403,
            detail="Access denied (System error 5). Relaunch the backend as Administrator to issue net user commands.",
        )
    if ok:
        try:
            endpoint_registry.set_account_disabled(username, False)
        except Exception:
            pass
    entry = _record("enable_user", username, ok, detail)
    _emit_admin_event("enable_user", username, ok, detail)
    if not ok:
        raise HTTPException(status_code=500, detail=detail or "net user failed")
    return {"ok": True, "audit": entry}


@router.post("/api/admin/users/{username}/delete")
def delete_user(username: str) -> dict[str, Any]:
    """Permanently remove a local account (`net user X /delete`).

    DESTRUCTIVE and irreversible. Protected accounts are hard-blocked before
    any OS call so a demo mishap can never remove the operator's own login.
    """
    if not _is_windows():
        raise HTTPException(status_code=400, detail="net user is Windows-only.")
    if not username or any(c in username for c in (" ", "&", "|", ";", "`", "\n", "\r")):
        raise HTTPException(status_code=400, detail="Invalid username.")
    _guard_protected(username, "deleted")
    try:
        out = _run_net_user(username, "/delete")
    except Exception as exc:
        _record("delete_user", username, False, str(exc))
        _emit_admin_event("delete_user", username, False, str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ok = out.returncode == 0
    detail = (out.stdout or out.stderr or "").strip()
    if _is_access_denied(out.stderr):
        _record("delete_user", username, False, "access_denied")
        _emit_admin_event("delete_user", username, False, "Access denied — relaunch backend as Administrator.")
        raise HTTPException(
            status_code=403,
            detail="Access denied (System error 5). Relaunch the backend as Administrator to issue net user commands.",
        )
    if ok:
        try:
            # Account no longer exists — mark every matching endpoint row as
            # `deleted` and strip the transient `disabled` / `active` tags so
            # the SOC grid stops claiming the account is "enabled".
            for ep in endpoint_registry.all():
                if ep.username.lower() == username.lower():
                    ep.tags = [t for t in ep.tags if t not in {"active", "disabled"}]
                    if "deleted" not in ep.tags:
                        ep.tags.append("deleted")
        except Exception:
            pass
    entry = _record("delete_user", username, ok, detail)
    _emit_admin_event("delete_user", username, ok, detail)
    if not ok:
        raise HTTPException(status_code=500, detail=detail or "net user /delete failed")
    return {"ok": True, "audit": entry}


@router.post("/api/admin/process/{pid}/kill")
def kill_process(pid: int) -> dict[str, Any]:
    if not _PSUTIL:
        raise HTTPException(status_code=503, detail="psutil unavailable.")
    if pid <= 0:
        raise HTTPException(status_code=400, detail="Invalid PID.")
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
            outcome = "terminated"
        except psutil.TimeoutExpired:
            proc.kill()
            outcome = "killed"
    except psutil.NoSuchProcess:
        _record("kill_process", str(pid), False, "no such process")
        _emit_admin_event("kill_process", str(pid), False, "no such process")
        raise HTTPException(status_code=404, detail="Process already exited.")
    except psutil.AccessDenied:
        _record("kill_process", str(pid), False, "access denied")
        _emit_admin_event("kill_process", str(pid), False, "access denied")
        raise HTTPException(status_code=403, detail="Access denied. Run the backend as admin.")
    except Exception as exc:
        _record("kill_process", str(pid), False, str(exc))
        _emit_admin_event("kill_process", str(pid), False, str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    detail = f"pid={pid} name={name} outcome={outcome}"
    entry = _record("kill_process", str(pid), True, detail)
    _emit_admin_event("kill_process", str(pid), True, detail)
    return {"ok": True, "audit": entry}
