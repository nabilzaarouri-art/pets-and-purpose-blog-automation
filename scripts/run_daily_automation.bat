@echo off
REM ====================================================================
REM Daily Pet Blog Generator Runner for petsandpurpose.net
REM Runs via Windows Task Scheduler at 10:00 AM daily
REM ====================================================================

set PROJECT_DIR=C:\Users\admin\.gemini\antigravity\scratch\trends_research
set PYTHON_EXE=%PROJECT_DIR%\.venv\Scripts\python.exe

cd /d "%PROJECT_DIR%"

echo [%date% %time%] Running Autonomous Daily Pet Blog Generator... >> "%PROJECT_DIR%\automation_run.log"
"%PYTHON_EXE%" "%PROJECT_DIR%\scripts\autonomous_daily_generator.py" >> "%PROJECT_DIR%\automation_run.log" 2>&1
echo [%date% %time%] Completed with exit code %errorlevel% >> "%PROJECT_DIR%\automation_run.log"
