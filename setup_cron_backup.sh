#!/bin/bash
# Setup script for cron backup job

echo "Setting up daily backup cron job..."
echo "This will run the backup script daily at 2:00 AM"

# Add the cron job
(crontab -l 2>/dev/null; echo "0 2 * * * /Users/nazim/Malaf/backup_database.sh") | crontab -

echo "Cron job added successfully!"
echo "To verify, run: crontab -l"
echo ""
echo "To remove the cron job later, run: crontab -e"
