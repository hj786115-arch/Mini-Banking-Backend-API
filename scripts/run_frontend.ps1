$ErrorActionPreference = "Stop"

Set-Location (Resolve-Path (Join-Path $PSScriptRoot "..\frontend"))
npm run dev -- --host 0.0.0.0 --port 5173
