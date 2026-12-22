# Registers a Windows task that runs the tracker every day.
# Change the time with:  .\schedule_daily.ps1 -At 18:00
# Remove the task with:  Unregister-ScheduledTask -TaskName OutlierTracker
param([string]$At = "09:00")

$ErrorActionPreference = "Stop"
$python = python -c "import sys; print(sys.executable)"
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"   # runs without opening a window

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "tracker.py" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable: if the computer was off at the set time, run once it is back on.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName OutlierTracker -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Output "Scheduled: the tracker will run every day at $At."
