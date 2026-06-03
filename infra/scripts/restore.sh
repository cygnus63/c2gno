#!/bin/bash
set -e

if [ -z "$1" ]; then
    echo "Usage: $0 <backup_archive.tar.gz>"
    echo "Example: $0 ./backups/c2gno_backup_20260602_120000.tar.gz"
    exit 1
fi

BACKUP_ARCHIVE="$1"

if [ ! -f "$BACKUP_ARCHIVE" ]; then
    echo "Error: Backup archive '$BACKUP_ARCHIVE' not found."
    exit 1
fi

# Make sure we're in the project root by checking for docker-compose.yml
if [ ! -f "docker-compose.yml" ]; then
    echo "Error: Please run this script from the project root (where docker-compose.yml is located)."
    exit 1
fi

echo "Warning: This will overwrite your current .env, data/app.db, and storage/ directory."
read -p "Are you sure you want to proceed? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Restore cancelled."
    exit 1
fi

# Extract archive name without .tar.gz
ARCHIVE_BASENAME=$(basename "$BACKUP_ARCHIVE" .tar.gz)
TEMP_EXTRACT_DIR="./temp_restore_$ARCHIVE_BASENAME"

echo "Extracting backup..."
mkdir -p "$TEMP_EXTRACT_DIR"
tar -xzf "$BACKUP_ARCHIVE" -C "$TEMP_EXTRACT_DIR"

# The tar extracts a folder with the ARCHIVE_BASENAME
EXTRACTED_CONTENT="$TEMP_EXTRACT_DIR/$ARCHIVE_BASENAME"

if [ ! -d "$EXTRACTED_CONTENT" ]; then
    echo "Error: Unexpected archive structure. Expected directory $EXTRACTED_CONTENT."
    rm -rf "$TEMP_EXTRACT_DIR"
    exit 1
fi

echo "Restoring files..."

# Restore .env
if [ -f "$EXTRACTED_CONTENT/.env" ]; then
    cp "$EXTRACTED_CONTENT/.env" "./.env"
    echo "Restored .env"
fi

# Restore Database
if [ -f "$EXTRACTED_CONTENT/app.db" ]; then
    mkdir -p "./data"
    cp "$EXTRACTED_CONTENT/app.db" "./data/app.db"
    echo "Restored data/app.db"
fi

# Restore Storage
if [ -d "$EXTRACTED_CONTENT/storage" ]; then
    mkdir -p "./storage"
    # Overwrite existing storage contents with backup contents
    cp -a "$EXTRACTED_CONTENT/storage/." "./storage/"
    echo "Restored storage/ directory"
fi

echo "Cleaning up..."
rm -rf "$TEMP_EXTRACT_DIR"

echo "Restore completed successfully."
echo "You may need to restart your docker containers (e.g., docker compose restart) to apply changes."
