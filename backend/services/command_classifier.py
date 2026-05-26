"""Semantic command classification.

Maps raw command lines to stable action types. Normal dev/admin work remains
normal or suspicious. Known dangerous patterns escalate through RuleEngine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


SEMANTIC_ACTIONS = {
    "ide_activity",
    "source_control",
    "build_process",
    "package_management",
    "developer_tool",
    "backend_server",
    "system_noise",
    "process_enum",
    "network_enum",
    "connection_enum",
    "file_create",
    "file_delete",
    "file_copy",
    "service_creation",
    "scheduled_task",
    "persistence_attempt",
    "antivirus_disable",
    "process_spawn",
    "command_exec",
    "remote_shell",
    "encoded_command",
    "credential_dumping",
    "mass_deletion",
}

KNOWN_SAFE_COMMANDS = {
    "ide_activity",
    "source_control",
    "build_process",
    "package_management",
    "developer_tool",
    "backend_server",
    "system_noise",
}

# Benign Windows / dev runtime executables. Their spawn volume is normal noise.
# Matched on exe basename (lowercased). Anything in here returns is_safe_dev=True
# and action_type="system_noise" so RuleEngine cannot flag burst/frequency on it.
BENIGN_EXECUTABLES = {
    # Windows core
    "svchost.exe", "runtimebroker.exe", "dllhost.exe", "conhost.exe",
    "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe",
    "spoolsv.exe", "audiodg.exe", "fontdrvhost.exe", "taskhostw.exe",
    "sihost.exe", "ctfmon.exe", "explorer.exe", "winlogon.exe",
    "searchindexer.exe", "searchprotocolhost.exe", "searchfilterhost.exe",
    "msmpeng.exe", "mssense.exe", "securityhealthservice.exe",
    "securityhealthsystray.exe", "compattelrunner.exe", "mousocoreworker.exe",
    "wmiprvse.exe", "backgroundtaskhost.exe", "applicationframehost.exe",
    "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "systemsettings.exe", "userinit.exe", "lsaiso.exe",
    "cmd.exe", "powershell.exe", "pwsh.exe",  # bare shell launch is not yet dangerous
    # Browsers / chat / collab
    "chrome.exe", "msedge.exe", "msedgewebview2.exe", "firefox.exe",
    "brave.exe", "opera.exe", "iexplore.exe",
    "slack.exe", "discord.exe", "teams.exe", "zoom.exe", "skype.exe",
    # Dev runtimes / tools
    "code.exe", "code - insiders.exe", "cursor.exe", "electron.exe",
    "node.exe", "npm.exe", "yarn.exe", "pnpm.exe", "deno.exe", "bun.exe",
    "python.exe", "pythonw.exe", "py.exe", "pip.exe", "uvicorn.exe",
    "git.exe", "git-bash.exe", "wsl.exe", "wslhost.exe", "vmcompute.exe",
    "docker.exe", "dockerd.exe", "com.docker.backend.exe", "vmmem.exe",
    "gh.exe", "gpg.exe", "gpg-agent.exe", "ssh-agent.exe",
    "onedrive.exe", "fileexplorer.exe", "notepad.exe", "wordpad.exe",
    "java.exe", "javaw.exe", "javac.exe", "rustc.exe", "cargo.exe",
    "go.exe", "ruby.exe", "dotnet.exe", "msbuild.exe", "devenv.exe",
    "tsserver.exe", "esbuild.exe", "rollup.exe", "webpack.exe", "vite.exe",
    "git-credential-manager.exe", "git-credential-manager-core.exe",
}

# Known safe parent->child pairs (parent.lower(), child.lower()). When the
# child is spawned by one of these parents, suppress to system_noise even if
# the child name alone might look generic.
SAFE_PARENT_CHILD = {
    ("code.exe", "node.exe"),
    ("code.exe", "powershell.exe"),
    ("code.exe", "cmd.exe"),
    ("code.exe", "python.exe"),
    ("electron.exe", "node.exe"),
    ("explorer.exe", "powershell.exe"),
    ("explorer.exe", "cmd.exe"),
    ("chrome.exe", "chrome.exe"),
    ("msedge.exe", "msedge.exe"),
    ("msedgewebview2.exe", "msedgewebview2.exe"),
    ("git.exe", "git-credential-manager.exe"),
    ("npm.exe", "node.exe"),
    ("pnpm.exe", "node.exe"),
    ("yarn.exe", "node.exe"),
    ("docker.exe", "com.docker.backend.exe"),
}

# Dangerous parent->child combos. These are the ones that should escalate
# regardless of command content (Office spawning shell, etc.).
DANGEROUS_PARENT_CHILD = {
    ("winword.exe", "powershell.exe"),
    ("winword.exe", "cmd.exe"),
    ("excel.exe", "powershell.exe"),
    ("excel.exe", "cmd.exe"),
    ("outlook.exe", "powershell.exe"),
    ("powerpnt.exe", "powershell.exe"),
    ("mshta.exe", "powershell.exe"),
    ("wmic.exe", "powershell.exe"),
    ("rundll32.exe", "powershell.exe"),
    ("regsvr32.exe", "powershell.exe"),
    ("powershell.exe", "cmd.exe"),  # only flagged when chained with a dangerous cmdline
}

KNOWN_DEV_COMMANDS = KNOWN_SAFE_COMMANDS | {"process_enum"}

KNOWN_ADMIN_COMMANDS = {
    "network_enum",
    "connection_enum",
    "file_copy",
}

PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(code|code-insiders|cursor|webstorm|pycharm|sublime|notepad\+\+)\b"), "ide_activity"),
    (re.compile(r"\b(git|hg|svn)\b"), "source_control"),
    (re.compile(r"\b(npm|yarn|pnpm|webpack|vite|rollup|tsc|gradle|mvn|cargo|make)\b"), "build_process"),
    (re.compile(r"\b(pip|pipx|pip3|poetry|conda|brew|apt|apt-get|choco|winget)\b"), "package_management"),
    (re.compile(r"\b(uvicorn|gunicorn|hypercorn|django-admin|fastapi|flask)\b"), "backend_server"),
    (re.compile(r"\b(python|python3|node|deno|bun|ruby|go|java|dotnet|rustc)\b"), "developer_tool"),
    (re.compile(r"\b(tasklist|ps|top|htop|get-process|process-list)\b"), "process_enum"),
    (re.compile(r"\b(ipconfig|ifconfig|ip\s+addr|route|tracert|traceroute|ping|nslookup|dig)\b"), "network_enum"),
    (re.compile(r"\b(netstat|ss|lsof)\b"), "connection_enum"),
    (re.compile(r"\b(mkdir|new-item.*-itemtype.*directory|touch)\b"), "file_create"),
    (re.compile(r"\b(rm|del|erase|remove-item|rmdir|rd)\b"), "file_delete"),
    (re.compile(r"\b(cp|copy|xcopy|robocopy|copy-item|move-item|mv)\b"), "file_copy"),
]

# Patterns specifically for the new high-signal detections requested by user:
# powershell -enc, ssh user@host, net user administrator, netsh advfirewall ...
HIGH_SIGNAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"netsh\s+advfirewall\s+set\s+(allprofiles|currentprofile|domainprofile|privateprofile|publicprofile)\s+state\s+off"), "firewall_disable"),
    (re.compile(r"netsh\s+advfirewall\s+(reset|set)\b"), "firewall_rule_change"),
    (re.compile(r"\bnet\s+user\s+(administrator|admin)\b"), "privilege_escalation"),
    (re.compile(r"\bnet\s+localgroup\s+administrators\b.*\/add"), "privilege_escalation"),
    (re.compile(r"\bssh(?:\.exe)?\s+[^\s@]+@\S+"), "remote_shell"),
    (re.compile(r"\bplink(?:\.exe)?\s+\S+"), "remote_shell"),
    (re.compile(r"\bsftp(?:\.exe)?\s+\S+@\S+"), "remote_shell"),
    (re.compile(r"\bscp(?:\.exe)?\s+\S+\s+\S+@\S+"), "remote_shell"),
]

DANGEROUS_COMMAND_PATTERNS = [
    re.compile(r"\b(powershell|pwsh)(?:\.exe)?\b.*\s-(enc|encodedcommand|e)\b"),
    re.compile(r"frombase64string\s*\("),
    re.compile(r"base64\s+--decode"),
    re.compile(r"curl\s+.*\|\s*sh"),
    re.compile(r"wget\s+.*\|\s*sh"),
    re.compile(r"chmod\s+777"),
    re.compile(r"icacls.*everyone:f"),
    re.compile(r"net\s+user\s+\S+\s+/add"),
    re.compile(r"reg\s+add\s+.*hklm"),
    re.compile(r"reg\s+add\s+.*\\run"),
    re.compile(r"set-mppreference\s+.*disable(realtime|behavior|ioav|script)monitoring\s+\$?true"),
    re.compile(r"\bsc\s+(create|config|delete)\b"),
    re.compile(r"\bnew-service\b"),
    re.compile(r"\bschtasks\s+.*\/create"),
    re.compile(r"\bmimikatz\b"),
    re.compile(r"\binvoke-mimikatz\b"),
    re.compile(r"\bsekurlsa::"),
    re.compile(r"\blsass\b.*\bdump\b"),
    re.compile(r"\bprocdump(?:64)?(?:\.exe)?\b.*\blsass\b"),
    re.compile(r"\bnc\s+-l"),
    re.compile(r"\b(rm|del|erase|remove-item)\b.*\b(-rf|/s|/q|recurse)\b"),
    re.compile(r"scp\s+.*payroll"),
    re.compile(r"rundll32\s+.*\.dll"),
    re.compile(r"certutil\s+-urlcache"),
]


@dataclass
class CommandSignal:
    raw: str
    action_type: str
    importance: int
    is_safe_dev: bool
    is_dangerous: bool
    tag: str
    reputation: str = "unknown"  # trusted | common | unknown | risky | malicious


def _exe_basename(text: str) -> str:
    """Extract bare exe basename from a cmdline ('C:\\foo\\chrome.exe --bar' -> 'chrome.exe')."""
    if not text:
        return ""
    head = text.split()[0] if text.split() else text
    head = head.strip('"').strip("'")
    if "\\" in head:
        head = head.rsplit("\\", 1)[-1]
    if "/" in head:
        head = head.rsplit("/", 1)[-1]
    return head.lower()


def classify(raw_command: str, parent_name: str | None = None) -> CommandSignal:
    """Classify a process spawn into an action_type with safety + reputation tags.

    Pipeline:
      1. Encoded-shell first: powershell -enc / base64 etc. always escalate.
      2. Dangerous-pattern second: net user, schtasks /create, mimikatz, ...
      3. High-signal extras: netsh advfirewall off, ssh user@host, net user admin.
      4. Dangerous parent->child ancestry (Office spawning shell, etc.).
      5. Safe parent->child ancestry (vscode -> node, chrome -> chrome, ...).
      6. Benign exe basename: classify as system_noise (treated as safe-dev).
      7. Pattern-based dev/admin classification.
      8. Fallback: process_spawn with reputation=unknown, importance=2.
    """
    text = (raw_command or "").strip().lower()
    parent = (parent_name or "").strip().lower()
    exe = _exe_basename(text)

    if not text:
        return CommandSignal(raw=raw_command, action_type="system_noise", importance=1,
                             is_safe_dev=True, is_dangerous=False, tag="generic", reputation="trusted")

    for pat in DANGEROUS_COMMAND_PATTERNS:
        if pat.search(text):
            action_type = _danger_action(text)
            return CommandSignal(
                raw=raw_command, action_type=action_type,
                importance=_importance_for(action_type),
                is_safe_dev=False, is_dangerous=True,
                tag=_tag_for(action_type), reputation="malicious",
            )

    for pat, action in HIGH_SIGNAL_PATTERNS:
        if pat.search(text):
            return CommandSignal(
                raw=raw_command, action_type=action,
                importance=_importance_for(action),
                is_safe_dev=False, is_dangerous=True,
                tag=_tag_for(action), reputation="risky" if action == "remote_shell" else "malicious",
            )

    if parent and (parent, exe) in DANGEROUS_PARENT_CHILD:
        return CommandSignal(
            raw=raw_command, action_type="command_exec",
            importance=8, is_safe_dev=False, is_dangerous=True,
            tag="ancestry-bad", reputation="risky",
        )

    if parent and (parent, exe) in SAFE_PARENT_CHILD:
        return CommandSignal(
            raw=raw_command, action_type="system_noise",
            importance=1, is_safe_dev=True, is_dangerous=False,
            tag="ancestry-ok", reputation="trusted",
        )

    # Hard-flag credential-dumping tools regardless of args.
    if exe in {"mimikatz.exe", "lazagne.exe", "pwdump.exe"}:
        return CommandSignal(
            raw=raw_command, action_type="credential_dumping",
            importance=10, is_safe_dev=False, is_dangerous=True,
            tag="cred", reputation="malicious",
        )

    # Treat every git-* helper exe as source_control. Git internals spawn many
    # subprocesses (git-fetch-pack, git-receive-pack, git-credential-manager,
    # git-subtree, git-pack-objects). Every one is benign.
    if exe.startswith("git-") or exe == "git.exe":
        return CommandSignal(
            raw=raw_command, action_type="source_control",
            importance=2, is_safe_dev=True, is_dangerous=False,
            tag="git", reputation="trusted",
        )

    if exe in BENIGN_EXECUTABLES:
        return CommandSignal(
            raw=raw_command, action_type="system_noise",
            importance=1, is_safe_dev=True, is_dangerous=False,
            tag="benign-exe", reputation="trusted",
        )

    for pat, action in PATTERNS:
        if pat.search(text):
            return CommandSignal(
                raw=raw_command, action_type=action,
                importance=_importance_for(action),
                is_safe_dev=action in KNOWN_SAFE_COMMANDS,
                is_dangerous=False, tag=_tag_for(action),
                reputation="common" if action in KNOWN_SAFE_COMMANDS else "risky",
            )

    # Truly unknown spawn — DO NOT mark suspicious. Volume alone is not signal.
    return CommandSignal(
        raw=raw_command, action_type="process_spawn",
        importance=2, is_safe_dev=False, is_dangerous=False,
        tag="generic", reputation="unknown",
    )


def _danger_action(text: str) -> str:
    if re.search(r"\b(powershell|pwsh)(?:\.exe)?\b.*\s-(enc|encodedcommand|e)\b", text) or "frombase64string" in text:
        return "encoded_command"
    if any(marker in text for marker in ("mimikatz", "sekurlsa::", "procdump", "lsass")):
        return "credential_dumping"
    if re.search(r"\b(rm|del|erase|remove-item)\b.*\b(-rf|/s|/q|recurse)\b", text):
        return "mass_deletion"
    if "set-mppreference" in text:
        return "antivirus_disable"
    if "schtasks" in text and "/create" in text:
        return "scheduled_task"
    if "reg add" in text and "\\run" in text:
        return "persistence_attempt"
    if re.search(r"\b(sc\s+(create|config)|new-service)\b", text):
        return "service_creation"
    return "command_exec"


def _importance_for(action: str) -> int:
    return {
        "system_noise": 1,
        "ide_activity": 2,
        "source_control": 2,
        "build_process": 3,
        "package_management": 4,
        "developer_tool": 3,
        "backend_server": 3,
        "process_enum": 4,
        "network_enum": 5,
        "connection_enum": 5,
        "file_create": 4,
        "file_delete": 6,
        "file_copy": 5,
        "service_creation": 9,
        "scheduled_task": 9,
        "persistence_attempt": 9,
        "antivirus_disable": 10,
        "firewall_disable": 10,
        "firewall_rule_change": 8,
        "privilege_escalation": 10,
        "remote_shell": 7,
        "encoded_command": 9,
        "credential_dumping": 10,
        "mass_deletion": 9,
        "process_spawn": 2,
        "command_exec": 8,
    }.get(action, 2)


def _tag_for(action: str) -> str:
    return {
        "system_noise": "noise",
        "ide_activity": "ide",
        "source_control": "git",
        "build_process": "build",
        "package_management": "pkg",
        "developer_tool": "dev",
        "backend_server": "server",
        "process_enum": "ps",
        "network_enum": "net",
        "connection_enum": "conn",
        "file_create": "fs+",
        "file_delete": "fs-",
        "file_copy": "fs-copy",
        "service_creation": "svc",
        "scheduled_task": "task",
        "persistence_attempt": "persist",
        "antivirus_disable": "av-off",
        "firewall_disable": "fw-off",
        "firewall_rule_change": "fw-edit",
        "privilege_escalation": "priv",
        "remote_shell": "remote",
        "encoded_command": "encoded",
        "credential_dumping": "cred",
        "mass_deletion": "delete",
        "command_exec": "danger",
    }.get(action, "generic")
