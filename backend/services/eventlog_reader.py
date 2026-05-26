"""EventLogReader — pulls Windows EventLog (4688 / 4104 / Sysmon) into GhostRanger.

Why: psutil polling alone misses encoded PowerShell, transient shell commands,
ssh, and most security-relevant signals. This reader queries Windows EventLog
channels via PowerShell + Get-WinEvent (no pywin32 dependency required) and
returns enriched events ready to feed ThreatDetector.

Channels covered:
- Security log Event 4688         (process create with cmdline, parent PID, user)
- Microsoft-Windows-PowerShell/Operational Event 4104 (script block content)
- Microsoft-Windows-Sysmon/Operational Event 1 (Sysmon process create, optional)

Each poll returns events newer than the last RecordId we saw on that channel,
so successive calls do not duplicate.

Graceful degradation: returns [] on non-Windows or when a channel is not
configured. The user is expected to follow WINDOWS_TELEMETRY_SETUP.md to
enable 4688 + 4104 + Sysmon. If those steps are not done, this reader still
runs but yields no events; psutil-based path remains.
"""
from __future__ import annotations

import json
import logging
import platform
import re
import subprocess
import uuid
from datetime import datetime
from typing import Any

from backend.config import NORMAL_IP
from backend.core.admin_pending import registry as admin_pending
from backend.services.behavior_profiles import (
    display_username,
    is_sid,
    is_system_account,
    resolve_sid,
    should_suppress_system_noise,
)
from backend.services.command_classifier import classify

WIN = platform.system() == "Windows"
PS_TIMEOUT_SEC = 1.5
logger = logging.getLogger("ghostranger.eventlog")


