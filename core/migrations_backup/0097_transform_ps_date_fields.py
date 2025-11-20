from django.db import migrations, models, transaction
import logging
from django.db.models.signals import post_save, post_delete
from django.core.cache import cache

logger = logging.getLogger(__name__)

def populate_new_date_fields(apps, schema_editor):
    """
    Efficiently populate new date fields from existing century fields.
    Handles millions of records with proper batching and signal management.
    """
    PS = apps.get_model('core', 'PS')

    # Import signal handlers to disconnect/reconnect them
    from core.signals import invalidate_stats_on_ps_change
    from core.admin.ps.optimized_hxfilter import ps_data_changed

    # Disconnect signals during bulk operation to prevent N+1 cache invalidations
    post_save.disconnect(invalidate_stats_on_ps_change, sender=PS)
    post_delete.disconnect(invalidate_stats_on_ps_change, sender=PS)
    post_save.disconnect(ps_data_changed, sender=PS)
    post_delete.disconnect(ps_data_changed, sender=PS)

    # Set batch operation flag to prevent other signal handlers
    cache.set('batch_operation_in_progress', True, timeout=None)

    try:
        with transaction.atomic():
            _perform_efficient_data_population(PS)

        # Send final cache invalidation signal after all operations complete
        from core.signals import invalidate_cache_signal
        invalidate_cache_signal.send(sender=None)

        logger.info("Successfully completed PS date field migration")

    except Exception as e:
        logger.error(f"Error during PS date field migration: {e}")
        raise
    finally:
        # Always reconnect signals and clear batch flag
        post_save.connect(invalidate_stats_on_ps_change, sender=PS)
        post_delete.connect(invalidate_stats_on_ps_change, sender=PS)
        post_save.connect(ps_data_changed, sender=PS)
        post_delete.connect(ps_data_changed, sender=PS)
        cache.delete('batch_operation_in_progress')

def _perform_efficient_data_population(PS):
    """
    Perform the actual data population with optimized batching.
    """
    from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

    batch_size = 5000  # Larger batches for better performance
    updated_count = 0

    # Only process records that have century data
    ps_queryset = PS.objects.exclude(
        century_earliest__isnull=True,
        century_latest__isnull=True
    ).only('id', 'century_earliest', 'century_latest')

    total_count = ps_queryset.count()
    logger.info(f"Processing {total_count} PS records with century data")

    # Process in larger batches to minimize database round trips
    for i in range(0, total_count, batch_size):
        batch = list(ps_queryset[i:i + batch_size])

        # Pre-compute all date conversions for this batch (no N+1)
        batch_updates = []
        for ps_record in batch:
            # Convert century strings to date values
            earliest_iso, earliest_numeric = _convert_century_to_dates(ps_record.century_earliest, 'earliest')
            latest_iso, latest_numeric = _convert_century_to_dates(ps_record.century_latest, 'latest')

            # Prepare update data
            ps_record.date_earliest_iso = earliest_iso
            ps_record.date_earliest_num = earliest_numeric
            ps_record.date_latest_iso = latest_iso
            ps_record.date_latest_num = latest_numeric

            batch_updates.append(ps_record)

        # Single bulk update per batch (no signals triggered)
        PS.objects.bulk_update(
            batch_updates,
            ['date_earliest_iso', 'date_earliest_num', 'date_latest_iso', 'date_latest_num']
        )

        updated_count += len(batch_updates)

        if updated_count % 25000 == 0:  # Log progress less frequently
            logger.info(f"Processed {updated_count}/{total_count} records ({updated_count/total_count*100:.1f}%)")

def _convert_century_to_dates(century_str, date_type):
    """
    Convert a single century string to ISO and numeric date formats.
    Optimized to avoid repeated parsing.
    """
    from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

    if not century_str:
        return None, None

    # Parse century string once
    century_num, is_certain = parse_century_string(century_str)
    if century_num is None:
        return None, None

    # Convert to appropriate date format
    if date_type == 'earliest':
        return century_to_earliest_date(century_num, is_certain)
    else:  # latest
        return century_to_latest_date(century_num, is_certain)

def reverse_migration(apps, schema_editor):
    """Reverse migration - clear new fields but keep old data intact."""
    PS = apps.get_model('core', 'PS')

    # Clear new fields but don't touch old century fields
    PS.objects.update(
        date_earliest_iso=None,
        date_earliest_num=None,
        date_latest_iso=None,
        date_latest_num=None
    )

    logger.info("Reversed PS date field migration - new fields cleared, old fields preserved")

class Migration(migrations.Migration):
    dependencies = [
        ('core', '0096_add_disambiguation_task_and_rename_parsing_fields'),
    ]

    operations = [
        # Add new fields (nullable initially)
        migrations.AddField(
            model_name='ps',
            name='date_earliest_iso',
            field=models.CharField(
                max_length=25,
                null=True,
                blank=True,
                help_text="ISO 8601 earliest date string (±YYYY-MM-DDTHH:MM:SSZ) for human readability"
            ),
        ),
        migrations.AddField(
            model_name='ps',
            name='date_earliest_num',
            field=models.BigIntegerField(
                null=True,
                db_index=True,
                help_text="Sortable numeric form of earliest date: ±YYYYMMDDHHMM (BC negative, AD positive)"
            ),
        ),
        migrations.AddField(
            model_name='ps',
            name='date_latest_iso',
            field=models.CharField(
                max_length=25,
                null=True,
                blank=True,
                help_text="ISO 8601 latest date string (±YYYY-MM-DDTHH:MM:SSZ) for human readability"
            ),
        ),
        migrations.AddField(
            model_name='ps',
            name='date_latest_num',
            field=models.BigIntegerField(
                null=True,
                db_index=True,
                help_text="Sortable numeric form of latest date: ±YYYYMMDDHHMM (BC negative, AD positive)"
            ),
        ),

        # Populate data using optimized batch processing
        migrations.RunPython(
            populate_new_date_fields,
            reverse_migration
        ),

        # Add indexes for new fields
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(fields=['date_earliest_num'], name='ps_date_earliest_num_idx'),
        ),
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(fields=['date_latest_num'], name='ps_date_latest_num_idx'),
        ),
    ]


