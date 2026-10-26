# c2gno Photography Portfolio

## Stack
- `Nginx` for static delivery and reverse proxy
- `FastAPI` for admin/public APIs and dynamic exhibition OG pages
- `SQLite` for initial production-friendly persistence
- `Pure HTML/CSS/JS` for admin and visitor UIs

## Structure
- `backend/` FastAPI app, tests, Dockerfile
- `frontend/admin/` lightweight admin dashboard
- `frontend/visitor/` public archive UI
- `infra/nginx/` reverse proxy and routing config
- `data/sqlite/` mounted SQLite location
- `storage/` local fallback storage mount for originals and derivatives

## Run
1. Copy `.env.example` to `.env`. Set a random `JWT_SECRET`, a unique admin
   password, your public URL, and matching CORS origin. Existing installations
   should keep their current `.env` and database path; do not overwrite them
   with the example. Admin credentials seed a new database and do not change
   an existing administrator's password.
2. Set the `C2GNO_*` host paths and `PUID`/`PGID`. Create the database and storage
   directories and ensure that UID/GID can write to them. The example uses
   `./data/sqlite` and `./storage`; absolute NAS paths are also supported.
3. Run `docker compose config --quiet` to validate configuration, then
   `docker compose up -d --build` when ready to deploy.
4. Forward your HTTPS reverse proxy to Nginx on port 8920. Open `/admin/` for
   the dashboard and `/` for the visitor site. Production login cookies require
   HTTPS. For an isolated HTTP development instance only, use
   `ENVIRONMENT=development` and corresponding local URL/CORS settings.

The example's `DATABASE_URL=sqlite:////app/data/app.db` is a **container** path;
it maps to `app.db` inside `C2GNO_DB_DIR` on the host. Compose fixes the container
media path at `/app/storage`. Preserve the existing database filename/path during
updates to avoid accidentally starting an empty database.

Docker builds include only backend application source and requirements. `.env`,
databases, uploaded media, tests and QA reports are excluded from the build
context. Database and media persist through the Compose mounts; keep backups
before upgrading. Frontend files and Nginx configuration are mounted from the
host, so deploy those files together with the rebuilt backend.

## Environment
- `JWT_SECRET`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `DATABASE_URL`
- `NAS_PHOTO_ROOT`
- `APP_BASE_URL`
- `GA4_MEASUREMENT_ID`

`.env.example` also documents host mounts, UID/GID, proxy trust and optional
Telegram settings. Empty analytics/Telegram values disable those integrations.

## Trusted proxy configuration

Run Uvicorn with `--no-proxy-headers` (already set in Docker) to preserve the
socket peer. Set `TRUSTED_PROXY_CIDRS` to a comma-separated list of the exact
Nginx peer IPs/CIDRs permitted to supply X-Forwarded-For. The empty default
ignores all forwarded headers: users behind Nginx then share its rate limit.
Configure the actual proxy address for per-client limits, and update it if
the address changes. Never trust all addresses or a broad LAN range.

Nginx overwrites X-Forwarded-For with its socket peer and strips
CF-Connecting-IP. For Cloudflare or another upstream proxy, configure Nginx
real-IP handling only for verified proxy source addresses and restrict origin
access. Until configured, users behind that upstream share a rate limit.
Keep the backend port private; do not enable Uvicorn's automatic proxy handling.

## Backup & Restore
The shell helpers use the running Compose backend's configuration, so custom
`DATABASE_URL` and storage mounts match the application. Run the rebuilt stack
before using these commands.
- **Backup**: `./infra/scripts/backup.sh`. Archives are stored in `backups/` next
  to the configured database and are also available in the admin dashboard.
- **Restore**: `./infra/scripts/restore.sh c2gno_backup_TIMESTAMP.tar.gz` for a
  stored backup, or pass a local archive path. Confirm the replacement when
  prompted. The helper restarts the backend after a successful restore to reload
  scheduled jobs. Original data is rolled back if replacement fails.
- Archives contain the database and media. Keep `.env` separately in a secure
  configuration backup; restoration does not overwrite deployment credentials.
- Restore requires no active DB sessions/uploads; a busy system returns 409.
  Retry during a quiet period. A shared file lease prevents new sessions during
  restore, including sessions from other workers using the same database.
- The maintenance lock and SQLite database require a local filesystem supporting
  file locks. Do not remove `.maintenance.lock` while workers are running.
- If a restore is interrupted or rollback also fails, requests return 503 and
  `.restore-recovery-required` beside the database points to preserved recovery
  files. Stop all backend workers before manual recovery; preserve that directory,
  restore a verified database/media pair, then remove the marker and restart.
  Do not clear the marker merely to suppress the error.

## Security resource limits

Visitor logs are sampled per application worker: at most one entry per IP every
5 seconds and 120 entries across all IPs in any 60-second window. Health checks
and rate-limited responses are excluded. Logs expire after 30 days; weekly
reports describe the sampled records, not total traffic. Monitoring notifications
allow at most five pending/running tasks and drop excess notifications.

Image uploads accept JPEG/PNG up to 20 MiB and 50 million pixels. Decoding and
WebP conversion run in a separate process with a 15-second timeout; timed-out
workers are killed and temporary files removed. Each application worker permits
two concurrent image processes; excess jobs fail and can be re-uploaded. These
limits multiply if multiple application workers are configured.

After updating dependencies, install `backend/requirements.txt` in the local
virtual environment, or rebuild and restart the production containers. Apply the
Nginx configuration too so derived media is served through access checks. Existing
public browser/CDN copies from the old 30-day cache policy cannot be recalled by
this change; invalidate any managed CDN cache separately.

## Tests

- Backend regression checks: `.venv/bin/python -m pytest backend/tests -q` after installing `backend/requirements.txt` in the virtual environment. `npm test` invokes the same backend tests through the `pytest` command on your PATH. These tests use temporary databases and storage.
- Test sources and optional QA tools are currently excluded from Git; the commands above require the existing local test directory and are not available from a fresh clone.
- Frontend syntax checks (Node.js required; no npm dependencies): `for file in frontend/admin/*.js frontend/visitor/*.js; do node --check --input-type=module < "$file" || exit; done`.
- Shared country metadata lives in `frontend/visitor/countries.js`; the admin module re-exports it.
- Optional UI smoke tests: install `pytest-playwright` and its Chromium browser
  in your QA environment, start `qa/serve.py`, then set
  `C2GNO_UI_TEST_BASE_URL=http://127.0.0.1:8095` and run
  `.venv/bin/python -m pytest test_ui.py -q`. Set `C2GNO_UI_TEST_EMAIL` and
  `C2GNO_UI_TEST_PASSWORD` to that isolated instance's test credentials for the
  login check. Without a URL the module is skipped; without credentials the
  login check is skipped. Do not use production credentials in test files.
