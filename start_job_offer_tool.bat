@echo off
setlocal
cd /d "%~dp0"

if not exist "cli.py" (
    echo Could not find cli.py.
    echo Move this file into the job-offer-evaluation-tool project folder,
    echo next to cli.py, then double-click it again.
    pause
    exit /b 1
)

start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000'"
python cli.py --web

if errorlevel 1 pause
endlocal
