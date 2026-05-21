@echo off
title RozgaarAI — Seed Demo Data
color 0B

echo.
echo  ============================================================
echo    RozgaarAI — Seeding Demo Bookings
echo    (Make sure backend is running first via run.bat)
echo  ============================================================
echo.

cd /d "%~dp0"
python seed_demo.py

echo.
pause
