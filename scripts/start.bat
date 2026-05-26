@echo off
REM GhostUser - launches backend (elevated) + frontend in two new terminal windows.
REM Backend: http://localhost:8000  |  Auto-docs: http://localhost:8000/docs
REM Frontend: http://localhost:5175

echo Starting GhostUser stack...
echo.

REM Reap any prior backend bound to :8000 so a re-run of start.bat doesn't
REM stack multiple python listeners (which leaves the SOC API unresponsive).
REM Runs elevated via PowerShell so it can kill admin-owned processes.
powershell -NoProfile -Command "Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-Command','Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }' -Verb RunAs -WindowStyle Hidden -Wait"
timeout /t 1 /nobreak >nul

REM Backend launches elevated so `net user X /active:no` etc. work without
REM "System error 5 / Access denied". UAC prompt fires once on the backend
REM window; the frontend window stays unelevated.
 powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/k','cd /d \"%~dp0..\" && title GhostUser Backend (FastAPI - admin) && call \"%~dp0ensure-venv.bat\" && .\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000 --reload --reload-dir backend' -Verb RunAs"
timeout /t 2 /nobreak >nul
start "GhostUser Frontend (Vite)" cmd /k "cd /d %~dp0..\frontend && npm run dev"
timeout /t 4 /nobreak >nul

echo.
echo Backend:  http://localhost:8000
echo Docs:     http://localhost:8000/docs
echo Frontend: http://localhost:5175
echo.
echo Opening dashboard in default browser...
start http://localhost:5175
