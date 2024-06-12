"""
Management command to synchronize PS records to PS2 records.
This ensures that every PS record has a corresponding PS2 record.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS, PS2
from core.signals import sync_all_ps_to_ps2
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Synchronize PS records to PS2 records (create missing, optionally delete extras). Logs all changes.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force synchronization even if PS2 records already exist',
        )
        parser.add_argument(
            '--delete-extras',
            action='store_true',
            help='Delete PS2 records that have no corresponding PS record',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        force = options['force']
        delete_extras = options['delete_extras']
        
        self.stdout.write(
            self.style.SUCCESS('Starting PS to PS2 synchronization...')
        )
        
        try:
            # Snapshot names for fast set operations
            ps_names = set(PS.objects.values_list('name', flat=True))
            ps2_names = set(PS2.objects.values_list('name', flat=True))
            missing_in_ps2 = sorted(ps_names - ps2_names)
            extra_in_ps2 = sorted(ps2_names - ps_names)
            
            self.stdout.write(f"Found {len(ps_names)} PS records, {len(ps2_names)} PS2 records")
            
            if dry_run:
                self.stdout.write("DRY RUN MODE - No changes will be made")
                
                # Report planned actions
                if missing_in_ps2:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Would create {len(missing_in_ps2)} PS2 records for: {', '.join(missing_in_ps2[:10])}"
                            + (f" and {len(missing_in_ps2) - 10} more..." if len(missing_in_ps2) > 10 else "")
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.SUCCESS("All PS records already have corresponding PS2 records")
                    )
                if delete_extras:
                    if extra_in_ps2:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Would delete {len(extra_in_ps2)} PS2 records with no PS: {', '.join(extra_in_ps2[:10])}"
                                + (f" and {len(extra_in_ps2) - 10} more..." if len(extra_in_ps2) > 10 else "")
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.SUCCESS("No extra PS2 records found")
                        )
                    
            else:
                # Perform actual synchronization
                created_count = 0
                deleted_count = 0
                with transaction.atomic():
                    # Create missing PS2s
                    targets = ps_names if force else set(missing_in_ps2)
                    for name in sorted(targets):
                        ps2_record, created = PS2.objects.get_or_create(
                            name=name,
                            defaults={'editions': '', 'commentaries': ''}
                        )
                        if created:
                            created_count += 1
                            self.stdout.write(f"[CREATE] PS2 for PS: {name}")
                    # Optionally delete extras
                    if delete_extras and extra_in_ps2:
                        for name in extra_in_ps2:
                            PS2.objects.filter(name=name).delete()
                            deleted_count += 1
                            self.stdout.write(f"[DELETE] PS2 without PS: {name}")
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Synchronization completed: created {created_count}, deleted {deleted_count}"
                    )
                )
                        
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error during synchronization: {str(e)}")
            )
            logger.error(f"PS to PS2 sync command failed: {str(e)}")
            raise
