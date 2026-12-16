@echo off
setlocal
cd /d "%~dp0"

if not exist "cli.py" (
    echo Could not find cli.py.
    echo Keep this file in the job-offer-evaluation-tool project folder, next to cli.py.
    pause
    exit /b 1
)

set JOB_OFFER_HOST=0.0.0.0
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000'"
python cli.py --web

if errorlevel 1 pause
endlocal
