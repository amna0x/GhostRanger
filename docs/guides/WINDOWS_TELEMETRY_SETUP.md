# Windows Telemetry Setup — GhostRanger

Step-by-step for full PowerShell + process visibility on the host running this
agent. Required so the dashboard can see encoded commands, ssh, net user,
netsh advfirewall, etc., not just psutil polling.

> Run **PowerShell as Administrator** for every step.

---

## 1. Enable Process Creation auditing (Event ID 4688)

Captures every new process with username + parent PID.

```powershell
auditpol /set /subcategory:"Process Creation" /success:enable /failure:enable
```

Verify:

```powershell
auditpol /get /subcategory:"Process Creation"
```

Expected: `Success and Failure`.

---

## 2. Include the full command line in 4688 events

By default 4688 hides the cmdline. Force it on:

```powershell
$key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit"
if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
New-ItemProperty -Path $key -Name "ProcessCreationIncludeCmdLine_Enabled" `
    -Value 1 -PropertyType DWord -Force | Out-Null
gpupdate /force
```

Now Security log Event 4688 contains `CommandLine` for every spawned process.

---

## 3. Enable PowerShell ScriptBlock + Module logging

Without this, `powershell -enc <base64>` is invisible. With it, the decoded
script block is logged to the **Microsoft-Windows-PowerShell/Operational**
channel as Event ID **4104**.

```powershell
$ps = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging"
if (-not (Test-Path $ps)) { New-Item -Path $ps -Force | Out-Null }
New-ItemProperty -Path $ps -Name "EnableScriptBlockLogging" `
    -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $ps -Name "EnableScriptBlockInvocationLogging" `
    -Value 1 -PropertyType DWord -Force | Out-Null

$mod = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ModuleLogging"
if (-not (Test-Path $mod)) { New-Item -Path $mod -Force | Out-Null }
New-ItemProperty -Path $mod -Name "EnableModuleLogging" `
    -Value 1 -PropertyType DWord -Force | Out-Null
$names = "$mod\ModuleNames"
if (-not (Test-Path $names)) { New-Item -Path $names -Force | Out-Null }
New-ItemProperty -Path $names -Name "*" -Value "*" -PropertyType String -Force | Out-Null

$tr = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\Transcription"
if (-not (Test-Path $tr)) { New-Item -Path $tr -Force | Out-Null }
New-ItemProperty -Path $tr -Name "EnableTranscripting" `
    -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $tr -Name "EnableInvocationHeader" `
    -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $tr -Name "OutputDirectory" `
    -Value "C:\PSTranscripts" -PropertyType String -Force | Out-Null
```

Restart any open PowerShell session. New windows respect the policy.

Test it:

```powershell
powershell.exe -EncodedCommand "VwByAGkAdABlAC0ASABvAHMAdAAgAGgAaQA="
Get-WinEvent -LogName "Microsoft-Windows-PowerShell/Operational" -MaxEvents 3 |
  Where-Object Id -eq 4104 | Format-List TimeCreated, Message
```

You should see the decoded `Write-Host hi` in the message.

---

## 4. (Optional) Install Sysmon for richer process + network telemetry

Sysmon emits Event IDs 1 (process create with hashes + parent), 3 (network
connect), 11 (file create), 13 (registry set). Much richer than 4688.

```powershell
# download
Invoke-WebRequest -Uri "https://download.sysinternals.com/files/Sysmon.zip" `
    -OutFile "$env:TEMP\Sysmon.zip"
Expand-Archive "$env:TEMP\Sysmon.zip" -DestinationPath "$env:TEMP\Sysmon" -Force

# minimal config — start broad, tune later
@"
<Sysmon schemaversion="4.90">
  <EventFiltering>
    <ProcessCreate onmatch="exclude" />
    <NetworkConnect onmatch="include">
      <DestinationPort>22</DestinationPort>
      <DestinationPort>3389</DestinationPort>
      <DestinationPort>4444</DestinationPort>
    </NetworkConnect>
    <FileCreate onmatch="include">
      <TargetFilename condition="contains">\Startup\</TargetFilename>
      <TargetFilename condition="contains">\Run\</TargetFilename>
    </FileCreate>
  </EventFiltering>
</Sysmon>
"@ | Out-File -Encoding ascii "$env:TEMP\sysmon-cfg.xml"

& "$env:TEMP\Sysmon\Sysmon64.exe" -accepteula -i "$env:TEMP\sysmon-cfg.xml"
```

Sysmon events appear in `Microsoft-Windows-Sysmon/Operational`.

---

## 5. Verify the agent can read these logs

The Python process running GhostRanger must have permission to read the
Security log + PowerShell Operational log. The simplest path: run the
backend as **Administrator**, or add the runtime account to the local group
`Event Log Readers`:

```powershell
Add-LocalGroupMember -Group "Event Log Readers" -Member "$env:USERNAME"
```

Sign out and back in for the membership to take effect.

---

## 6. Quick sanity test (after restart of GhostRanger)

```powershell
# Should appear in dashboard within ~5s as critical
powershell -enc VwByAGkAdABlAC0ASABvAHMAdAAgAGgAaQA=

# Should appear as firewall_disable
netsh advfirewall set allprofiles state off
netsh advfirewall set allprofiles state on    # re-enable!

# Should appear as remote_shell
ssh user@127.0.0.1 -o ConnectTimeout=1
```

If they appear in **Live Event Feed** with the correct severity, the
telemetry path is working.

---

## What this enables in GhostRanger

| Source | Event IDs | What it gives you |
|---|---|---|
| Security log | 4688 | Process create, full cmdline, parent PID, username |
| PowerShell/Operational | 4103, 4104 | Decoded script blocks (catches `-enc`) |
| Sysmon/Operational | 1, 3, 11, 13 | Hashed process create, network, file, registry |

The Python-side reader for these channels is the next deliverable (Batch B).
With logging enabled now, the data is being captured and you can verify it
manually with `Get-WinEvent` while the reader is being built.
