# Clean migration to add denormalized fields to UnifiedAnnotation

import os
import sys
from django.db import migrations, models

# Add the project root to the path so we can import our utilities
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

def populate_denormalized_fields(apps, schema_editor):
    """
    Populate denormalized author, title, and date fields from PS records.
    Only processes UnifiedAnnotation records with source_type='ps'.
    """
    from core.utils.date_utils import get_ps_date_info, parse_ps_name_for_author_title

    UnifiedAnnotation = apps.get_model('core', 'UnifiedAnnotation')
    PS = apps.get_model('core', 'PS')

    # Create a mapping of PS id -> PS record for faster lookup
    ps_records = {ps.id: ps for ps in PS.objects.all()}
    print(f"Loaded {len(ps_records)} PS records for denormalization")

    # Process UnifiedAnnotation records in batches
    batch_size = 1000
    updated_count = 0

    # Only process records with source_type='ps'
    ps_annotations = UnifiedAnnotation.objects.filter(source_type='ps')
    total_count = ps_annotations.count()
    print(f"Processing {total_count} UnifiedAnnotation records with source_type='ps'")

    for i in range(0, total_count, batch_size):
        batch = list(ps_annotations[i:i+batch_size])
        print(f"Processing batch {i//batch_size + 1}/{(total_count + batch_size - 1)//batch_size}")

        for ua in batch:
            if ua.source_id and ua.source_id in ps_records:
                ps_record = ps_records[ua.source_id]

                # Extract author and title from PS name
                author, title = parse_ps_name_for_author_title(ps_record.name or '')
                ua.source_author = author
                ua.source_title = title

                # Extract date range information
                earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps_record)
                ua.source_date_iso = earliest_iso or latest_iso  # Keep for backward compatibility
                ua.source_date_numeric = earliest_numeric or latest_numeric  # Keep for backward compatibility
                ua.source_date_earliest_iso = earliest_iso
                ua.source_date_earliest_numeric = earliest_numeric
                ua.source_date_latest_iso = latest_iso
                ua.source_date_latest_numeric = latest_numeric
                ua.source_dates_certain = is_certain

                ua.save(update_fields=[
                    'source_author', 'source_title',
                    'source_date_iso', 'source_date_numeric', 'source_dates_certain',
                    'source_date_earliest_iso', 'source_date_earliest_numeric',
                    'source_date_latest_iso', 'source_date_latest_numeric'
                ])
                updated_count += 1

    print(f"Successfully populated denormalized fields for {updated_count} UnifiedAnnotation records")


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0079_populate_century_latest_num'),
    ]

    operations = [
        migrations.AddField(
            model_name='unifiedannotation',
            name='source_author',
            field=models.CharField(blank=True, help_text='Author of the source record', max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='source_title',
            field=models.CharField(blank=True, help_text='Title of the source record', max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='source_date_iso',
            field=models.CharField(blank=True, help_text='ISO 8601 date string (±YYYY-MM-DDTHH:MM:SSZ) for human readability', max_length=25, null=True),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='source_date_numeric',
            field=models.BigIntegerField(db_index=True, help_text='Sortable numeric form: ±YYYYMMDDHHMM (BC negative, AD positive)', null=True),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='source_dates_certain',
            field=models.BooleanField(default=True, help_text='Whether the date range is certain (true) or approximate (false)'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_author'], name='ua_source_author_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_title'], name='ua_source_title_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_date_numeric'], name='ua_source_date_numeric_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_dates_certain'], name='ua_source_dates_certain_idx'),
        ),
        migrations.RunPython(
            populate_denormalized_fields,
            migrations.RunPython.noop
        ),
    ]