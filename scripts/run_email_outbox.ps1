$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Create the backend virtual environment with: py -m venv .venv"
}

& ".venv\Scripts\python.exe" scripts\process_email_outbox.py
