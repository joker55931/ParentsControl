@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m parents_control_agent
) else (
  python -m parents_control_agent
)

pause
