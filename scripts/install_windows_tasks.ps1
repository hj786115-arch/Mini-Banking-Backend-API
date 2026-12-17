param(
    [Parameter(Mandatory = $true)]
    [string]$PythonExecutable
)

$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$workerScript = Join-Path $projectRoot "scripts\process_email_outbox.py"
$action = New-ScheduledTaskAction `
    -Execute $PythonExecutable `
    -Argument $workerScript `
    -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration ([TimeSpan]::MaxValue)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable

Register-ScheduledTask `
    -TaskName "ORVIAN-Bank-Email-Outbox" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Processes queued ORVIAN BANK OTP emails" `
    -Force
