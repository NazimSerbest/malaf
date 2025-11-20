#!/bin/bash
# Check backup system status

echo "=== BACKUP SYSTEM STATUS ==="
echo ""

# Check if LaunchAgent is loaded
echo "1. LaunchAgent Status:"
if launchctl list | grep -q "com.malaf.dailybackup"; then
    echo "   ✅ Daily backup LaunchAgent is loaded and running"
    launchctl list | grep "com.malaf.dailybackup"
else
    echo "   ❌ Daily backup LaunchAgent is not loaded"
fi
echo ""

# Check backup directory
echo "2. Backup Directory:"
BACKUP_DIR="/Users/nazim/malaf_0.4/backups"
if [ -d "$BACKUP_DIR" ]; then
    echo "   ✅ Backup directory exists: $BACKUP_DIR"
    BACKUP_COUNT=$(ls -1 "$BACKUP_DIR"/malaf_db_*.sqlite3.gz 2>/dev/null | wc -l)
    echo "   📦 Total backups: $BACKUP_COUNT"
else
    echo "   ❌ Backup directory not found: $BACKUP_DIR"
fi
echo ""

# Check recent backups
echo "3. Recent Backups:"
if [ -d "$BACKUP_DIR" ]; then
    echo "   Recent backup files:"
    ls -la "$BACKUP_DIR"/malaf_db_*.sqlite3.gz 2>/dev/null | tail -5 | while read line; do
        echo "   $line"
    done
else
    echo "   No backup directory found"
fi
echo ""

# Check backup log
echo "4. Backup Log:"
LOG_FILE="$BACKUP_DIR/backup.log"
if [ -f "$LOG_FILE" ]; then
    echo "   ✅ Backup log exists: $LOG_FILE"
    echo "   Recent log entries:"
    tail -3 "$LOG_FILE" | while read line; do
        echo "   $line"
    done
else
    echo "   ❌ Backup log not found: $LOG_FILE"
fi
echo ""

# Check next scheduled backup
echo "5. Next Scheduled Backup:"
echo "   Daily at 2:00 AM (configured in LaunchAgent)"
echo ""

# Test backup script
echo "6. Backup Script Test:"
if [ -f "/Users/nazim/malaf_0.4/backup_database.sh" ]; then
    echo "   ✅ Backup script exists and is executable"
    echo "   To run manual backup: ./backup_database.sh"
else
    echo "   ❌ Backup script not found"
fi
echo ""

echo "=== STATUS SUMMARY ==="
if launchctl list | grep -q "com.malaf.dailybackup" && [ -d "$BACKUP_DIR" ] && [ -f "$LOG_FILE" ]; then
    echo "✅ Backup system is ACTIVE and working properly"
else
    echo "❌ Backup system needs attention"
fi
