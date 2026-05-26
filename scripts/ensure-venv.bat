@echo off
REM Self-healing venv bootstrap. Makes the backend portable across PCs the
REM same way `npm run dev` is for the frontend. A venv is NOT portable: its
REM Scripts\python.exe and pyvenv.cfg "home=" point at the absolute Python
REM path of whatever machine created it. Copying the repo to another PC
REM (different user, no Python at that path) breaks .venv\Scripts\python.exe.
REM
REM Strategy: probe the existing venv. If its python runs, reuse it.
REM Otherwise delete the stale venv and rebuild from a local interpreter
REM (python on PATH, falling back to the py launcher), then install deps.
REM
REM Flat structure, no && / nested parens (cmd.exe parser is fragile there).

setlocal EnableExtensions
cd /d "%~dp0.."

set "VENV_PY=.venv\Scripts\python.exe"

if not exist "%VENV_PY%" goto build

"%VENV_PY%" --version >nul 2>&1
if errorlevel 1 goto stale
echo [ensure-venv] Existing .venv OK.
goto deps

:stale
echo [ensure-venv] .venv is stale (built on another PC) - rebuilding.
rmdir /s /q ".venv"

:build
set "HOST_PY="
python --version >nul 2>&1
if not errorlevel 1 set "HOST_PY=python"
if defined HOST_PY goto create
py -3 --version >nul 2>&1
if not errorlevel 1 set "HOST_PY=py -3"
if defined HOST_PY goto create
echo [ensure-venv] ERROR: no Python found on PATH. Install Python 3 and re-run.
exit /b 1

:create
echo [ensure-venv] Creating .venv with: %HOST_PY%
%HOST_PY% -m venv .venv
if errorlevel 1 goto venvfail

:deps
echo [ensure-venv] Installing dependencies...
"%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto depfail
echo [ensure-venv] Backend environment ready.
exit /b 0

:venvfail
echo [ensure-venv] ERROR: venv creation failed.
exit /b 1

:depfail
echo [ensure-venv] ERROR: dependency install failed.
exit /b 1
