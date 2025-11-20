#!/bin/bash
# Check database integrity and size

DB_FILE="/Users/nazim/Malaf/db.sqlite3"
BACKUP_DIR="/Users/nazim/Malaf/backups"

echo "=== DATABASE HEALTH CHECK ==="
echo "Checking database: $DB_FILE"
echo ""

# Check if database file exists
if [ ! -f "$DB_FILE" ]; then
    echo "ERROR: Database file not found!"
    exit 1
fi

# Check database integrity
echo "Checking database integrity..."
INTEGRITY_CHECK=$(sqlite3 "$DB_FILE" "PRAGMA integrity_check;")

if [ "$INTEGRITY_CHECK" != "ok" ]; then
    echo "ERROR: Database integrity check failed!"
    echo "Result: $INTEGRITY_CHECK"
    echo ""
    echo "RECOMMENDED ACTION: Restore from latest backup"
    LATEST_BACKUP=$(ls -t "$BACKUP_DIR"/malaf_db_*.sqlite3.gz 2>/dev/null | head -1)
    if [ -n "$LATEST_BACKUP" ]; then
        echo "Latest backup available: $LATEST_BACKUP"
    fi
    exit 1
else
    echo "✓ Database integrity: OK"
fi

# Check database size
DB_SIZE=$(stat -f%z "$DB_FILE")
echo "Database size: ${DB_SIZE} bytes ($(echo "scale=2; $DB_SIZE/1024/1024" | bc) MB)"

if [ $DB_SIZE -lt 1000000 ]; then  # Less than 1MB
    echo "WARNING: Database size is suspiciously small!"
    echo "This might indicate data loss or corruption."
fi

# Check recent backups
echo ""
echo "Recent backups:"
ls -la "$BACKUP_DIR"/malaf_db_*.sqlite3.gz 2>/dev/null | tail -5

echo ""
echo "Health check completed."
