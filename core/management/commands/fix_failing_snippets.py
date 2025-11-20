"""
Management command to fix parsing_options for specific failing snippets.
Targets only the records with empty parsing_options for the identified failing snippets.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fix parsing_options for specific failing snippets without regenerating all records'

    def handle(self, *args, **options):
        # Get the failing snippets (those with empty parsing_options)
        all_failing_snippets = set(
            UnifiedAnnotation.objects.filter(
                source_type='ps'
            ).filter(
                parsing_options__isnull=True
            ).values_list('snippet', flat=True).distinct()
        )

        # Filter to only single words (no spaces) as requested
        failing_snippets = {s for s in all_failing_snippets if s and ' ' not in s}

        self.stdout.write(f'Found {len(all_failing_snippets)} total failing snippets')
        self.stdout.write(f'Filtering to {len(failing_snippets)} single-word snippets (no spaces)')

        if not failing_snippets:
            self.stdout.write(self.style.SUCCESS('No failing snippets found!'))
            return

        # Initialize Morpheus service
        ms = MorpheusService()

        # Manual mappings are now handled automatically by MorpheusService._get_manual_greek_analysis

        # Create a cache of corrected parsing_options
        parsing_options_cache = {}

        self.stdout.write('Analyzing failing snippets...')

        fixed_count = 0
        for snippet in failing_snippets:
            if not snippet or not snippet.strip():
                # Empty snippets get None
                parsing_options_cache[snippet] = None
                continue

            try:
                # Use Morpheus service analysis (which now includes automatic manual mappings)
                result = ms.analyze_greek_form(snippet)
                formatted = result.get('formatted_morphology', '')

                if formatted:
                    parsing_options_cache[snippet] = formatted
                    fixed_count += 1
                    self.stdout.write(f'  Fixed: {snippet[:30]}... -> {formatted[:50]}...')
                else:
                    parsing_options_cache[snippet] = None
                    self.stdout.write(f'  Still failing: {snippet}')

            except Exception as e:
                logger.warning(f"Error analyzing snippet '{snippet}': {e}")
                parsing_options_cache[snippet] = None

        self.stdout.write(self.style.SUCCESS(f'Analyzed {len(failing_snippets)} snippets, fixed {fixed_count}'))

        # Now update only the records with these failing snippets
        # Disable cache invalidation signals temporarily
        from django.db.models.signals import post_save
        from core.signals import invalidate_caches_on_annotation_change
        post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        total_updated = 0

        self.stdout.write('Updating records...')

        try:
            # Collect all records to update first (avoid N+1 queries)
            all_records_to_update = []

            for snippet in failing_snippets:
                if snippet in parsing_options_cache and parsing_options_cache[snippet] is not None:
                    # Get all records with this snippet that have empty parsing_options
                    snippet_records = list(
                        UnifiedAnnotation.objects.filter(
                            source_type='ps',
                            snippet=snippet,
                            parsing_options__isnull=True
                        )
                    )

                    # Set the parsing_options for each record
                    for record in snippet_records:
                        record.parsing_options = parsing_options_cache[snippet]
                        all_records_to_update.append(record)

                    if snippet_records:
                        total_updated += len(snippet_records)
                        self.stdout.write(f'  Will update {len(snippet_records)} records for snippet: {snippet[:30]}...')

            # Bulk update all records at once
            if all_records_to_update:
                self.stdout.write(f'Bulk updating {len(all_records_to_update)} records...')
                UnifiedAnnotation.objects.bulk_update(
                    all_records_to_update,
                    ['parsing_options'],
                    batch_size=1000
                )
                self.stdout.write(self.style.SUCCESS(f'Successfully bulk updated {len(all_records_to_update)} records'))

        finally:
            # Re-enable cache invalidation signals
            post_save.connect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        # Send cache invalidation signals at the very end
        if total_updated > 0:
            self.stdout.write('Invalidating caches...')
            from django.core.cache import cache
            try:
                cache.delete('tag_hierarchy_v1')
                cache.delete('tag_ps_relationships')
                try:
                    cache.delete_pattern('tag_ps_relationships_*')
                except Exception:
                    pass
                self.stdout.write(self.style.SUCCESS('Caches invalidated'))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'Cache invalidation failed: {e}'))

        # Final verification
        remaining_empty = UnifiedAnnotation.objects.filter(
            source_type='ps',
            parsing_options__isnull=True
        ).count()

        self.stdout.write(f'Remaining empty parsing_options: {remaining_empty}')

        if remaining_empty == 0:
            self.stdout.write(self.style.SUCCESS('All parsing_options have been populated!'))
        else:
            self.stdout.write(self.style.WARNING(f'Still {remaining_empty} records with empty parsing_options'))
