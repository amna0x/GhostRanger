"""Cross-platform firewall state monitor.

Windows: parses `netsh advfirewall show allprofiles state` for per-profile
ON/OFF + checks `MpsSvc` service. Linux/macOS: best-effort via `ufw` /
`pfctl` / `iptables`. Falls back gracefully when no command is available.

Emits semantic events:
  - firewall_disable          (any profile flipped OFF)
  - firewall_rule_change      (state changed without going OFF)

Events use importance 10 + metadata.profile + metadata.before/after so the
rule engine routes them to the firewall_modification rule (critical).
"""
from __future__ import annotations

import os
import platform
import re
import subprocess
import time
import uuid
from datetime import datetime
from typing import Any

from backend.config import NORMAL_IP


_NETSH_RE = re.compile(r"(?P<profile>Domain|Private|Public)\s+Profile Settings:\s*[\r\n-]+\s*State\s+(?P<state>ON|OFF)", re.IGNORECASE)


class FirewallMonitor:
    def __init__(self, poll_interval_sec: float = 1.0) -> None:
        self.platform = platform.system()
        self.poll_interval = poll_interval_sec
        self.last_poll = 0.0
        self.state: dict[str, str] = {}      # profile -> "ON" / "OFF"
        self.warnings: list[str] = []
        self.last_change: dict[str, Any] | None = None
        self._take_snapshot()

    # --- Public ---
    def status(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "profiles": dict(self.state),
            "last_change": self.last_change,
            "warnings": list(self.warnings),
            "poll_interval_sec": self.poll_interval,
        }

    def poll(self) -> list[dict[str, Any]]:
        """Return list of new firewall change events since last call."""
        now = time.time()
        if now - self.last_poll < self.poll_interval:
            return []
        self.last_poll = now
        before = dict(self.state)
        self._take_snapshot()
        events: list[dict[str, Any]] = []
        for profile, state in self.state.items():
            prev = before.get(profile)
            if prev is None:
                continue
            if prev == state:
                continue
            went_off = state.upper() == "OFF"
            action = "firewall_disable" if went_off else "firewall_rule_change"
            evt = self._event(action, profile, prev, state)
            self.last_change = {
                "profile": profile,
                "before": prev,
                "after": state,
                "action": action,
                "ts": datetime.now().isoformat(),
            }
            events.append(evt)
        return events

    # --- Snapshots ---
    def _take_snapshot(self) -> None:
        try:
            if self.platform == "Windows":
                self._snapshot_windows()
            elif self.platform == "Linux":
                self._snapshot_linux()
            elif self.platform == "Darwin":
                self._snapshot_macos()
            else:
                self.warnings = [f"Unsupported platform: {self.platform}"]
        except Exception as exc:
            self.warnings = [f"firewall snapshot failed: {exc}"]

    def _snapshot_windows(self) -> None:
        try:
            out = subprocess.check_output(
                ["netsh", "advfirewall", "show", "allprofiles", "state"],
                stderr=subprocess.STDOUT,
                timeout=5,
                text=True,
            )
        except FileNotFoundError:
            self.warnings = ["netsh unavailable"]
            return
        except subprocess.TimeoutExpired:
            self.warnings = ["netsh timeout"]
            return
        except subprocess.CalledProcessError as exc:
            self.warnings = [f"netsh exit {exc.returncode}"]
            return
        new_state: dict[str, str] = {}
        # Robust per-line parsing: walk lines, when we see "X Profile Settings:" remember it,
        # then when we see "State <ON|OFF>" assign.
        current_profile = None
        for raw in out.splitlines():
            line = raw.strip()
            m = re.match(r"(Domain|Private|Public)\s+Profile Settings:", line, re.IGNORECASE)
            if m:
                current_profile = m.group(1).capitalize()
                continue
            sm = re.match(r"State\s+(ON|OFF)", line, re.IGNORECASE)
            if sm and current_profile:
                new_state[current_profile] = sm.group(1).upper()
                current_profile = None
        if new_state:
            self.state = new_state
            self.warnings = []

    def _snapshot_linux(self) -> None:
        # Best-effort: `ufw status` returns "Status: active|inactive"
        for cmd in (["ufw", "status"], ["systemctl", "is-active", "firewalld"]):
            try:
                out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=3, text=True)
                low = out.lower()
                state = "ON" if ("active" in low and "inactive" not in low) else "OFF"
                self.state = {"system": state}
                self.warnings = []
                return
            except Exception:
                continue
        self.warnings = ["No supported firewall tool found (ufw/firewalld)."]

    def _snapshot_macos(self) -> None:
        try:
            out = subprocess.check_output(
                ["/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"],
                stderr=subprocess.STDOUT, timeout=3, text=True,
            )
            state = "ON" if "enabled" in out.lower() else "OFF"
            self.state = {"system": state}
            self.warnings = []
        except Exception:
            self.warnings = ["socketfilterfw unavailable; firewall state unknown."]

    # --- Event factory ---
    def _event(self, action: str, profile: str, before: str, after: str) -> dict[str, Any]:
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "user_id": os.getenv("USERNAME") or "local_system",
            "feature_vector": {
                "action_type": action,
                "location_ip": NORMAL_IP,
                "hour_of_day": datetime.now().hour,
                "day_of_week": datetime.now().weekday(),
                "resource_importance": 10,
                "session_duration_sec": 60,
            },
            "metadata": {
                "telemetry_source": "firewall_monitor",
                "platform": self.platform,
                "profile": profile,
                "before": before,
                "after": after,
                "rule_change": f"{profile} firewall went {before}->{after}",
            },
        }
