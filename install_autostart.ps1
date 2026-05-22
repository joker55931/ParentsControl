$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$TaskName = "ParentsControlAgent"

$PythonCommand = Get-Command "pythonw.exe" -ErrorAction SilentlyContinue
if ($null -eq $PythonCommand) {
  $PythonCommand = Get-Command "python.exe" -ErrorAction SilentlyContinue
}
if ($null -eq $PythonCommand) {
  $PyLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
  if ($null -eq $PyLauncher) {
    throw "Python was not found. Install Python 3 from python.org and enable 'Add Python to PATH'."
  }
  $Python = $PyLauncher.Source
  $Command = "-3 -m parents_control_agent"
} else {
  $Python = $PythonCommand.Source
  $Command = "-m parents_control_agent"
}

$Action = New-ScheduledTaskAction -Execute $Python -Argument $Command -WorkingDirectory $ProjectDir
$Trigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet `
  -RestartCount 3 `
  -RestartInterval (New-TimeSpan -Minutes 1) `
  -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries `
  -StartWhenAvailable
$UserId = "$env:USERDOMAIN\$env:USERNAME"
$Principal = New-ScheduledTaskPrincipal -UserId $UserId -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
  -TaskName $TaskName `
  -Action $Action `
  -Trigger $Trigger `
  -Settings $Settings `
  -Principal $Principal `
  -Description "Starts ParentsControl activity agent at user logon." `
  -Force

Write-Host "Installed scheduled task: $TaskName"
Write-Host "Python: $Python $Command"
Start-ScheduledTask -TaskName $TaskName
Write-Host "Agent started."
