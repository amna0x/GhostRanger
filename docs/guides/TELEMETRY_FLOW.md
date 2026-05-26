# Telemetry Flow

## Event Lifecycle

```text
PC activity
  -> TelemetryEngine
  -> normalized event
  -> detector
  -> trust/risk/correlation
  -> WebSocket broker
  -> dashboards
```

## Event Model

Each analyzed result includes:

```text
device_id
hostname
username
user_id
event_type
severity
timestamp
source
trust_delta
metadata
```

## Live Monitoring Scope

Filesystem telemetry watches:

```text
live_watch/
```

Create, modify, or delete files and folders inside that directory to produce filesystem events. PowerShell built-ins such as `mkdir` and `Remove-Item` do not always spawn separate processes, so command telemetry may not see them directly; filesystem telemetry will see them when they happen under `live_watch/`.

Firewall telemetry polls OS firewall state. Windows uses `netsh advfirewall show allprofiles state`.

Process telemetry uses `psutil` and semantic classification:

- `npm`, `git`, `python`, `code` -> normal developer activity
- `netstat` -> suspicious recon
- `powershell -enc`, `schtasks /create`, `sc create`, Defender disable -> critical
