"""TelemetryEngine — real local monitoring (filesystem + process + network).

No synthetic fallback. If telemetry is empty, we return None and surface a
'telemetry_idle' broadcast so the UI shows a graceful warning. Process events
are routed through `command_classifier` so dev/admin/safe activity does not
flatten into a `command_exec` spam stream.
"""
from __future__ import annotations

import getpass
import hashlib
import os
import platform
import re
import socket
import time
import uuid
from datetime import datetime
from pathlib import Path
from random import Random
from typing import Any

from backend.config import MONITOR_ROOT, NORMAL_IP
from backend.core.admin_pending import registry as admin_pending
from backend.core.telemetry.endpoints import registry as endpoint_registry
from backend.services.behavior_profiles import (
    display_username,
    infer_live_persona,
    is_system_account,
    should_suppress_system_noise,
)
from backend.services.command_classifier import classify
from backend.services.eventlog_reader import EventLogReader
from backend.services.firewall_monitor import FirewallMonitor

try:
    import psutil  # type: ignore
    _PSUTIL = True
except Exception:
    _PSUTIL = False


class TelemetryEngine:
    def __init__(self, root: Path = MONITOR_ROOT) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.hostname = socket.gethostname() or "local-endpoint"
        self.username = os.getenv("USERNAME") or getpass.getuser() or "local_system"
        self.persona = infer_live_persona(self.username)
        digest = hashlib.sha1(f"{self.hostname}:{self.username}".encode("utf-8")).hexdigest()[:10]
        self.device_id = f"endpoint-{digest}"
        self.snapshot: dict[str, tuple[float, int, str]] = self._take_snapshot()
        self.known_pids: set[int] = self._current_pids()
        self.known_ports: set[int] = self._listening_ports()
        self.started_at = time.time()
        self.events_observed = 0
        self.last_event_at: float | None = None
        self.warnings: list[str] = []
        if not _PSUTIL:
            self.warnings.append("psutil unavailable — process + network telemetry disabled.")
        self.firewall = FirewallMonitor()
        self._firewall_queue: list[dict[str, Any]] = []
        self.eventlog = EventLogReader(self.hostname, self.username, self.device_id)
        self._eventlog_queue: list[dict[str, Any]] = []
        self._eventlog_tick = 0
        if not self.eventlog.enabled:
            self.warnings.append("Windows EventLog reader inactive (non-Windows host).")
        # Self-register as an endpoint so the SOC fleet view sees this host.
        try:
            local_ip = socket.gethostbyname(self.hostname)
        except Exception:
            local_ip = "127.0.0.1"
        endpoint_registry.register(
            device_id=self.device_id,
            hostname=self.hostname,
            username=self.username,
            ip_address=local_ip,
            os=platform.system() or os.getenv("OS") or "unknown",
            persona=self.persona,
            tags=["local"],
        )

    # --- Snapshots ---
    def _take_snapshot(self) -> dict[str, tuple[float, int, str]]:
        snap: dict[str, tuple[float, int, str]] = {}
        try:
            for path in self.root.rglob("*"):
                if not (path.is_file() or path.is_dir()):
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                rel = str(path.relative_to(self.root))
                snap[rel] = (stat.st_mtime, stat.st_size if path.is_file() else 0, "directory" if path.is_dir() else "file")
        except Exception:
            pass
        return snap

    # --- Local user enumeration ---
    # Filter pattern: net-user account ops are owned by `_poll_new_users`. The
    # psutil poll can race with short-lived `net.exe`, mis-attribute the actor,
    # or duplicate the local-user-scan row — so we skip these spawns at source.
    _NET_USER_PSUTIL_RE = re.compile(
        r"net1?(?:\.exe)?\s+user\s+[A-Za-z0-9._\-$]{1,32}\b[^\r\n]*?/(add|delete|active:)",
        re.IGNORECASE,
    )

    # Cmdline regex hooks miss `net user X /add` when the process exits faster
    # than the psutil poll tick (very common on Windows). To guarantee that a
    # new account always surfaces on the SOC fleet view, the telemetry engine
    # periodically snapshots the local-user list and emits a synthetic event
    # for every newly observed name. The detector hook then registers an
    # endpoint and ensures the user in trust state.
    _USER_POLL_INTERVAL_SEC = 2.0

    def _enumerate_local_users(self) -> set[str]:
        """Return the set of local usernames currently present on the box.

        Also refreshes the `disabled` tag on each endpoint by querying
        `Get-LocalUser`'s `Enabled` property — so the SOC drawer's
        Quarantined / Re-enable button reflects the true OS state even after
        a session switch or backend restart.
        """
        names: set[str] = set()
        if platform.system() != "Windows":
            return names
        import subprocess
        try:
            out = subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    "Get-LocalUser | Select-Object Name, Enabled | ConvertTo-Json -Compress",
                ],
                capture_output=True, text=True, timeout=5,
            )
            if out.returncode == 0 and out.stdout.strip():
                try:
                    import json as _json
                    payload = _json.loads(out.stdout)
                    if isinstance(payload, dict):
                        payload = [payload]
                    for entry in payload:
                        name = (entry.get("Name") or "").strip()
                        if not name:
                            continue
                        names.add(name)
                        enabled = bool(entry.get("Enabled"))
                        self._sync_endpoint_disabled_tag(name, enabled)
                    return names
                except Exception:
                    # Fall through to legacy line parse on JSON shape change.
                    for line in out.stdout.splitlines():
                        name = line.strip()
                        if name:
                            names.add(name)
                    return names
        except Exception:
            pass
        # Fallback: `net user` parses the column block on older boxes.
        try:
            out = subprocess.run(["net", "user"], capture_output=True, text=True, timeout=4)
            if out.returncode == 0:
                started = False
                for line in out.stdout.splitlines():
                    if line.startswith("----"):
                        started = True
                        continue
                    if started:
                        if line.lower().startswith("the command completed"):
                            break
                        for token in line.split():
                            names.add(token.strip())
        except Exception:
            pass
        return names

    # Windows builtin / service accounts that should never surface as
    # SOC principals even though they show up in `Get-LocalUser`.
    _BUILTIN_LOCAL_USERS = {
        "administrator", "guest", "defaultaccount", "wdagutilityaccount",
        "krbtgt", "homegroupuser$",
    }
    # Prefixes that mark sandboxed / installer-owned accounts (Codex CLI,
    # WSL, container runtimes) — never surface them in the SOC fleet view.
    _LOCAL_USER_BLOCK_PREFIXES = (
        "codexsandbox", "codex-sandbox", "wslsandbox", "containeradmin",
        # Windows OOBE / provisioning default profile (defaultuser0,
        # defaultuser100001, ...). Not a real operator account — never
        # surface it in the SOC fleet view.
        "defaultuser",
    )

    def _is_blocked_local_user(self, name: str) -> bool:
        low = name.lower()
        if low in self._BUILTIN_LOCAL_USERS:
            return True
        return any(low.startswith(pfx) for pfx in self._LOCAL_USER_BLOCK_PREFIXES)

    def _sync_endpoint_disabled_tag(self, name: str, enabled: bool) -> None:
        """Mirror the OS-level `Enabled` flag onto the endpoint registry so
        the SOC drawer's Quarantined chip survives drawer reopens."""
        try:
            for ep in endpoint_registry.all():
                if (ep.username or "").lower() != name.lower():
                    continue
                if (ep.hostname or "") != self.hostname:
                    continue
                if enabled:
                    if "disabled" in ep.tags:
                        ep.tags.remove("disabled")
                else:
                    if "disabled" not in ep.tags:
                        ep.tags.append("disabled")
                break
        except Exception:
            pass

    def _register_local_user_endpoint(self, name: str) -> None:
        """Make sure `name` exists in the endpoint registry as a local
        principal so the SOC fleet view + dashboard dropdown can see it
        even if it was created before the engine started."""
        try:
            digest = hashlib.sha1(f"{self.hostname}:{name}".encode("utf-8")).hexdigest()[:10]
            endpoint_registry.register(
                device_id=f"endpoint-{digest}",
                hostname=self.hostname,
                username=name,
                ip_address="127.0.0.1",
                os=platform.system() or "Windows",
                persona="user",
                tags=["local-account"],
            )
        except Exception:
            pass

    def _poll_new_users(self) -> list[dict[str, Any]]:
        now = time.time()
        if now - getattr(self, "_last_user_poll", 0) < self._USER_POLL_INTERVAL_SEC:
            return []
        self._last_user_poll = now
        current = self._enumerate_local_users()
        if not current:
            return []
        # Idempotently surface every non-builtin local account on every poll.
        # This handles the "user was created BEFORE backend boot" case where
        # the diff path would otherwise swallow the account into the baseline
        # silently.
        for name in current:
            if self._is_blocked_local_user(name):
                # Scrub any pre-existing endpoint that slipped past an older
                # filter (Codex sandbox / WSL bookkeeping accounts).
                try:
                    endpoint_registry.deregister_by_user(self.hostname, name)
                except Exception:
                    pass
                continue
            if name == self.username:
                continue
            self._register_local_user_endpoint(name)
        baseline = getattr(self, "_known_local_users", None)
        if baseline is None:
            self._known_local_users = current
            return []
        new_accounts = current - baseline
        deleted_accounts = baseline - current
        self._known_local_users = current
        events: list[dict[str, Any]] = []
        # --- Deletions: deregister + emit account-removed event ---
        for name in sorted(deleted_accounts):
            if self._is_blocked_local_user(name):
                continue
            if name == self.username:
                continue
            try:
                endpoint_registry.deregister_by_user(self.hostname, name)
            except Exception:
                pass
            events.append({
                "event_id": str(uuid.uuid4()),
                "timestamp": datetime.now().isoformat(),
                "user_id": self.username,
                "device_id": self.device_id,
                "hostname": self.hostname,
                "username": self.username,
                "event_type": "user_account_deleted",
                "source": "local_user_scan",
                "feature_vector": {
                    "action_type": "privilege_escalation",
                    "location_ip": NORMAL_IP,
                    "hour_of_day": datetime.now().hour,
                    "day_of_week": datetime.now().weekday(),
                    "resource_importance": 7,
                    "session_duration_sec": 60,
                },
                "metadata": {
                    "cmdline": f"net user {name} /delete",
                    "command": f"net user {name} /delete",
                    "telemetry_source": "local_user_scan",
                    "device_id": self.device_id,
                    "hostname": self.hostname,
                    "username": self.username,
                    "actor": self.username,
                    "target_user": name,
                    "persona": "user",
                    "classifier_tag": "user_account_deleted",
                    "is_dangerous": True,
                    "is_safe_dev": False,
                    "reputation": "risky",
                },
            })
        # --- Creations ---
        for name in sorted(new_accounts):
            if self._is_blocked_local_user(name):
                continue
            if name == self.username:
                continue
            # Actor = engine owner (the operator who ran `net user ... /add`).
            # Target = the newly created account. Privilege-escalation trust
            # impact must hit the actor, not the freshly minted user, otherwise
            # the SOC gauge blames the brand-new identity for activity it never
            # performed. The new account still surfaces in the host inventory
            # via the endpoint registry side-channel.
            events.append({
                "event_id": str(uuid.uuid4()),
                "timestamp": datetime.now().isoformat(),
                "user_id": self.username,
                "device_id": self.device_id,
                "hostname": self.hostname,
                "username": self.username,
                "event_type": "user_account_created",
                "source": "local_user_scan",
                "feature_vector": {
                    "action_type": "privilege_escalation",
                    "location_ip": NORMAL_IP,
                    "hour_of_day": datetime.now().hour,
                    "day_of_week": datetime.now().weekday(),
                    "resource_importance": 7,
                    "session_duration_sec": 60,
                },
                "metadata": {
                    "cmdline": f"net user {name} /add",
                    "command": f"net user {name} /add",
                    "telemetry_source": "local_user_scan",
                    "device_id": self.device_id,
                    "hostname": self.hostname,
                    "username": self.username,
                    "actor": self.username,
                    "target_user": name,
                    "persona": "user",
                    "classifier_tag": "user_account_created",
                    "is_dangerous": True,
                    "is_safe_dev": False,
                    "reputation": "risky",
                },
            })
        return events

    def _current_pids(self) -> set[int]:
        if not _PSUTIL:
            return set()
        try:
            return {p.pid for p in psutil.process_iter(["pid"])}
        except Exception:
            return set()

    def _listening_ports(self) -> set[int]:
        if not _PSUTIL:
            return set()
        try:
            ports: set[int] = set()
            for conn in psutil.net_connections(kind="inet"):
                if conn.status == "LISTEN" and conn.laddr:
                    ports.add(int(conn.laddr.port))
            return ports
        except Exception:
            return set()

    def status(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": self.username,
            "persona": self.persona,
            "monitor_root": str(self.root),
            "uptime_sec": round(time.time() - self.started_at, 1),
            "events_observed": self.events_observed,
            "last_event_at": self.last_event_at,
            "psutil_enabled": _PSUTIL,
            "warnings": list(self.warnings),
            "tracked_files": len(self.snapshot),
            "tracked_ports": len(self.known_ports),
            "tracked_processes": len(self.known_pids),
            "firewall": self.firewall.status(),
            "eventlog": self.eventlog.status(),
        }

    def local_principals(self, refresh: bool = True) -> list[str]:
        """Return current local principals visible to the dashboard.

        Includes the runtime identity plus non-blocked local accounts. On
        Windows, `refresh=True` also syncs endpoint registry entries so new
        accounts show up even when the simulation loop is idle.
        """
        seen: dict[str, None] = {}
        if self.username:
            seen[self.username] = None

        if refresh:
            try:
                for name in sorted(self._enumerate_local_users()):
                    if not name or self._is_blocked_local_user(name):
                        continue
                    if name != self.username:
                        self._register_local_user_endpoint(name)
                    seen.setdefault(name, None)
            except Exception:
                pass

        try:
            for ep in endpoint_registry.snapshot():
                tags = set(ep.get("tags") or [])
                same_host = ep.get("hostname") == self.hostname
                if not (same_host or tags & {"local", "net-user-add", "local-account"}):
                    continue
                uname = (ep.get("username") or "").strip()
                if not uname or self._is_blocked_local_user(uname):
                    continue
                seen.setdefault(uname, None)
        except Exception:
            pass

        return list(seen.keys())

    # --- Event factories ---
    def _file_event(self, action: str, rel_path: str, importance: int, object_type: str = "file") -> dict[str, Any]:
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "user_id": self.username,
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": self.username,
            "event_type": action,
            "source": "filesystem",
            "feature_vector": {
                "action_type": action,
                "location_ip": NORMAL_IP,
                "hour_of_day": datetime.now().hour,
                "day_of_week": datetime.now().weekday(),
                "resource_importance": importance,
                "session_duration_sec": 60,
            },
            "metadata": {
                "file_name": rel_path,
                "directory": str(self.root),
                "object_type": object_type,
                "telemetry_source": "filesystem",
                "device_id": self.device_id,
                "hostname": self.hostname,
                "username": self.username,
                "persona": self.persona,
            },
        }

    def _process_event(
        self,
        signal,
        pid: int,
        parent_pid: int | None = None,
        parent_name: str | None = None,
        parent_cmdline: str | None = None,
        proc_username: str | None = None,
    ) -> dict[str, Any]:
        # SOC admin actions (disable/enable user) spawn `net.exe`. The
        # admin_pending registry lets us tag those spawns as analyst-initiated
        # so they don't get classified as privilege-escalation and bleed the
        # analyst's trust score.
        admin_label = admin_pending.consume(signal.raw or "")
        action_type = signal.action_type
        importance = signal.importance
        is_safe_dev = signal.is_safe_dev
        is_dangerous = signal.is_dangerous
        classifier_tag = signal.tag
        reputation = getattr(signal, "reputation", "unknown")
        if admin_label:
            action_type = "soc_admin_action"
            importance = 2
            is_safe_dev = True
            is_dangerous = False
            classifier_tag = "soc_admin_action"
            reputation = "trusted"
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "user_id": display_username(proc_username) if proc_username else self.username,
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": display_username(proc_username) if proc_username else self.username,
            "event_type": action_type,
            "source": "psutil_process",
            "feature_vector": {
                "action_type": action_type,
                "location_ip": NORMAL_IP,
                "hour_of_day": datetime.now().hour,
                "day_of_week": datetime.now().weekday(),
                "resource_importance": importance,
                "session_duration_sec": 60,
            },
            "metadata": {
                "command": signal.raw[:300],
                "cmdline": signal.raw[:300],
                "pid": pid,
                "parent_pid": parent_pid,
                "parent_name": parent_name,
                "parent_cmdline": (parent_cmdline or "")[:200] if parent_cmdline else None,
                "process_username": proc_username,
                "system_account": is_system_account(proc_username),
                "persona": self.persona,
                "reputation": reputation,
                "telemetry_source": "psutil_process",
                "classifier_tag": classifier_tag,
                "is_safe_dev": is_safe_dev,
                "is_dangerous": is_dangerous,
                "soc_admin_action": bool(admin_label),
                "device_id": self.device_id,
                "hostname": self.hostname,
                "username": self.username,
                "persona": self.persona,
            },
        }

    def _port_event(self, port: int) -> dict[str, Any]:
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "user_id": self.username,
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": self.username,
            "event_type": "port_open",
            "source": "psutil_network",
            "feature_vector": {
                "action_type": "port_open",
                "location_ip": NORMAL_IP,
                "hour_of_day": datetime.now().hour,
                "day_of_week": datetime.now().weekday(),
                "resource_importance": 7,
                "session_duration_sec": 60,
            },
            "metadata": {
                "port": port,
                "telemetry_source": "psutil_network",
                "device_id": self.device_id,
                "hostname": self.hostname,
                "username": self.username,
                "persona": self.persona,
            },
        }

    # --- Polling ---
    def poll(self, rng: Random | None = None) -> dict[str, Any] | None:
        # 0z) local-user account snapshot — emits a synthetic event when a new
        # account is observed via Get-LocalUser / net user. Cheap deduped.
        if not hasattr(self, "_user_event_queue"):
            self._user_event_queue: list[dict[str, Any]] = []
        if not self._user_event_queue:
            self._user_event_queue.extend(self._poll_new_users())
        if self._user_event_queue:
            evt = self._user_event_queue.pop(0)
            self.events_observed += 1
            self.last_event_at = time.time()
            return evt

        # 0a) firewall state changes — critical, must jump ahead of process
        # noise in the EventLog queue so a firewall flip surfaces in ~1s
        # instead of waiting behind a backlog of 4688 spawns.
        if not self._firewall_queue:
            self._firewall_queue.extend(self.firewall.poll())
        if self._firewall_queue:
            evt = self._firewall_queue.pop(0)
            self.events_observed += 1
            self.last_event_at = time.time()
            return evt

        # 0b) drain Windows EventLog queue — high signal but can backlog.
        if self._eventlog_queue:
            evt = self._eventlog_queue.pop(0)
            self.events_observed += 1
            self.last_event_at = time.time()
            return evt

        # 0c) Refill EventLog queue every ~3 ticks (each PS subprocess takes ~0.5-2s).
        self._eventlog_tick += 1
        if self.eventlog.enabled and self._eventlog_tick % 3 == 0 and not self._eventlog_queue:
            try:
                self._eventlog_queue.extend(self.eventlog.poll())
            except Exception:
                pass
            if self._eventlog_queue:
                evt = self._eventlog_queue.pop(0)
                self.events_observed += 1
                self.last_event_at = time.time()
                return evt

        # 1) filesystem
        before = self.snapshot
        current = self._take_snapshot()
        created = sorted(set(current) - set(before))
        deleted = sorted(set(before) - set(current))
        modified = sorted(k for k in set(current) & set(before) if current[k] != before[k])
        self.snapshot = current

        evt: dict[str, Any] | None = None
        if created:
            evt = self._file_event("file_create", created[0], importance=5, object_type=current[created[0]][2])
        elif modified:
            evt = self._file_event("file_modify", modified[0], importance=6, object_type=current[modified[0]][2])
        elif deleted:
            evt = self._file_event("file_delete", deleted[0], importance=7, object_type=before[deleted[0]][2])

        # 2) process spawns (semantic-classified, ancestry-aware, noise-filtered)
        if evt is None and _PSUTIL:
            try:
                pids_now = self._current_pids()
                new_pids = pids_now - self.known_pids
                self.known_pids = pids_now
                # Iterate up to a few new pids per tick so we don't drop a
                # dangerous spawn behind a flood of system noise.
                for pid in list(new_pids)[:8]:
                    try:
                        proc = psutil.Process(pid)
                        cmd = " ".join(proc.cmdline()) or proc.name()
                        try:
                            proc_user = proc.username()
                        except Exception:
                            proc_user = None
                        try:
                            parent = proc.parent()
                            parent_pid = parent.pid if parent else None
                            parent_name = parent.name() if parent else None
                            parent_cmd = " ".join(parent.cmdline()) if parent else None
                        except Exception:
                            parent_pid, parent_name, parent_cmd = None, None, None
                    except Exception:
                        continue
                    # local-user-scan owns net-user create/delete/disable so the
                    # SOC fleet view shows one authoritative row per action.
                    if self._NET_USER_PSUTIL_RE.search(cmd or ""):
                        continue
                    signal = classify(cmd, parent_name=parent_name)
                    proc_image = cmd.split()[0] if cmd else None
                    if should_suppress_system_noise(proc_user, proc_image or parent_name, signal.action_type, signal.is_dangerous):
                        continue
                    # Drop pure system_noise spawns at telemetry layer so the
                    # dashboard doesn't fill with chrome / svchost / RuntimeBroker
                    # spawns that carry no security signal.
                    if signal.action_type == "system_noise" and not signal.is_dangerous:
                        continue
                    evt = self._process_event(
                        signal, pid,
                        parent_pid=parent_pid,
                        parent_name=parent_name,
                        parent_cmdline=parent_cmd,
                        proc_username=proc_user,
                    )
                    break
            except Exception:
                pass

        # 3) port listening changes
        if evt is None and _PSUTIL:
            try:
                ports_now = self._listening_ports()
                new_ports = ports_now - self.known_ports
                self.known_ports = ports_now
                for port in list(new_ports)[:1]:
                    evt = self._port_event(port)
                    break
            except Exception:
                pass

        if evt is not None:
            self.events_observed += 1
            self.last_event_at = time.time()
        return evt
