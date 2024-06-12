#!/bin/bash
# Improved daily database backup script for Malaf 0.4
# Supports both full database backups and selective table backups

# Configuration
PROJECT_DIR="/Users/nazim/malaf_0.4"
BACKUP_DIR="/Users/nazim/malaf_0.4/backups"
DB_FILE="db.sqlite3"
RETENTION_DAYS=7

# Backup configuration - daily full backups

# Logging function
log_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S'): $1" | tee -a "$BACKUP_DIR/backup.log"
}

# Error handling
handle_error() {
    log_message "ERROR: $1"
    exit 1
}

# Check if project directory exists
if [ ! -d "$PROJECT_DIR" ]; then
    handle_error "Project directory not found: $PROJECT_DIR"
fi

# Check if database file exists
if [ ! -f "$PROJECT_DIR/$DB_FILE" ]; then
    handle_error "Database file not found: $PROJECT_DIR/$DB_FILE"
fi

# Create backup directory if it doesn't exist
mkdir -p "$BACKUP_DIR" || handle_error "Failed to create backup directory: $BACKUP_DIR"

# Check available disk space
DB_SIZE=$(stat -f%z "$PROJECT_DIR/$DB_FILE" 2>/dev/null || stat -c%s "$PROJECT_DIR/$DB_FILE" 2>/dev/null)
if [ -z "$DB_SIZE" ]; then
    handle_error "Failed to get database file size"
fi

# Check if we have at least 2x the database size available
AVAILABLE_SPACE=$(df "$BACKUP_DIR" | awk 'NR==2 {print $4 * 1024}')
if [ "$AVAILABLE_SPACE" -lt $((DB_SIZE * 2)) ]; then
    handle_error "Insufficient disk space. Required: $((DB_SIZE * 2)) bytes, Available: $AVAILABLE_SPACE bytes"
fi

# Generate timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Navigate to project directory
cd "$PROJECT_DIR" || handle_error "Failed to change to project directory"

# Daily full database backup
BACKUP_TYPE="full"
BACKUP_FILE="$BACKUP_DIR/malaf_db_$TIMESTAMP.sqlite3"
log_message "Starting FULL database backup (daily)..."

# Create backup using SQLite's built-in backup command
if ! sqlite3 "$DB_FILE" ".backup '$BACKUP_FILE'"; then
    handle_error "SQLite backup command failed"
fi

# Verify backup was created
if [ ! -f "$BACKUP_FILE" ]; then
    handle_error "Backup file was not created"
fi

# Check backup file size
BACKUP_SIZE=$(stat -f%z "$BACKUP_FILE" 2>/dev/null || stat -c%s "$BACKUP_FILE" 2>/dev/null)
if [ "$BACKUP_SIZE" -eq 0 ]; then
    rm -f "$BACKUP_FILE"
    handle_error "Backup file is empty"
fi

# Create compressed backup
if ! gzip "$BACKUP_FILE"; then
    handle_error "Failed to compress backup file"
fi

# Verify compressed backup
if [ ! -f "$BACKUP_FILE.gz" ]; then
    handle_error "Compressed backup file was not created"
fi

# Remove old backups (keep last 7 days)
OLD_BACKUPS=$(find "$BACKUP_DIR" -name "malaf_db_*.sqlite3.gz" -mtime +$RETENTION_DAYS 2>/dev/null | wc -l)
if [ "$OLD_BACKUPS" -gt 0 ]; then
    find "$BACKUP_DIR" -name "malaf_db_*.sqlite3.gz" -mtime +$RETENTION_DAYS -delete
    log_message "Removed $OLD_BACKUPS old backup(s) (older than $RETENTION_DAYS days)"
fi

# Log backup completion
FINAL_SIZE=$(stat -f%z "$BACKUP_FILE.gz" 2>/dev/null || stat -c%s "$BACKUP_FILE.gz" 2>/dev/null)
log_message "Database backup completed successfully: $BACKUP_FILE.gz (Type: $BACKUP_TYPE, Original: $DB_SIZE bytes, Compressed: $FINAL_SIZE bytes)"

exit 0
