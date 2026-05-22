@echo off
setlocal

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Unregister-ScheduledTask -TaskName 'ParentsControlAgent' -Confirm:$false"
pause
