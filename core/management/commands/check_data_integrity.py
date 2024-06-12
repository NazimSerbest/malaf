"""
Management command to check and repair PS/PS2 data integrity
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.services.import_safety_service import ImportSafetyService
from core.models import PS, PS2


class Command(BaseCommand):
    help = 'Check and repair PS/PS2 data integrity'

    def add_arguments(self, parser):
        parser.add_argument(
            '--check-only',
            action='store_true',
            help='Only check integrity, do not repair'
        )
        parser.add_argument(
            '--repair',
            action='store_true',
            help='Repair data integrity issues'
        )
        parser.add_argument(
            '--cleanup-duplicates',
            action='store_true',
            help='Clean up duplicate PS2 records'
        )
        parser.add_argument(
            '--cleanup-orphaned',
            action='store_true',
            help='Clean up orphaned PS2 records'
        )
        parser.add_argument(
            '--create-missing',
            action='store_true',
            help='Create missing PS2 records'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Verbose output'
        )

    def handle(self, *args, **options):
        safety_service = ImportSafetyService()
        
        # Check current integrity status
        self.stdout.write("Checking PS/PS2 data integrity...")
        integrity_status = safety_service.validate_ps_ps2_integrity()
        
        if integrity_status.get('error'):
            raise CommandError(f"Error checking integrity: {integrity_status['error']}")
        
        # Display current status
        self._display_integrity_status(integrity_status, options['verbose'])
        
        # If check-only, exit here
        if options['check_only']:
            if integrity_status['is_valid']:
                self.stdout.write(
                    self.style.SUCCESS("✓ Data integrity is valid")
                )
            else:
                self.stdout.write(
                    self.style.ERROR("✗ Data integrity issues found")
                )
            return
        
        # Perform repairs if requested
        if not integrity_status['is_valid']:
            if options['repair'] or any([
                options['cleanup_duplicates'],
                options['cleanup_orphaned'],
                options['create_missing']
            ]):
                self._perform_repairs(safety_service, options)
            else:
                self.stdout.write(
                    self.style.WARNING(
                        "Data integrity issues found. Use --repair to fix them."
                    )
                )

    def _display_integrity_status(self, status, verbose=False):
        """Display the current integrity status"""
        self.stdout.write(f"PS records: {status['ps_count']}")
        self.stdout.write(f"PS2 records: {status['ps2_count']}")
        self.stdout.write(f"Duplicate PS2 records: {status['duplicate_count']}")
        self.stdout.write(f"Orphaned PS2 records: {status['orphaned_ps2_count']}")
        self.stdout.write(f"PS records without PS2: {status['ps_without_ps2_count']}")
        
        if status['errors']:
            self.stdout.write("\nIssues found:")
            for error in status['errors']:
                self.stdout.write(f"  - {error}")
        
        if verbose and status['duplicate_count'] > 0:
            self.stdout.write("\nDuplicate PS2 records:")
            from django.db.models import Count
            duplicates = PS2.objects.values('name').annotate(
                count=Count('name')
            ).filter(count__gt=1)
            for dup in duplicates[:10]:  # Show first 10
                self.stdout.write(f"  - {dup['name']} ({dup['count']} copies)")
            if duplicates.count() > 10:
                self.stdout.write(f"  ... and {duplicates.count() - 10} more")

    def _perform_repairs(self, safety_service, options):
        """Perform the requested repairs"""
        self.stdout.write("\nPerforming repairs...")
        
        if options['repair']:
            # Full repair
            self.stdout.write("Performing full integrity repair...")
            result = safety_service.full_integrity_repair()
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS("✓ Full repair completed successfully")
                )
                self._display_repair_results(result['results'])
            else:
                raise CommandError(f"Repair failed: {result['error']}")
        
        else:
            # Individual repairs
            if options['cleanup_duplicates']:
                self.stdout.write("Cleaning up duplicate PS2 records...")
                result = safety_service.cleanup_duplicates()
                if result['success']:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"✓ Cleaned up {result['deleted_count']} duplicate records"
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(f"✗ Cleanup failed: {result['error']}")
                    )
            
            if options['cleanup_orphaned']:
                self.stdout.write("Cleaning up orphaned PS2 records...")
                result = safety_service.cleanup_orphaned_ps2()
                if result['success']:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"✓ Cleaned up {result['deleted_count']} orphaned records"
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(f"✗ Cleanup failed: {result['error']}")
                    )
            
            if options['create_missing']:
                self.stdout.write("Creating missing PS2 records...")
                result = safety_service.create_missing_ps2_records()
                if result['success']:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"✓ Created {result['created_count']} missing PS2 records"
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(f"✗ Creation failed: {result['error']}")
                    )
        
        # Final validation
        self.stdout.write("\nFinal validation...")
        final_status = safety_service.validate_ps_ps2_integrity()
        if final_status['is_valid']:
            self.stdout.write(
                self.style.SUCCESS("✓ Data integrity is now valid")
            )
        else:
            self.stdout.write(
                self.style.ERROR("✗ Data integrity issues remain")
            )

    def _display_repair_results(self, results):
        """Display the results of repair operations"""
        for operation, result in results.items():
            if operation == 'final_validation':
                continue
            
            if result['success']:
                if 'deleted_count' in result:
                    self.stdout.write(f"  {operation}: {result['deleted_count']} records processed")
                elif 'created_count' in result:
                    self.stdout.write(f"  {operation}: {result['created_count']} records created")
            else:
                self.stdout.write(f"  {operation}: Failed - {result['error']}")

