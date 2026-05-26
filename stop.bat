@echo off
REM Root shim — kills backend (8000) and Vite (5175/5173) listeners.
call "%~dp0scripts\stop.bat" %*
