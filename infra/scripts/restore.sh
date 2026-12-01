#!/bin/bash
set -euo pipefail
if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <stored-backup-filename-or-local-archive.tar.gz>" >&2
    exit 1
fi
archive="$1"
# Resolve local paths before changing to the project root.
if [ -f "$archive" ]; then
    archive="$(cd "$(dirname "$archive")" && pwd)/$(basename "$archive")"
fi
cd "$(dirname "$0")/../.."
echo "This replaces the configured database and media with the backup."
read -r -p "Continue? (y/N) " answer
case "$answer" in y|Y) ;; *) echo "Restore cancelled."; exit 1;; esac
if [ -f "$archive" ]; then
    docker compose exec -T backend python -m backend.app.backup_cli restore --stdin < "$archive"
else
    docker compose exec -T backend python -m backend.app.backup_cli restore "$archive"
fi
# Reload scheduler configuration after an external CLI restore.
docker compose restart backend
