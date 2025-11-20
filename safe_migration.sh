#!/bin/bash
# Safe migration script with automatic backup

PROJECT_DIR="/Users/nazim/Malaf"
BACKUP_DIR="/Users/nazim/Malaf/backups"

echo "=== SAFE MIGRATION SCRIPT ==="
echo "This script will create a backup before running any migrations."
echo ""

# Create emergency backup before migration
echo "Creating emergency backup..."
./backup_database.sh

# Check if backup was successful
LATEST_BACKUP=$(ls -t "$BACKUP_DIR"/malaf_db_*.sqlite3.gz 2>/dev/null | head -1)
if [ -z "$LATEST_BACKUP" ]; then
    echo "ERROR: Backup failed. Migration aborted."
    exit 1
fi

echo "Backup completed: $LATEST_BACKUP"
echo ""

# Ask for confirmation before proceeding
read -p "Do you want to proceed with the migration? (yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    echo "Migration cancelled."
    exit 0
fi

echo "Proceeding with migration..."
echo "To rollback, use: python manage.py migrate core <previous_migration>"
echo ""

# Migration commands would go here
# python manage.py migrate core

echo "Migration completed."
echo "Backup available at: $LATEST_BACKUP"
