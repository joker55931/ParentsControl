@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m parents_control_agent.configure
) else (
  python -m parents_control_agent.configure
)

if errorlevel 1 (
  echo Setup failed.
  pause
  exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_autostart.ps1"
pause
