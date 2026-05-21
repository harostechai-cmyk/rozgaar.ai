@echo off
title RozgaarAI — Backend Server
color 0A

echo.
echo  ============================================================
echo    RozgaarAI — Starting Backend Server
echo    Pakistan ka Pehla Agentic Service Platform
echo  ============================================================
echo.

cd /d "%~dp0backend"

echo  [1/3] Checking Python environment...
python --version 2>nul || (echo ERROR: Python not found! && pause && exit /b 1)

echo  [2/3] Starting FastAPI server on port 8000...
echo.
echo  Dashboard : http://localhost:8000/dashboard
echo  API Docs  : http://localhost:8000/docs
echo  Health    : http://localhost:8000/health
echo.
echo  Press CTRL+C to stop the server.
echo  ============================================================
echo.

:: Open dashboard in browser after 3 seconds (background)
start "" cmd /c "timeout /t 3 /nobreak >nul && start http://localhost:8000/dashboard"

:: Start the server
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

pause
