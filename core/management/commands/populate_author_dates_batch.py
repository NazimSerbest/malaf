"""
Batch populate date fields for specific classical authors with known date ranges.
Updates both PS records and corresponding UnifiedAnnotation records.
"""
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import PS, UnifiedAnnotation
import logging

logger = logging.getLogger(__name__)

# Author date ranges as specified by user
AUTHOR_DATE_RANGES = {
    'Homerus Epic.': {
        'earliest_year': -800,  # 800 BC
        'latest_year': -700,    # 700 BC
    },
    'Strabo Geogr.': {
        'earliest_year': -62,   # 62 BC
        'latest_year': 24,      # 24 AD
    },
    'Titus Lucretius Carus': {
        'earliest_year': -99,   # 99 BC
        'latest_year': -54,     # 54 BC
    },
    'Vitruvius': {
        'earliest_year': -80,   # 80 BC
        'latest_year': -15,     # 15 BC
    },
}


class Command(BaseCommand):
    help = 'Batch populate date fields for specific classical authors with known date ranges'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )
        parser.add_argument(
            '--authors',
            nargs='*',
            default=list(AUTHOR_DATE_RANGES.keys()),
            help=f'Authors to process (default: {list(AUTHOR_DATE_RANGES.keys())})',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Batch size for processing (default: 1000)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        authors_to_process = options['authors']
        batch_size = options['batch_size']

        print(f"Starting batch date population {'(DRY RUN)' if dry_run else ''}", flush=True)

        # Set batch operation flag to prevent individual invalidations
        if not dry_run:
            from django.core.cache import cache
            cache.set('batch_operation_in_progress', True, 3600)  # 1 hour timeout

        # Validate authors
        invalid_authors = [author for author in authors_to_process if author not in AUTHOR_DATE_RANGES]
        if invalid_authors:
            raise CommandError(f"Invalid authors: {invalid_authors}. Valid authors: {list(AUTHOR_DATE_RANGES.keys())}")

        print(f"Processing authors: {authors_to_process}", flush=True)

        # Process each author
        total_ps_updated = 0
        total_ua_updated = 0
        start_time = time.time()

        for author_name in authors_to_process:
            print(f"\nProcessing {author_name}...", flush=True)

            author_config = AUTHOR_DATE_RANGES[author_name]
            earliest_year = author_config['earliest_year']
            latest_year = author_config['latest_year']

            # Calculate date values
            date_values = self.calculate_date_values(earliest_year, latest_year)

            print(f"  Date range: {earliest_year} to {latest_year}", flush=True)
            print(f"  Earliest ISO: {date_values['date_earliest_iso']}", flush=True)
            print(f"  Latest ISO: {date_values['date_latest_iso']}", flush=True)

            # Update PS records
            ps_updated = self.update_ps_records_for_author(
                author_name, date_values, dry_run, batch_size
            )
            total_ps_updated += ps_updated
            print(f"  Updated {ps_updated} PS records", flush=True)

            # Update UnifiedAnnotation records
            ua_updated = self.update_unified_annotation_records_for_author(
                author_name, date_values, dry_run, batch_size
            )
            total_ua_updated += ua_updated
            print(f"  Updated {ua_updated} UnifiedAnnotation records", flush=True)

        # Final summary
        elapsed = time.time() - start_time
        print(f"\n{'='*60}")
        print(f"SUMMARY:")
        print(f"Total PS records updated: {total_ps_updated}")
        print(f"Total UnifiedAnnotation records updated: {total_ua_updated}")
        print(f"Total time: {elapsed:.1f} seconds")

        if dry_run:
            print("This was a dry run - no changes were made. Remove --dry-run to apply changes.")
        else:
            # Clear batch operation flag and send invalidation signals
            from django.core.cache import cache
            from core.signals import invalidate_cache_signal, rebuild_search_indexes_signal

            cache.set('batch_operation_in_progress', False)

            # Send invalidation signals
            print("Sending cache invalidation signals...", flush=True)
            invalidate_cache_signal.send(sender=self.__class__)
            rebuild_search_indexes_signal.send(sender=self.__class__)

            print("✅ Date synchronization and cache invalidation complete!")

    def calculate_date_values(self, earliest_year, latest_year):
        """Calculate ISO and numeric date values for the given year range."""
        # Earliest date: January 1st of earliest year, 00:00:00
        if earliest_year < 0:
            earliest_iso_year = f"-{abs(earliest_year):04d}"
            earliest_numeric_year = -abs(earliest_year)
        else:
            earliest_iso_year = f"{earliest_year:04d}"
            earliest_numeric_year = earliest_year

        date_earliest_iso = f"{earliest_iso_year}-01-01T00:00:00Z"
        date_earliest_num = int(f"{'-' if earliest_numeric_year < 0 else ''}{abs(earliest_numeric_year):04d}01010000")

        # Latest date: December 31st of latest year, 23:59:59
        if latest_year < 0:
            latest_iso_year = f"-{abs(latest_year):04d}"
            latest_numeric_year = -abs(latest_year)
        else:
            latest_iso_year = f"{latest_year:04d}"
            latest_numeric_year = latest_year

        date_latest_iso = f"{latest_iso_year}-12-31T23:59:59Z"
        date_latest_num = int(f"{'-' if latest_numeric_year < 0 else ''}{abs(latest_numeric_year):04d}12312359")

        return {
            'date_earliest_iso': date_earliest_iso,
            'date_earliest_num': date_earliest_num,
            'date_latest_iso': date_latest_iso,
            'date_latest_num': date_latest_num,
        }

    def update_ps_records_for_author(self, author_name, date_values, dry_run, batch_size):
        """Update PS records for the given author."""
        # Find PS records that need updating (null date fields)
        ps_records = PS.objects.filter(
            author__icontains=author_name,
            date_earliest_iso__isnull=True
        )

        if not ps_records.exists():
            return 0

        updated_count = 0

        # Process in batches to avoid memory issues
        total_count = ps_records.count()
        for offset in range(0, total_count, batch_size):
            # Get IDs for this batch
            batch_ids = list(ps_records[offset:offset + batch_size].values_list('id', flat=True))

            if not dry_run and batch_ids:
                # Bulk update records with these IDs
                PS.objects.filter(id__in=batch_ids).update(**date_values)
                updated_count += len(batch_ids)
            else:
                updated_count += len(batch_ids)

        return updated_count

    def update_unified_annotation_records_for_author(self, author_name, date_values, dry_run, batch_size):
        """Update UnifiedAnnotation records for the given author."""
        # Find UA records that need updating (source_type='ps' and author matches)
        ua_records = UnifiedAnnotation.objects.filter(
            source_type='ps',
            source_author__icontains=author_name,
            source_date_earliest_iso__isnull=True
        )

        if not ua_records.exists():
            return 0

        updated_count = 0

        # Process in batches
        total_count = ua_records.count()
        for offset in range(0, total_count, batch_size):
            # Get IDs for this batch
            batch_ids = list(ua_records[offset:offset + batch_size].values_list('id', flat=True))

            if not dry_run and batch_ids:
                # Bulk update records with these IDs
                UnifiedAnnotation.objects.filter(id__in=batch_ids).update(
                    source_date_earliest_iso=date_values['date_earliest_iso'],
                    source_date_earliest_numeric=date_values['date_earliest_num'],
                    source_date_latest_iso=date_values['date_latest_iso'],
                    source_date_latest_numeric=date_values['date_latest_num'],
                    source_dates_certain=True  # These are known dates
                )
                updated_count += len(batch_ids)
            else:
                updated_count += len(batch_ids)

        return updated_count
