#!/bin/bash
set -e

# Configuration
# Run this script from the project root directory
BACKUP_DIR="./backups"
DATA_DIR="./data"
STORAGE_DIR="./storage"
DB_FILE="$DATA_DIR/app.db"
ENV_FILE=".env"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_NAME="c2gno_backup_$TIMESTAMP"
BACKUP_PATH="$BACKUP_DIR/$BACKUP_NAME"
KEEP_DAYS=30

echo "Starting backup process..."

# Create backup directories
mkdir -p "$BACKUP_DIR"
mkdir -p "$BACKUP_PATH"

# 1. Backup Environment File
if [ -f "$ENV_FILE" ]; then
    cp "$ENV_FILE" "$BACKUP_PATH/"
    echo "Backed up .env file."
else
    echo "Warning: $ENV_FILE not found."
fi

# 2. Backup SQLite Database safely
if [ -f "$DB_FILE" ]; then
    # Check if sqlite3 is installed
    if command -v sqlite3 &> /dev/null; then
        sqlite3 "$DB_FILE" ".backup '$BACKUP_PATH/app.db'"
        echo "Backed up SQLite database safely using sqlite3 CLI."
    else
        # Fallback to simple copy if sqlite3 is not available
        echo "Warning: sqlite3 CLI not found. Falling back to simple file copy, which might be unsafe if the database is currently being written to."
        cp "$DB_FILE" "$BACKUP_PATH/"
    fi
else
    echo "Warning: Database file $DB_FILE not found."
fi

# 3. Backup Storage Directory
if [ -d "$STORAGE_DIR" ]; then
    cp -R "$STORAGE_DIR" "$BACKUP_PATH/storage"
    echo "Backed up storage directory."
else
    echo "Warning: Storage directory $STORAGE_DIR not found."
fi

# 4. Create Archive and Cleanup Temp Dir
echo "Creating archive..."
cd "$BACKUP_DIR"
tar -czf "${BACKUP_NAME}.tar.gz" "$BACKUP_NAME"
rm -rf "$BACKUP_NAME"
cd ..

echo "Backup completed successfully: $BACKUP_DIR/${BACKUP_NAME}.tar.gz"

# 5. Clean up old backups
echo "Cleaning up backups older than $KEEP_DAYS days..."
# Use find to remove files older than KEEP_DAYS. Note: syntax may vary slightly between Mac and Linux.
find "$BACKUP_DIR" -name "c2gno_backup_*.tar.gz" -type f -mtime +$KEEP_DAYS -exec rm {} \;

echo "Backup script finished."
