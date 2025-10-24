"""
Management command to backfill language field in UnifiedAnnotation table
by mapping source_id to PS.lang for records with source_type='ps'
"""
import logging
from django.core.management.base import BaseCommand
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Q
from core.models import UnifiedAnnotation, PS
from core.utils.comprehensive_cache_utils import CacheInvalidationService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Backfill language field in UnifiedAnnotation by mapping source_id to PS.lang'

    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of annotations to update per batch (default: 1000)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run in dry-run mode without making changes'
        )

    def handle(self, *args, **options):
        batch_size = options['batch_size']
        dry_run = options['dry_run']
        
        self.stdout.write(self.style.WARNING(
            f"Starting language backfill {'[DRY RUN]' if dry_run else ''}..."
        ))
        
        # Set batch operation flag to prevent signal firing during backfill
        if not dry_run:
            cache.set('batch_operation_in_progress', True, timeout=3600)
            self.stdout.write("Set batch_operation_in_progress flag to prevent signal firing")
        
        try:
            # Count annotations needing backfill
            annotations_to_backfill = UnifiedAnnotation.objects.filter(
                Q(language__isnull=True) | Q(language='') | Q(language='None'),
                source_type='ps'
            )
            total_count = annotations_to_backfill.count()
            
            self.stdout.write(self.style.WARNING(
                f"Found {total_count:,} annotations needing language backfill"
            ))
            
            if total_count == 0:
                self.stdout.write(self.style.SUCCESS("No annotations need backfilling!"))
                return
            
            # Get distinct source_ids that need backfilling
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT DISTINCT source_id 
                    FROM core_unifiedannotation 
                    WHERE source_type = 'ps' 
                    AND (language IS NULL OR language = '' OR language = 'None')
                    ORDER BY source_id
                """)
                source_ids = [row[0] for row in cursor.fetchall()]
            
            self.stdout.write(f"Found {len(source_ids):,} distinct source_ids to process")
            
            # Create a mapping of source_id -> language from PS table
            self.stdout.write("Building source_id -> language mapping from PS table...")
            ps_language_map = {}
            
            # Fetch in batches to avoid memory issues
            for ps in PS.objects.only('id', 'lang').iterator(chunk_size=5000):
                if ps.id in source_ids:
                    ps_language_map[ps.id] = ps.lang
            
            self.stdout.write(f"Mapped {len(ps_language_map):,} PS records to their languages")
            
            # Check for source_ids without PS records
            missing_ps_ids = set(source_ids) - set(ps_language_map.keys())
            if missing_ps_ids:
                self.stdout.write(self.style.WARNING(
                    f"Warning: {len(missing_ps_ids)} source_ids have no corresponding PS record"
                ))
                sample_missing = list(missing_ps_ids)[:10]
                self.stdout.write(f"Sample missing PS IDs: {sample_missing}")
            
            # Process each source_id batch
            total_updated = 0
            source_id_batches = [source_ids[i:i+100] for i in range(0, len(source_ids), 100)]
            
            self.stdout.write(f"\nProcessing {len(source_id_batches)} source_id batches...")
            
            for batch_idx, source_id_batch in enumerate(source_id_batches, 1):
                # Group annotations by their target language
                updates_by_language = {}
                
                for source_id in source_id_batch:
                    if source_id in ps_language_map:
                        lang = ps_language_map[source_id]
                        if lang not in updates_by_language:
                            updates_by_language[lang] = []
                        updates_by_language[lang].append(source_id)
                
                # Perform bulk updates for each language
                batch_updated = 0
                for lang, source_id_list in updates_by_language.items():
                    # Split into smaller chunks for the update
                    for i in range(0, len(source_id_list), batch_size):
                        chunk = source_id_list[i:i+batch_size]
                        
                        if dry_run:
                            # In dry run, just count
                            count = UnifiedAnnotation.objects.filter(
                                Q(language__isnull=True) | Q(language='') | Q(language='None'),
                                source_type='ps',
                                source_id__in=chunk
                            ).count()
                            batch_updated += count
                        else:
                            # Perform the actual update
                            with transaction.atomic():
                                updated = UnifiedAnnotation.objects.filter(
                                    Q(language__isnull=True) | Q(language='') | Q(language='None'),
                                    source_type='ps',
                                    source_id__in=chunk
                                ).update(language=lang)
                                batch_updated += updated
                
                total_updated += batch_updated
                
                if batch_idx % 10 == 0 or batch_idx == len(source_id_batches):
                    progress = (batch_idx / len(source_id_batches)) * 100
                    self.stdout.write(
                        f"Progress: {batch_idx}/{len(source_id_batches)} batches "
                        f"({progress:.1f}%) - {total_updated:,} annotations updated"
                    )
            
            # Summary
            self.stdout.write(self.style.SUCCESS(
                f"\n{'[DRY RUN] Would have updated' if dry_run else 'Updated'} "
                f"{total_updated:,} annotations"
            ))
            
            # Language distribution
            self.stdout.write("\nLanguage distribution:")
            for lang in ['Greek', 'Latin']:
                count = len([sid for sid in source_ids if ps_language_map.get(sid) == lang])
                ann_count = sum(1 for sid in source_ids if ps_language_map.get(sid) == lang)
                self.stdout.write(f"  {lang}: {count:,} source_ids")
            
            # Verify results if not dry run
            if not dry_run:
                remaining = UnifiedAnnotation.objects.filter(
                    Q(language__isnull=True) | Q(language='') | Q(language='None'),
                    source_type='ps'
                ).count()
                
                if remaining > 0:
                    self.stdout.write(self.style.WARNING(
                        f"\nWarning: {remaining:,} annotations still need backfilling "
                        f"(likely missing PS records)"
                    ))
                else:
                    self.stdout.write(self.style.SUCCESS(
                        "\n✓ All annotations successfully backfilled!"
                    ))
                
                # Invalidate caches at the end
                self.stdout.write("\nInvalidating caches...")
                CacheInvalidationService.invalidate_stats_caches()
                CacheInvalidationService.invalidate_tag_hierarchy_caches()
                
                # Get affected users for user cache invalidation
                affected_user_ids = set()
                for source_id in source_ids[:1000]:  # Sample for user IDs
                    users = UnifiedAnnotation.objects.filter(
                        source_type='ps',
                        source_id=source_id
                    ).values_list('created_by_id', 'updated_by_id')
                    for created_by_id, updated_by_id in users:
                        if created_by_id:
                            affected_user_ids.add(created_by_id)
                        if updated_by_id:
                            affected_user_ids.add(updated_by_id)
                
                if affected_user_ids:
                    CacheInvalidationService.invalidate_user_profile_caches(affected_user_ids)
                    self.stdout.write(f"Invalidated caches for {len(affected_user_ids)} users")
                
                self.stdout.write(self.style.SUCCESS("Cache invalidation complete!"))
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error during backfill: {str(e)}"))
            logger.exception("Error during language backfill")
            raise
        
        finally:
            # Always clear the batch operation flag
            if not dry_run:
                cache.delete('batch_operation_in_progress')
                self.stdout.write("Cleared batch_operation_in_progress flag")

