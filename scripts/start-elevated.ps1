# GhostRanger elevated launcher.
# Enables Windows audit/logging policies (4688 + cmdline + ScriptBlock) then
# starts the backend with admin rights so EventLogReader can read Security log.
$ErrorActionPreference = 'Continue'
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$python = "python"

Write-Host "[1/4] enabling Process Creation audit (4688)..." -ForegroundColor Cyan
auditpol /set /subcategory:"Process Creation" /success:enable /failure:enable | Out-Host

Write-Host "[2/4] forcing cmdline inclusion in 4688..." -ForegroundColor Cyan
$auditKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit"
if (-not (Test-Path $auditKey)) { New-Item -Path $auditKey -Force | Out-Null }
New-ItemProperty -Path $auditKey -Name "ProcessCreationIncludeCmdLine_Enabled" `
    -Value 1 -PropertyType DWord -Force | Out-Null

Write-Host "[3/4] enabling PowerShell ScriptBlock logging..." -ForegroundColor Cyan
$sbKey = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging"
if (-not (Test-Path $sbKey)) { New-Item -Path $sbKey -Force | Out-Null }
New-ItemProperty -Path $sbKey -Name "EnableScriptBlockLogging" `
    -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $sbKey -Name "EnableScriptBlockInvocationLogging" `
    -Value 1 -PropertyType DWord -Force | Out-Null
gpupdate /force | Out-Null

Write-Host "[4/4] starting GhostRanger backend on http://localhost:8000 ..." -ForegroundColor Green
Set-Location $projectRoot
& $python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
