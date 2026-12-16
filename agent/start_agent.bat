@echo off
setlocal
cd /d "%~dp0"

if not defined PORT set "PORT=8001"

if not exist ".venv\Scripts\python.exe" (
    echo Creating agent virtual environment...
    python -m venv .venv
)

echo Installing agent dependencies...
".venv\Scripts\pip.exe" install -q -r requirements.txt

echo.
echo Starting Resource Monitor Agent on 0.0.0.0:%PORT%
echo Use this machine's LAN IP (ipconfig) + port %PORT% in the Central Dashboard.
echo.
".venv\Scripts\uvicorn.exe" main:app --host 0.0.0.0 --port %PORT%
