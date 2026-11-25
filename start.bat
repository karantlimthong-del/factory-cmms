@echo off
chcp 65001 >nul
title Industrial CMMS Server
echo ========================================================
echo   FactoryCore CMMS - Industrial Maintenance Management
echo ========================================================
echo.
if exist ".venv\Scripts\python.exe" (
    echo Starting CMMS server at http://127.0.0.1:8000 ...
    start "" http://127.0.0.1:8000
    .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
) else (
    echo Virtual environment not found. Running with system Python...
    start "" http://127.0.0.1:8000
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
)
pause
