@echo off
setlocal
cd /d "%~dp0"

echo ========================================================
echo         Laya Web Scraper Tool Launcher
echo ========================================================

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found! Please run setup first.
    pause
    exit /b 1
)

echo Activating environment and running scraper...
.venv\Scripts\python.exe main.py %*

pause
