# Event Hub Operations Runbook

> Manual steps required by the project owner (cannot be completed safely from local code alone).

## 1. Daily Off-Host Backups & Test Restore
This repository does not control your production database host settings.

1. **Enable automated daily backups** in your PostgreSQL host dashboard (Render Postgres / Neon / Supabase) with at least 7–30 days retention.
2. **Off-host copy (recommended for free tiers):** run a scheduled job (e.g. GitHub Actions secret or local cron) using `pg_dump --format=custom "$DATABASE_URL" > eventhub-$(date +%F).dump` and upload the encrypted dump to separate storage (S3 / R2 / Google Drive).
3. **Prove restore works (do once per quarter):**
   ```bash
   # Create a disposable local/staging test DB — NEVER your live DB
   createdb eventhub_restore_test
   pg_restore --no-owner --dbname=eventhub_restore_test eventhub-YYYY-MM-DD.dump
   psql eventhub_restore_test -c "SELECT COUNT(*) FROM users; SELECT COUNT(*) FROM events;"
   dropdb eventhub_restore_test
   ```

## 2. Health Check & Deploy Rollbacks
- [render.yaml](../render.yaml) now sets `healthCheckPath: /health` and Gunicorn `--timeout 30 --graceful-timeout 15`.
- `/health` runs `SELECT 1` against Postgres and returns HTTP `503` if the DB is unreachable so Render refuses to route traffic to a broken deploy.
- **Manual step:** In Render Dashboard → Service → Settings, confirm **Auto-Deploy** is enabled on your release branch and use **Events → Rollback to this deploy** if a release fails after deploy. (Automatic rollback workflows require Render API credentials or a paid plan.)

## 3. Latency & Alerts
- Every response logs a single JSON line with `request_id` and `duration_ms` (secrets/emails/OTPs/IPs redacted).
- `GET /api/platform-admin/metrics` (Platform Admin only) reports rolling 5-minute `p50Ms`, `p95Ms`, `maxMs`, and active alerts (`P95_ALERT_THRESHOLD_MS`, default `500` ms).
- When a route exceeds the threshold for 5+ requests in 5 minutes, a structured `p95_latency_alert` WARNING log is emitted.
- **OpenTelemetry (skipped — requires new packages & exporter):** to trace DB queries and Gemini/Firebase calls end-to-end, install `opentelemetry-sdk`, `opentelemetry-instrumentation-flask`, and `opentelemetry-instrumentation-sqlalchemy` and point the OTLP exporter at Grafana Cloud / Honeycomb / Sentry.

## 4. Risky Scripts (DO NOT RUN ON LIVE DATA)
The following scripts exist in the repo and were **left untouched** (not deleted, not run):
- `backend/scripts/production_cleanup.py` — permanently deletes all non-admin users (including from Firebase Auth) and wipes all tables.
- `backend/scripts/wipe_and_reset.py` — deletes all non-admin users (including from Firebase Auth), wipes every table, and deletes all files inside `backend/uploads/`.
- `POST /api/platform-admin/nuke-test-data` — admin endpoint that wipes all tables except the platform admin email.
