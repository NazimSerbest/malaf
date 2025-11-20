# Fix date range population in UnifiedAnnotation

import os
import sys
from django.db import migrations

# Add the project root to the path so we can import our utilities
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

def fix_date_range_population(apps, schema_editor):
    """
    Fix date range population by properly calculating ranges from PS century fields.
    Uses bulk operations for better performance.
    """
    from core.utils.date_utils import get_ps_date_range_info

    UnifiedAnnotation = apps.get_model('core', 'UnifiedAnnotation')
    PS = apps.get_model('core', 'PS')

    # Create a mapping of PS id -> PS record for faster lookup
    ps_records = {ps.id: ps for ps in PS.objects.all()}
    print(f"Loaded {len(ps_records)} PS records for date range correction")

    # Process UnifiedAnnotation records that have PS sources in batches
    batch_size = 1000
    updated_count = 0

    # Only process records that haven't been updated yet
    ps_annotations = UnifiedAnnotation.objects.filter(
        source_type='ps',
        source_date_earliest_iso__isnull=True
    )
    total_count = ps_annotations.count()
    print(f"Processing {total_count} remaining UnifiedAnnotation PS records")

    batch = []
    for ua in ps_annotations.iterator():
        if ua.source_id and ua.source_id in ps_records:
            ps_record = ps_records[ua.source_id]

            # Get proper date range information
            earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps_record)

            # Update the range fields
            ua.source_date_earliest_iso = earliest_iso
            ua.source_date_earliest_numeric = earliest_numeric
            ua.source_date_latest_iso = latest_iso
            ua.source_date_latest_numeric = latest_numeric
            ua.source_dates_certain = is_certain

            batch.append(ua)
            updated_count += 1

            # Process batch when it reaches batch_size
            if len(batch) >= batch_size:
                UnifiedAnnotation.objects.bulk_update(
                    batch,
                    ['source_date_earliest_iso', 'source_date_earliest_numeric',
                     'source_date_latest_iso', 'source_date_latest_numeric',
                     'source_dates_certain']
                )
                print(f"Processed batch of {len(batch)} records (total: {updated_count})")
                batch = []

    # Process remaining batch
    if batch:
        UnifiedAnnotation.objects.bulk_update(
            batch,
            ['source_date_earliest_iso', 'source_date_earliest_numeric',
             'source_date_latest_iso', 'source_date_latest_numeric',
             'source_dates_certain']
        )
        print(f"Processed final batch of {len(batch)} records (total: {updated_count})")

    print(f"Fixed date ranges for {updated_count} UnifiedAnnotation records")


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0081_migrate_date_fields_to_ranges'),
    ]

    operations = [
        migrations.RunPython(
            fix_date_range_population,
            migrations.RunPython.noop
        ),
    ]
