@echo off
REM Kill everything bound to the backend port (8000) and Vite dev port (5175).
REM Runs elevated so admin-owned uvicorn processes can be reaped. UAC fires once.

echo Stopping GhostUser stack...
powershell -NoProfile -Command "Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-Command','Get-NetTCPConnection -LocalPort 8000,5175,5173 -ErrorAction SilentlyContinue | ForEach-Object { try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } catch {} }; Write-Host \"Stopped.\"; Start-Sleep -Seconds 1' -Verb RunAs -Wait"
echo Done.
