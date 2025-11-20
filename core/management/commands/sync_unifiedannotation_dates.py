"""
Sync UnifiedAnnotation date fields with PS records using raw SQL for performance.
"""
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from core.models import UnifiedAnnotation, PS
import logging

logger = logging.getLogger(__name__)

BATCH_SIZE = 50000  # Much larger batches for performance


class Command(BaseCommand):
    help = 'Sync UnifiedAnnotation date fields with corresponding PS records using raw SQL'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run without making changes',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=BATCH_SIZE,
            help=f'Batch size for processing (default: {BATCH_SIZE})',
        )

    def handle(self, *args, **options):
        import sys
        dry_run = options['dry_run']
        batch_size = options['batch_size']

        print(f"Starting UnifiedAnnotation date sync {'(DRY RUN)' if dry_run else ''} with batch size {batch_size}", flush=True)

        print("Getting total count...", flush=True)
        total_count = UnifiedAnnotation.objects.filter(source_type='ps').count()
        print(f"Found {total_count:,} UnifiedAnnotation records to process", flush=True)

        if total_count == 0:
            print("No records to process", flush=True)
            return

        # Process in batches
        processed = 0
        updated = 0
        start_time = time.time()

        print(f"Starting batch processing with batch size {batch_size}...", flush=True)

        for batch_start in range(0, total_count, batch_size):
            batch_end = min(batch_start + batch_size, total_count)

            print(f"Processing batch {batch_start}-{batch_end}...", flush=True)

            batch_processed, batch_updated = self._process_batch_orm(
                batch_start, batch_size, dry_run
            )

            processed += batch_processed
            updated += batch_updated

            # Progress report
            elapsed = time.time() - start_time
            progress_pct = (processed / total_count) * 100
            rate = processed / elapsed if elapsed > 0 else 0
            eta = (total_count - processed) / rate if rate > 0 else 0

            print(f"Progress: {progress_pct:.1f}% ({processed:,}/{total_count:,} processed, {updated:,} updated) - Rate: {rate:.0f}/sec - ETA: {eta/60:.1f} min", flush=True)

        # Final summary
        elapsed = time.time() - start_time
        print(f"Completed! Processed {processed:,} records, updated {updated:,} records in {elapsed:.1f} seconds", flush=True)

        if dry_run:
            print("This was a dry run - no changes were made. Remove --dry-run to apply changes.", flush=True)
        else:
            print("⚠️  IMPORTANT: Date synchronization complete. Run cache invalidation when ready.", flush=True)

    def _process_batch_orm(self, offset, batch_size, dry_run):
        """Process a batch using Django ORM for reliability"""
        # Get batch of UA records
        ua_batch = list(UnifiedAnnotation.objects.filter(
            source_type='ps'
        ).select_related().order_by('id')[offset:offset + batch_size])

        if not ua_batch:
            return 0, 0

        processed = len(ua_batch)

        # Get PS records for this batch
        ps_ids = set(ua.source_id for ua in ua_batch)
        ps_records = {
            ps.id: ps for ps in PS.objects.filter(id__in=ps_ids).only(
                'id', 'date_earliest_num', 'date_latest_num',
                'date_earliest_iso', 'date_latest_iso'
            )
        }

        # Check which records need updating
        updates = []
        updated = 0

        for ua in ua_batch:
            ps_record = ps_records.get(ua.source_id)
            if not ps_record:
                continue

            # Check if dates need updating
            needs_update = (
                ua.source_date_earliest_numeric != ps_record.date_earliest_num or
                ua.source_date_latest_numeric != ps_record.date_latest_num or
                ua.source_date_earliest_iso != ps_record.date_earliest_iso or
                ua.source_date_latest_iso != ps_record.date_latest_iso
            )

            if needs_update:
                if not dry_run:
                    ua.source_date_earliest_numeric = ps_record.date_earliest_num
                    ua.source_date_latest_numeric = ps_record.date_latest_num
                    ua.source_date_earliest_iso = ps_record.date_earliest_iso
                    ua.source_date_latest_iso = ps_record.date_latest_iso
                    updates.append(ua)
                updated += 1

        # Bulk update if not dry run
        if not dry_run and updates:
            UnifiedAnnotation.objects.bulk_update(
                updates,
                [
                    'source_date_earliest_numeric',
                    'source_date_latest_numeric',
                    'source_date_earliest_iso',
                    'source_date_latest_iso'
                ]
            )

        return processed, updated

        if total_count == 0:
            self.stdout.write(self.style.SUCCESS("No records to process"))
            return

        # Process in batches using raw SQL for maximum performance
        processed = 0
        updated = 0
        start_time = time.time()

        for offset in range(0, total_count, batch_size):
            batch_processed, batch_updated = self._process_batch_raw_sql(
                offset, batch_size, dry_run
            )

            processed += batch_processed
            updated += batch_updated

            # Progress report every batch
            elapsed = time.time() - start_time
            progress_pct = (processed / total_count) * 100
            rate = processed / elapsed if elapsed > 0 else 0
            eta = (total_count - processed) / rate if rate > 0 else 0

            self.stdout.write(
                f"Progress: {progress_pct:.1f}% "
                f"({processed:,}/{total_count:,} processed, {updated:,} updated) - "
                f"Rate: {rate:.0f}/sec - "
                f"ETA: {eta/60:.1f} min"
            )

        # Final summary
        elapsed = time.time() - start_time
        self.stdout.write(
            self.style.SUCCESS(
                f"Completed! Processed {processed:,} records, "
                f"updated {updated:,} records in {elapsed:.1f} seconds "
                f"({processed/elapsed:.0f} records/sec)"
            )
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "This was a dry run - no changes were made. "
                    "Remove --dry-run to apply changes."
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    "⚠️  IMPORTANT: Run cache invalidation when ready. "
                    "Date changes affect filtering and sorting."
                )
            )

    def _process_batch_raw_sql(self, offset, batch_size, dry_run):
        """Process a batch using raw SQL for maximum performance"""
        with connection.cursor() as cursor:
            # Get batch of UA records with PS date info
            cursor.execute("""
                SELECT
                    ua.id,
                    ua.source_date_earliest_numeric,
                    ua.source_date_latest_numeric,
                    ua.source_date_earliest_iso,
                    ua.source_date_latest_iso,
                    ps.date_earliest_num,
                    ps.date_latest_num,
                    ps.date_earliest_iso,
                    ps.date_latest_iso
                FROM core_unifiedannotation ua
                JOIN core_ps ps ON ua.source_id = ps.id
                WHERE ua.source_type = 'ps'
                ORDER BY ua.id
                LIMIT %s OFFSET %s
            """, [batch_size, offset])

            rows = cursor.fetchall()

            if not rows:
                return 0, 0

            processed = len(rows)
            updated = 0

            # Check which records need updating
            update_ids = []
            for row in rows:
                ua_id = row[0]
                ua_earliest_num = row[1]
                ua_latest_num = row[2]
                ua_earliest_iso = row[3]
                ua_latest_iso = row[4]
                ps_earliest_num = row[5]
                ps_latest_num = row[6]
                ps_earliest_iso = row[7]
                ps_latest_iso = row[8]

                # Check if any date fields differ
                needs_update = (
                    ua_earliest_num != ps_earliest_num or
                    ua_latest_num != ps_latest_num or
                    ua_earliest_iso != ps_earliest_iso or
                    ua_latest_iso != ps_latest_iso
                )

                if needs_update:
                    update_ids.append(ua_id)
                    updated += 1

            # Perform bulk update if not dry run
            if not dry_run and update_ids:
                # Update in chunks to avoid SQL parameter limits
                chunk_size = 1000
                for i in range(0, len(update_ids), chunk_size):
                    chunk_ids = update_ids[i:i + chunk_size]
                    placeholders = ','.join(['%s'] * len(chunk_ids))

                    cursor.execute(f"""
                        UPDATE core_unifiedannotation
                        SET
                            source_date_earliest_numeric = core_ps.date_earliest_num,
                            source_date_latest_numeric = core_ps.date_latest_num,
                            source_date_earliest_iso = core_ps.date_earliest_iso,
                            source_date_latest_iso = core_ps.date_latest_iso
                        FROM core_ps
                        WHERE core_unifiedannotation.source_id = core_ps.id
                        AND core_unifiedannotation.id IN ({placeholders})
                    """, chunk_ids)

        return processed, updated
