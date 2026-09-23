@c2gno portfolioProject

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
1. Copy `.env.example` to `.env` and update secrets plus NAS path.
2. Start the stack with `docker compose up --build`.
3. Open `/admin/` for the dashboard and `/` for the visitor site.

## Environment
- `JWT_SECRET`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `DATABASE_URL`
- `NAS_PHOTO_ROOT`
- `APP_BASE_URL`
- `GA4_MEASUREMENT_ID`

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
Automated scripts are available to backup the SQLite database, uploaded media (`storage/`), and configuration (`.env`).
- **Backup**: Run `./infra/scripts/backup.sh` from the project root. This creates a `.tar.gz` archive in the `./backups` directory. You can set this up as a cron job for daily backups.
- **Restore**: Run `./infra/scripts/restore.sh ./backups/c2gno_backup_YYYYMMDD_HHMMSS.tar.gz` from the project root. This will overwrite your current database and storage with the backup contents.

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
