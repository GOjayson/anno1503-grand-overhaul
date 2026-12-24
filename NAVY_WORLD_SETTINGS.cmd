@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -B -m anno1503_overhaul.navy_world_launch start
if errorlevel 1 (
    pause
    exit /b 1
)
