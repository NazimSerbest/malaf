# Fix all date ranges with correct earliest/latest logic

import os
import sys
from django.db import migrations

# Add the project root to the path so we can import our utilities
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from core.utils.date_utils import get_ps_date_range_info

def fix_all_date_ranges_correct_logic(apps, schema_editor):
    """
    Fix date ranges using correct earliest/latest date logic instead of midpoints.
    Uses the original century string fields, not the corrupted numeric fields.
    """
    UnifiedAnnotation = apps.get_model('core', 'UnifiedAnnotation')
    PS = apps.get_model('core', 'PS')

    # Process all UnifiedAnnotation records that have PS sources and date info
    batch_size = 1000
    updated_count = 0

    # Only process records that already have some date info (from previous migration)
    ps_annotations = UnifiedAnnotation.objects.filter(
        source_type='ps',
        source_date_earliest_iso__isnull=False
    ).order_by('source_id')

    total_count = ps_annotations.count()
    print(f"Processing {total_count} UnifiedAnnotation PS records with existing date info")

    # Process in batches by source_id to minimize PS record lookups
    current_batch = []
    current_ps_id = None
    current_ps_record = None

    for ua in ps_annotations.iterator():
        # If we're switching to a new PS record, process the current batch
        if ua.source_id != current_ps_id:
            # Process previous batch
            if current_batch:
                _process_batch(current_batch, current_ps_record, UnifiedAnnotation)
                updated_count += len(current_batch)

            # Start new batch
            current_ps_id = ua.source_id
            current_ps_record = PS.objects.get(id=current_ps_id)
            current_batch = [ua]
        else:
            # Add to current batch
            current_batch.append(ua)

            # Process batch if it gets too large
            if len(current_batch) >= batch_size:
                _process_batch(current_batch, current_ps_record, UnifiedAnnotation)
                updated_count += len(current_batch)
                current_batch = []

    # Process final batch
    if current_batch:
        _process_batch(current_batch, current_ps_record, UnifiedAnnotation)
        updated_count += len(current_batch)

    print(f"Fixed date ranges for {updated_count} UnifiedAnnotation records using correct earliest/latest logic")


def _process_batch(ua_batch, ps_record, UnifiedAnnotation):
    """Process a batch of UA records for the same PS record."""
    # Get correct date range information using new logic (parses century strings correctly)
    earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps_record)

    # Update all records in the batch with the same date info
    for ua in ua_batch:
        ua.source_date_earliest_iso = earliest_iso
        ua.source_date_earliest_numeric = earliest_numeric
        ua.source_date_latest_iso = latest_iso
        ua.source_date_latest_numeric = latest_numeric
        ua.source_dates_certain = is_certain

    # Bulk update
    UnifiedAnnotation.objects.bulk_update(
        ua_batch,
        ['source_date_earliest_iso', 'source_date_earliest_numeric',
         'source_date_latest_iso', 'source_date_latest_numeric',
         'source_dates_certain']
    )

    batch_size = len(ua_batch)
    ps_name = ps_record.name.split('|')[0] if ps_record.name else 'Unknown'
    print(f"Updated {batch_size} records for {ps_name} (PS {ps_record.id}): {earliest_iso} to {latest_iso}")


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0083_fix_date_ranges_correct_logic'),
    ]

    operations = [
        migrations.RunPython(
            fix_all_date_ranges_correct_logic,
            migrations.RunPython.noop
        ),
    ]