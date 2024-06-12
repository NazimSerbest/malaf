from django.core.management.base import BaseCommand
from django.db import connection
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Apply SQLite performance optimizations'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without applying changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be applied'))
        
        optimizations = [
            ("journal_mode=WAL", "Enable Write-Ahead Logging for better concurrency"),
            ("synchronous=NORMAL", "Set synchronous mode for better write performance"),
            ("cache_size=-2000", "Set cache size to 2MB"),
            ("temp_store=MEMORY", "Store temporary tables in memory"),
            ("mmap_size=268435456", "Set memory-mapped I/O to 256MB"),
        ]
        
        try:
            with connection.cursor() as cursor:
                for pragma, description in optimizations:
                    if dry_run:
                        self.stdout.write(f"Would apply: PRAGMA {pragma} - {description}")
                    else:
                        cursor.execute(f"PRAGMA {pragma};")
                        result = cursor.fetchone()
                        self.stdout.write(
                            self.style.SUCCESS(f"✓ Applied: PRAGMA {pragma} - {description}")
                        )
                
                if not dry_run:
                    # Optimize query planner
                    cursor.execute("PRAGMA optimize;")
                    self.stdout.write(self.style.SUCCESS("✓ Query planner optimized"))
                    
                    # Analyze tables
                    cursor.execute("ANALYZE;")
                    self.stdout.write(self.style.SUCCESS("✓ Tables analyzed for query optimization"))
                    
                    self.stdout.write(
                        self.style.SUCCESS("\n✅ SQLite optimizations applied successfully!")
                    )
                else:
                    self.stdout.write("Would also run: PRAGMA optimize; and ANALYZE;")
                    
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Error applying optimizations: {e}")
            )
            logger.error(f"SQLite optimization failed: {e}")
            raise
