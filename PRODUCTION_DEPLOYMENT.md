# ORVIAN BANK production deployment

## Native Windows deployment

1. Create `.venv` and install `requirements.txt`.
2. Copy `.env.example` to `.env`; provide real staging/production secrets.
3. Set `ENVIRONMENT=production`, use HTTPS for `FRONTEND_URL`, and configure SMTP plus Sentry.
4. Run `scripts/run_backend.ps1` under a Windows service or process manager.
5. Run `scripts/run_frontend.ps1` after configuring `VITE_API_URL`, or deploy `frontend/dist` behind a reverse proxy.
6. Configure TLS at IIS/nginx/Caddy/hosting platform; do not expose HTTP to clients.

## Email worker

Run `scripts/run_email_outbox.ps1` every five minutes under Windows Task Scheduler.

Use the absolute backend virtual-environment Python path:

```powershell
.\scripts\install_windows_tasks.ps1 `
  -PythonExecutable "D:\Banking-API\.venv\Scripts\python.exe"
```

## PostgreSQL backup and restore

```powershell
.\scripts\backup_postgres.ps1 `
  -DatabaseUrl "postgresql://..." `
  -OutputDirectory "D:\Backups\ORVIAN"

.\scripts\restore_postgres.ps1 `
  -DatabaseUrl "postgresql://..." `
  -BackupFile "D:\Backups\ORVIAN\orvian-20261217-120000.dump"
```

Before restore, stop application traffic and take a fresh backup.
Restore only into an approved staging or disaster-recovery database.

## External work

Staging/live migration, HTTPS certificates, real payment networks, and regulatory/KYC integrations require credentials or approvals outside this repository.
