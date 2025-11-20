"""
Create a database backup using the BackupService.
"""
from django.core.management.base import BaseCommand, CommandError
from core.services.backup_service import BackupService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Create a manual database backup'

    def add_arguments(self, parser):
        parser.add_argument(
            '--backup-dir',
            default='backups',
            help='Directory to store backup (default: backups)',
        )

    def handle(self, *args, **options):
        backup_dir = options['backup_dir']

        self.stdout.write(f"Creating database backup in directory: {backup_dir}")

        try:
            backup_service = BackupService(backup_dir=backup_dir)
            backup_path = backup_service.create_manual_backup()

            self.stdout.write(
                self.style.SUCCESS(f"Backup created successfully: {backup_path}")
            )

        except Exception as e:
            raise CommandError(f"Backup failed: {e}")