def _run_powershell(script: str) -> list[dict[str, Any]]:
    if not WIN:
        return []
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=PS_TIMEOUT_SEC,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return []
    text = (proc.stdout or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except Exception:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return data
    return []


def _basename(image_path: str | None) -> str:
    if not image_path:
        return ""
    s = image_path.replace("/", "\\")
    return s.rsplit("\\", 1)[-1].lower()


# ---------------------------------------------------------------------
# Sysmon helpers — synthetic signal + classifiers used by 3/11/13 polls.
# ---------------------------------------------------------------------
class _SyntheticSignal:
    """Lightweight stand-in for command_classifier.Signal so the existing
    `_to_ghost_event` factory works for non-process Sysmon events."""

    __slots__ = ("action_type", "tag", "importance", "is_dangerous", "is_safe_dev", "reputation")

    def __init__(
        self,
        action_type: str,
        tag: str,
        importance: int,
        is_dangerous: bool,
        is_safe_dev: bool,
        reputation: str,
    ) -> None:
        self.action_type = action_type
        self.tag = tag
        self.importance = importance
        self.is_dangerous = is_dangerous
        self.is_safe_dev = is_safe_dev
        self.reputation = reputation


def _is_loopback(ip: str | None) -> bool:
    if not ip:
        return False
    s = ip.strip()
    return s.startswith("127.") or s in {"::1", "0.0.0.0"} or s.startswith("169.254.")


_PERSIST_PATH_TOKENS = (
    "\\startup\\",
    "\\start menu\\programs\\startup",
)


def _is_persistence_path(target: str | None) -> bool:
    if not target:
        return False
    t = target.replace("/", "\\").lower()
    return any(token in t for token in _PERSIST_PATH_TOKENS)


_PERSIST_REG_TOKENS = (
    "\\run",
    "\\runonce",
    "\\image file execution options",
    "\\winlogon\\shell",
    "\\winlogon\\userinit",
    "\\appinit_dlls",
    "\\services\\",  # service install via registry
)


def _is_persistence_registry(target: str | None) -> bool:
    if not target:
        return False
    t = target.lower()
    return any(token in t for token in _PERSIST_REG_TOKENS)


class EventLogReader:
    def __init__(self, hostname: str, username: str, device_id: str) -> None:
        self.hostname = hostname
        self.username = username
        self.device_id = device_id
        self.last_rid: dict[str, int] = {
            "sec_4688": 0,
            "ps_4104": 0,
            "sysmon_1": 0,
            "sysmon_3": 0,
            "sysmon_11": 0,
            "sysmon_13": 0,
        }
        self.enabled = WIN
        self._scripts_cache: dict[str, str] = self._build_scripts()
        self.warnings: list[str] = []
        # Tri-state: True / False / None (unknown). Non-admin probes often
        # cannot answer auditpol, which previously got reported as False and
        # produced a false "audit OFF" warning. None means "could not verify".
        self.policy: dict[str, Any] = {
            "audit_4688": None,
            "audit_cmdline": False,
            "scriptblock_logging": False,
            "sysmon_present": False,
            "can_read_security": False,
        }
        if not WIN:
            self.warnings.append("EventLogReader inactive on non-Windows host.")
        else:
            self._probe_policy()

    # --- Script builders ---
    # Use the literal token __RID__ as RecordId placeholder so PowerShell's
    # native @{...} hashtable braces aren't mistaken for Python format slots.
    def _build_scripts(self) -> dict[str, str]:
        return {
            "sec_4688": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -FilterHashtable @{LogName='Security';Id=4688;StartTime=(Get-Date).AddSeconds(-30)} "
                "-MaxEvents 50 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$d['SubjectUserName']; "
                "    new_pid=$d['NewProcessId']; new_image=$d['NewProcessName']; "
                "    parent_pid=$d['ProcessId']; parent_image=$d['ParentProcessName']; "
                "    cmdline=$d['CommandLine']; "
                "    token_elev=$d['TokenElevationType']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
            "ps_4104": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -LogName 'Microsoft-Windows-PowerShell/Operational' "
                "-FilterXPath \"*[System[EventID=4104 and TimeCreated[timediff(@SystemTime) <= 30000]]]\" "
                "-MaxEvents 25 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$_.UserId.Value; pid=$_.ProcessId; "
                "    script_block=$d['ScriptBlockText']; "
                "    path=$d['Path']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
            "sysmon_1": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -LogName 'Microsoft-Windows-Sysmon/Operational' "
                "-FilterXPath \"*[System[EventID=1 and TimeCreated[timediff(@SystemTime) <= 30000]]]\" "
                "-MaxEvents 50 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$d['User']; "
                "    new_pid=$d['ProcessId']; new_image=$d['Image']; "
                "    parent_pid=$d['ParentProcessId']; parent_image=$d['ParentImage']; "
                "    parent_cmdline=$d['ParentCommandLine']; "
                "    cmdline=$d['CommandLine']; hashes=$d['Hashes']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
            # Sysmon 3 — outbound/inbound TCP/UDP connections.
            "sysmon_3": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -LogName 'Microsoft-Windows-Sysmon/Operational' "
                "-FilterXPath \"*[System[EventID=3 and TimeCreated[timediff(@SystemTime) <= 30000]]]\" "
                "-MaxEvents 40 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$d['User']; "
                "    new_pid=$d['ProcessId']; new_image=$d['Image']; "
                "    src_ip=$d['SourceIp']; src_port=$d['SourcePort']; "
                "    dst_ip=$d['DestinationIp']; dst_port=$d['DestinationPort']; "
                "    proto=$d['Protocol']; initiated=$d['Initiated']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
            # Sysmon 11 — file create.
            "sysmon_11": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -LogName 'Microsoft-Windows-Sysmon/Operational' "
                "-FilterXPath \"*[System[EventID=11 and TimeCreated[timediff(@SystemTime) <= 30000]]]\" "
                "-MaxEvents 40 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$d['User']; "
                "    pid=$d['ProcessId']; image=$d['Image']; "
                "    target=$d['TargetFilename']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
            # Sysmon 13 — registry value set.
            "sysmon_13": (
                "$rid=__RID__; "
                "$evts = Get-WinEvent -LogName 'Microsoft-Windows-Sysmon/Operational' "
                "-FilterXPath \"*[System[EventID=13 and TimeCreated[timediff(@SystemTime) <= 30000]]]\" "
                "-MaxEvents 40 -ErrorAction SilentlyContinue | Where-Object {$_.RecordId -gt $rid}; "
                "if (-not $evts) { '[]' } else { "
                "$evts | ForEach-Object { "
                "  $xml = [xml]$_.ToXml(); $d=@{}; "
                "  foreach ($x in $xml.Event.EventData.Data) { $d[$x.Name] = $x.'#text' }; "
                "  [pscustomobject]@{ "
                "    rid=$_.RecordId; ts=$_.TimeCreated.ToString('o'); "
                "    user=$d['User']; "
                "    pid=$d['ProcessId']; image=$d['Image']; "
                "    target=$d['TargetObject']; details=$d['Details']; "
                "  } } | ConvertTo-Json -Compress -Depth 4 }"
            ),
        }

    def _render(self, key: str) -> str:
        return self._scripts_cache[key].replace("__RID__", str(self.last_rid[key]))

    # --- Channel polls ---
    def poll(self) -> list[dict[str, Any]]:
        """Returns enriched events across all enabled channels per call."""
        if not self.enabled:
            return []
        events: list[dict[str, Any]] = []
        events.extend(self._poll_4688())
        events.extend(self._poll_4104())
        events.extend(self._poll_sysmon())
        if self.policy.get("sysmon_present"):
            events.extend(self._poll_sysmon_network())
            events.extend(self._poll_sysmon_filecreate())
            events.extend(self._poll_sysmon_registry())
        return events

    def _poll_4688(self) -> list[dict[str, Any]]:
        script = self._render("sec_4688")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["sec_4688"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            cmdline = (row.get("cmdline") or "").strip() or _basename(row.get("new_image"))
            parent_name = _basename(row.get("parent_image"))
            # local-user-scan owns net-user create/delete/disable — skip the
            # 4688 duplicate so the analyst sees one row per action, not two.
            if self._NET_USER_4104_RE.search(cmdline):
                continue
            signal = classify(cmdline, parent_name=parent_name)
            proc_user = row.get("user")
            admin_label = admin_pending.consume(cmdline)
            if admin_label:
                # Analyst-initiated SOC action — strip the dangerous
                # classification so the rule engine doesn't punish the analyst
                # for running their own containment command.
                signal.action_type = "soc_admin_action"
                signal.is_dangerous = False
                signal.is_safe_dev = True
                signal.tag = "soc_admin_action"
                signal.importance = 2
                signal.reputation = "trusted"
            if self._suppress_noise(proc_user, row.get("new_image"), signal.action_type, signal.is_dangerous, "4688"):
                continue
            if signal.action_type == "system_noise" and not signal.is_dangerous:
                continue  # skip benign noise — don't flood dashboard
            out.append(self._to_ghost_event(
                action=signal.action_type,
                signal=signal,
                cmdline=cmdline,
                pid=_int(row.get("new_pid")),
                parent_pid=_int(row.get("parent_pid")),
                parent_image=row.get("parent_image"),
                parent_name=parent_name,
                proc_image=row.get("new_image"),
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_4688",
                extra={"token_elevation": row.get("token_elev"), "soc_admin_action": bool(admin_label)},
            ))
        self.last_rid["sec_4688"] = max_rid
        return out

    # Script-block fingerprints that the local-user-scan path already covers
    # definitively. PowerShell 4104 logs every compiled block (including ones
    # that never executed and ones that quoted these strings while building a
    # signature). Pulling them into the SOC fleet view duplicates the
    # local-user-scan event AND can mis-attribute the actor to whatever
    # session compiled the block — leading to phantom users like `khan`.
    _NET_USER_4104_RE = re.compile(
        r"net1?(?:\.exe)?\s+user\s+[A-Za-z0-9._\-$]{1,32}\b[^\r\n]*?/(add|delete|active:)",
        re.IGNORECASE,
    )

    def _poll_4104(self) -> list[dict[str, Any]]:
        script = self._render("ps_4104")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["ps_4104"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            block = (row.get("script_block") or "").strip()
            if not block:
                continue
            # Skip net-user script blocks — local-user-scan is the authoritative
            # source for account add / remove / disable events.
            if self._NET_USER_4104_RE.search(block):
                continue
            # Re-classify on the decoded scriptblock — this is where -enc payloads
            # become visible. We synthesize a cmdline `powershell <block>` so the
            # classifier's dangerous-pattern matchers see the contents.
            synth_cmd = f"powershell {block}"
            signal = classify(synth_cmd)
            # Only escalate to command_exec when the classifier flagged the
            # contents as dangerous. Long benign script blocks (npm wrappers,
            # PowerShell profile init, vite/uvicorn launchers) must NOT be
            # promoted on length alone — that was the source of the dev-cmd
            # false-positive where the developer's own backend/frontend
            # launcher window registered as suspicious command_exec.
            signal_action = signal.action_type
            if signal.is_dangerous and signal_action in {"system_noise", "process_spawn"}:
                signal_action = "command_exec"
            proc_user = row.get("user")
            if self._suppress_noise(proc_user, "powershell.exe", signal_action, signal.is_dangerous, "4104"):
                continue
            out.append(self._to_ghost_event(
                action=signal_action,
                signal=signal,
                cmdline=block[:600],
                pid=_int(row.get("pid")),
                parent_pid=None,
                parent_image=None,
                parent_name=None,
                proc_image="powershell.exe",
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_4104",
                extra={"script_path": row.get("path"), "channel": "powershell-scriptblock"},
            ))
        self.last_rid["ps_4104"] = max_rid
        return out

    def _poll_sysmon(self) -> list[dict[str, Any]]:
        script = self._render("sysmon_1")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["sysmon_1"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            cmdline = (row.get("cmdline") or "").strip() or _basename(row.get("new_image"))
            parent_name = _basename(row.get("parent_image"))
            signal = classify(cmdline, parent_name=parent_name)
            proc_user = row.get("user")
            if self._suppress_noise(proc_user, row.get("new_image"), signal.action_type, signal.is_dangerous, "sysmon"):
                continue
            if signal.action_type == "system_noise" and not signal.is_dangerous:
                continue
            out.append(self._to_ghost_event(
                action=signal.action_type,
                signal=signal,
                cmdline=cmdline,
                pid=_int(row.get("new_pid")),
                parent_pid=_int(row.get("parent_pid")),
                parent_image=row.get("parent_image"),
                parent_name=parent_name,
                proc_image=row.get("new_image"),
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_sysmon",
                extra={
                    "parent_cmdline": (row.get("parent_cmdline") or "")[:300] or None,
                    "hashes": row.get("hashes"),
                },
            ))
        self.last_rid["sysmon_1"] = max_rid
        return out

    # --- Sysmon 3 / 11 / 13: network, file, registry ------------------
    def _poll_sysmon_network(self) -> list[dict[str, Any]]:
        script = self._render("sysmon_3")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["sysmon_3"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            dst_port = _int(row.get("dst_port"))
            dst_ip = (row.get("dst_ip") or "").strip()
            image = row.get("new_image") or ""
            proc_user = row.get("user")
            # Suspicious-ports list comes from config — match Sysmon-only signal
            from backend.config import SUSPICIOUS_PORTS
            is_dangerous = dst_port in set(SUSPICIOUS_PORTS) and not _is_loopback(dst_ip)
            action = "remote_shell" if is_dangerous else "network_connection"
            if self._suppress_noise(proc_user, image, action, is_dangerous, "sysmon3"):
                continue
            signal = _SyntheticSignal(
                action_type=action,
                tag="net.connect",
                importance=8 if is_dangerous else 2,
                is_dangerous=is_dangerous,
                is_safe_dev=False,
                reputation="suspicious" if is_dangerous else "common",
            )
            cmdline = f"connect {row.get('proto') or 'tcp'} {dst_ip}:{dst_port}"
            out.append(self._to_ghost_event(
                action=action,
                signal=signal,
                cmdline=cmdline,
                pid=_int(row.get("new_pid")),
                parent_pid=None,
                parent_image=None,
                parent_name=None,
                proc_image=image,
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_sysmon3",
                extra={
                    "dst_ip": dst_ip,
                    "dst_port": dst_port,
                    "src_ip": row.get("src_ip"),
                    "src_port": _int(row.get("src_port")),
                    "protocol": row.get("proto"),
                    "initiated": row.get("initiated"),
                },
            ))
        self.last_rid["sysmon_3"] = max_rid
        return out

    def _poll_sysmon_filecreate(self) -> list[dict[str, Any]]:
        script = self._render("sysmon_11")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["sysmon_11"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            target = (row.get("target") or "").strip()
            if not target:
                continue
            image = row.get("image")
            proc_user = row.get("user")
            persistence = _is_persistence_path(target)
            action = "persistence_attempt" if persistence else "file_create"
            if self._suppress_noise(proc_user, image, action, persistence, "sysmon11"):
                continue
            signal = _SyntheticSignal(
                action_type=action,
                tag="fs.create",
                importance=9 if persistence else 1,
                is_dangerous=persistence,
                is_safe_dev=False,
                reputation="suspicious" if persistence else "common",
            )
            cmdline = f"create {target}"
            out.append(self._to_ghost_event(
                action=action,
                signal=signal,
                cmdline=cmdline,
                pid=_int(row.get("pid")),
                parent_pid=None,
                parent_image=None,
                parent_name=None,
                proc_image=image,
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_sysmon11",
                extra={"target_filename": target},
            ))
        self.last_rid["sysmon_11"] = max_rid
        return out

    def _poll_sysmon_registry(self) -> list[dict[str, Any]]:
        script = self._render("sysmon_13")
        rows = _run_powershell(script)
        out: list[dict[str, Any]] = []
        max_rid = self.last_rid["sysmon_13"]
        for row in rows:
            try:
                rid = int(row.get("rid") or 0)
            except Exception:
                rid = 0
            max_rid = max(max_rid, rid)
            target = (row.get("target") or "").strip()
            if not target:
                continue
            image = row.get("image")
            proc_user = row.get("user")
            persistence = _is_persistence_registry(target)
            action = "persistence_attempt" if persistence else "registry_write"
            if self._suppress_noise(proc_user, image, action, persistence, "sysmon13"):
                continue
            signal = _SyntheticSignal(
                action_type=action,
                tag="reg.set",
                importance=9 if persistence else 1,
                is_dangerous=persistence,
                is_safe_dev=False,
                reputation="suspicious" if persistence else "common",
            )
            cmdline = f"set {target}={(row.get('details') or '')[:80]}"
            out.append(self._to_ghost_event(
                action=action,
                signal=signal,
                cmdline=cmdline,
                pid=_int(row.get("pid")),
                parent_pid=None,
                parent_image=None,
                parent_name=None,
                proc_image=image,
                proc_user=proc_user,
                ts_iso=row.get("ts"),
                source="winlog_sysmon13",
                extra={"reg_target": target, "reg_details": (row.get("details") or "")[:300]},
            ))
        self.last_rid["sysmon_13"] = max_rid
        return out

    # --- Conversion ---
    def _to_ghost_event(
        self,
        action: str,
        signal: Any,
        cmdline: str,
        pid: int | None,
        parent_pid: int | None,
        parent_image: str | None,
        parent_name: str | None,
        proc_image: str | None,
        proc_user: str | None,
        ts_iso: str | None,
        source: str,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ts = ts_iso or datetime.now().isoformat()
        try:
            hour = datetime.fromisoformat(ts.replace("Z", "+00:00")).hour
        except Exception:
            hour = datetime.now().hour
        raw_user = proc_user or self.username or "local_system"
        resolved_user, sid_resolved = self._resolve_user(str(raw_user))
        username = display_username(resolved_user)
        meta = {
            "command": cmdline[:300],
            "cmdline": cmdline[:300],
            "pid": pid,
            "parent_pid": parent_pid,
            "parent_name": parent_name,
            "parent_image": parent_image,
            "process_image": proc_image,
            "process_username": username,
            "raw_process_username": raw_user,
            "sid_resolved": sid_resolved,
            "identity_kind": "sid" if is_sid(str(raw_user)) else "username",
            "system_account": is_system_account(resolved_user),
            "reputation": getattr(signal, "reputation", "unknown"),
            "telemetry_source": source,
            "channel": source,
            "classifier_tag": signal.tag,
            "is_safe_dev": signal.is_safe_dev,
            "is_dangerous": signal.is_dangerous,
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": username,
            "persona": "developer" if username == self.username else "office_worker",
        }
        if extra:
            meta.update({k: v for k, v in extra.items() if v is not None})
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": ts,
            "user_id": username,
            "device_id": self.device_id,
            "hostname": self.hostname,
            "username": username,
            "event_type": action,
            "source": source,
            "feature_vector": {
                "action_type": action,
                "location_ip": NORMAL_IP,
                "hour_of_day": hour,
                "day_of_week": datetime.now().weekday(),
                "resource_importance": signal.importance,
                "session_duration_sec": 60,
            },
            "metadata": meta,
        }

    def _resolve_user(self, value: str) -> tuple[str, bool]:
        if is_sid(value):
            username, ok = resolve_sid(value)
            return username, ok
        return value, False

    def _suppress_noise(
        self,
        proc_user: str | None,
        process_name: str | None,
        action: str,
        is_dangerous: bool,
        channel: str,
    ) -> bool:
        raw_user = proc_user or ""
        resolved_user, sid_ok = self._resolve_user(raw_user)
        if is_sid(raw_user) and resolved_user == "unknown_sid" and not is_dangerous:
            logger.debug("[noise-filter] Suppressed SID event channel=%s sid=%s action=%s", channel, raw_user, action)
            return True
        if should_suppress_system_noise(resolved_user, process_name, action, is_dangerous):
            logger.debug(
                "[noise-filter] Suppressed SID event channel=%s user=%s process=%s action=%s sid_resolved=%s",
                channel,
                resolved_user,
                process_name,
                action,
                sid_ok,
            )
            return True
        return False

    def status(self) -> dict[str, Any]:
        # `audit_4688` may be None (unknown). Treat unknown as "maybe ready"
        # so the dashboard does not flap to red when the probe cannot speak
        # to auditpol but other signals are healthy.
        ready = self.enabled and (
            bool(self.policy.get("audit_4688"))
            or self.policy.get("audit_4688") is None
            or self.policy.get("scriptblock_logging")
            or self.policy.get("sysmon_present")
        )
        return {
            "enabled": self.enabled,
            "ready": ready,
            "platform": platform.system(),
            "last_record_ids": dict(self.last_rid),
            "policy": dict(self.policy),
            "warnings": list(self.warnings),
        }

    # --- Audit / logging policy probe (runs once at startup) ---
    def _probe_policy(self) -> None:
        """Cheap probe: detect whether the host has audit + scriptblock logging
        enabled and whether Sysmon is present. Lets the dashboard show the
        actual reason for 'EventLog off' instead of a binary on/off."""
        probe = (
            "$out=@{}; "
            # ProcessCreationIncludeCmdLine_Enabled (registry, readable by user)
            "try { $cmd = (Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System\\Audit' -ErrorAction Stop).ProcessCreationIncludeCmdLine_Enabled } catch { $cmd = 0 }; "
            "$out['audit_cmdline'] = ($cmd -eq 1); "
            # auditpol Process Creation. Without admin this returns nothing on
            # stdout AND exits non-zero. Capture stderr too so the empty case
            # is distinguishable from a real 'No Auditing' answer.
            "$apOut=''; $apErr=''; "
            "try { $apOut = (& auditpol /get /subcategory:'Process Creation' 2>&1 | Out-String) } catch { $apErr = $_.Exception.Message }; "
            "if ($apOut -match 'Success and Failure' -or $apOut -match 'Success' -or $apOut -match 'Failure') { $out['audit_4688'] = $true } "
            "elseif ($apOut -match 'No Auditing') { $out['audit_4688'] = $false } "
            "else { $out['audit_4688'] = $null }; "
            # PowerShell ScriptBlock logging
            "try { $sb = (Get-ItemProperty 'HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ScriptBlockLogging' -ErrorAction Stop).EnableScriptBlockLogging } catch { $sb = 0 }; "
            "$out['scriptblock_logging'] = ($sb -eq 1); "
            # Sysmon present? Look for service.
            "try { $sm = (Get-Service -Name 'Sysmon*' -ErrorAction Stop | Select-Object -First 1) } catch { $sm = $null }; "
            "$out['sysmon_present'] = ($sm -ne $null); "
            # Can read Security log?
            "try { $r = Get-WinEvent -LogName Security -MaxEvents 1 -ErrorAction Stop; $out['can_read_security'] = $true } catch { $out['can_read_security'] = $false }; "
            # Positive proof: any 4688 in last 24h means audit IS on, regardless of auditpol.
            "if ($out['can_read_security']) { "
            "  try { $r2 = Get-WinEvent -FilterHashtable @{LogName='Security';Id=4688;StartTime=(Get-Date).AddHours(-24)} -MaxEvents 1 -ErrorAction Stop; if ($r2) { $out['audit_4688'] = $true } } catch {} "
            "} "
            "[pscustomobject]$out | ConvertTo-Json -Compress"
        )
        rows = _run_powershell(probe)
        if not rows:
            self.warnings.append("Audit policy probe returned no data — backend may lack permission to query.")
            return
        data = rows[0] if isinstance(rows, list) else rows
        for key in self.policy:
            val = data.get(key)
            if val is None:
                self.policy[key] = None if key == "audit_4688" else False
            elif isinstance(val, bool):
                self.policy[key] = val
            elif isinstance(val, str):
                lowered = val.lower()
                if lowered in {"true", "1", "yes"}:
                    self.policy[key] = True
                elif lowered in {"false", "0", "no"}:
                    self.policy[key] = False
                else:
                    self.policy[key] = None if key == "audit_4688" else False
        # Warnings: only emit when we POSITIVELY know a feature is off. Unknown
        # state (None) is not a problem, just an unverifiable detail. Also,
        # if Security log is unreadable we cannot trust most of the other
        # signals, so we prioritise that warning and stay quiet about the rest.
        if self.policy["can_read_security"] is False:
            self.warnings.append(
                "Backend cannot read Security log. Run backend as Administrator, "
                "or add account to 'Event Log Readers' group then sign out + back in."
            )
            # Audit state is unverifiable from here — drop other warnings.
            return
        if self.policy["audit_4688"] is False:
            self.warnings.append("Process Creation audit (4688) is OFF. Run WINDOWS_TELEMETRY_SETUP.md step 1.")
        if not self.policy["audit_cmdline"]:
            self.warnings.append("Process cmdline inclusion is OFF. Run WINDOWS_TELEMETRY_SETUP.md step 2.")
        if not self.policy["scriptblock_logging"]:
            self.warnings.append("PowerShell ScriptBlock logging is OFF. Encoded shells (-enc) will be invisible. Run step 3.")


def _int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(str(value).replace("0x", ""), 16) if isinstance(value, str) and value.startswith("0x") else int(value)
    except Exception:
        try:
            return int(str(value), 16)
        except Exception:
            return None
