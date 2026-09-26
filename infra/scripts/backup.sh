#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
# Resolve DB/storage paths in the running container, including .env overrides.
docker compose exec -T backend python -m backend.app.backup_cli backup
