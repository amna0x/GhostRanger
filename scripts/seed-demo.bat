@echo off
REM Pre-seed dashboard with demo events so judges see populated UI from second 0.
REM Run AFTER start.bat (backend must be up).

echo Seeding 15 normal events...
curl -s -X POST "http://localhost:8000/api/simulate?count=15&anomaly=false" >nul

echo Seeding 3 anomaly events...
curl -s -X POST "http://localhost:8000/api/simulate?count=3&anomaly=true" >nul

echo Done. Dashboard should now show 3 users with mixed statuses.
