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

## Backup & Restore
Automated scripts are available to backup the SQLite database, uploaded media (`storage/`), and configuration (`.env`).
- **Backup**: Run `./infra/scripts/backup.sh` from the project root. This creates a `.tar.gz` archive in the `./backups` directory. You can set this up as a cron job for daily backups.
- **Restore**: Run `./infra/scripts/restore.sh ./backups/c2gno_backup_YYYYMMDD_HHMMSS.tar.gz` from the project root. This will overwrite your current database and storage with the backup contents.
