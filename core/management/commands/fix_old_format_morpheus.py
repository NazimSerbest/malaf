"""
Management command to fix remaining old format morphological_analysis entries.
Specifically targets annotations with morphological_analysis starting with POS markers (V:, N:, A:, etc.)
and regenerates them using the latest Morpheus logic.
"""
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fix remaining old format morphological_analysis entries using latest Morpheus logic'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without actually updating',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=500,
            help='Batch size for individual saves within transactions',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run')
        batch_size = options.get('batch_size')

        # Query for PS annotations that have OLD format morphological_analysis (starting with POS markers)
        old_format_query = Q(source_type='ps') & (
            Q(morphological_analysis__startswith='V:') |
            Q(morphological_analysis__startswith='N:') |
            Q(morphological_analysis__startswith='A:') |
            Q(morphological_analysis__startswith='P:') |
            Q(morphological_analysis__startswith='D:') |
            Q(morphological_analysis__startswith='C:') |
            Q(morphological_analysis__startswith='I:') |
            Q(morphological_analysis__startswith='R:') |
            Q(morphological_analysis__startswith='T:')
        )

        # Get annotations to process
        annotations_to_fix = UnifiedAnnotation.objects.filter(old_format_query)
        total_to_fix = annotations_to_fix.count()

        if total_to_fix == 0:
            self.stdout.write(self.style.SUCCESS('No old format records found! All morphological_analysis entries are already in new format.'))
            return

        # Collect unique snippets for efficient processing
        self.stdout.write(f'Found {total_to_fix:,} annotations with old format morphological_analysis')
        unique_snippets = set(annotations_to_fix.values_list('snippet', flat=True))
        self.stdout.write(f'Found {len(unique_snippets):,} unique snippets to re-analyze')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No updates will be made'))
            return

        # Temporarily disable cache invalidation signals to avoid N+1 cache clears
        from django.db.models.signals import post_save
        from core.signals import invalidate_caches_on_annotation_change
        post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        try:
            # Analyze all unique snippets with latest Morpheus logic
            self.stdout.write('Re-analyzing snippets with latest Morpheus logic...')
            morpheus_service = MorpheusService()

            # Caches for new morphological data
            new_morphological_cache = {}
            new_ambi_lemma_cache = {}

            processed = 0
            with_data = 0
            without_data = 0

            for snippet in unique_snippets:
                try:
                    if not snippet or not snippet.strip():
                        new_morphological_cache[snippet] = None
                        new_ambi_lemma_cache[snippet] = None
                        without_data += 1
                        continue

                    # Analyze with latest Greek logic (assuming Greek for PS)
                    form_result = morpheus_service.analyze_greek_form(snippet.strip())
                    if form_result['success']:
                        # Get new morphological analysis
                        new_morphology = form_result.get('formatted_morphology', '')
                        if new_morphology:
                            new_morphological_cache[snippet] = new_morphology
                        else:
                            new_morphological_cache[snippet] = None

                        # Get lemma data with fallback logic
                        formatted_disambiguation = form_result.get('formatted_disambiguation', {})
                        if snippet in formatted_disambiguation:
                            lemma_text = formatted_disambiguation[snippet]
                            # If lemma text looks like morphological analysis, extract lemma
                            if (lemma_text and (' N:' in lemma_text or ' A:' in lemma_text or ' V:' in lemma_text or
                              len(lemma_text.split()) > 1 or ' masc' in lemma_text or ' fem' in lemma_text or ' neut' in lemma_text)):
                                lemma_text = morpheus_service._extract_lemma_from_morphological_analysis(new_morphology)
                            new_ambi_lemma_cache[snippet] = lemma_text if lemma_text else None
                        elif new_morphology:
                            # Fallback: extract lemma from morphological analysis
                            lemma = morpheus_service._extract_lemma_from_morphological_analysis(new_morphology)
                            new_ambi_lemma_cache[snippet] = lemma if lemma else None
                        else:
                            new_ambi_lemma_cache[snippet] = None

                        if new_morphology or new_ambi_lemma_cache[snippet]:
                            with_data += 1
                        else:
                            without_data += 1
                    else:
                        new_morphological_cache[snippet] = None
                        new_ambi_lemma_cache[snippet] = None
                        without_data += 1

                except Exception as e:
                    logger.warning(f"Morpheus analysis failed for snippet '{snippet}': {str(e)}")
                    new_morphological_cache[snippet] = None
                    new_ambi_lemma_cache[snippet] = None
                    without_data += 1

                processed += 1
                if processed % 100 == 0:
                    self.stdout.write(f'  Analyzed {processed}/{len(unique_snippets)} snippets')

            self.stdout.write(self.style.SUCCESS(f'Re-analyzed {len(unique_snippets)} snippets'))
            self.stdout.write(f'  Snippets with new data: {with_data}')
            self.stdout.write(f'  Snippets without new data: {without_data}')

            # Update annotations in batches
            self.stdout.write('Updating annotations with new format data...')
            updated_count = 0

            # Process in batches of annotations
            offset = 0
            while offset < total_to_fix:
                batch_qs = annotations_to_fix[offset:offset + batch_size]
                batch_annotations = list(batch_qs)

                if not batch_annotations:
                    break

                with transaction.atomic():
                    for ann in batch_annotations:
                        snippet = ann.snippet
                        old_format = ann.morphological_analysis or ''

                        # Only update if we have new data for this snippet
                        if snippet in new_morphological_cache and new_morphological_cache[snippet]:
                            ann.morphological_analysis = new_morphological_cache[snippet]
                            ann.ambi_lemma = new_ambi_lemma_cache.get(snippet)
                            ann.disambiguated_lemma = None
                            ann.save(update_fields=['morphological_analysis', 'ambi_lemma', 'disambiguated_lemma'])
                            updated_count += 1

                offset += batch_size

                if updated_count > 0 and updated_count % 1000 == 0:
                    self.stdout.write(f'  Updated {updated_count} annotations so far...')

            self.stdout.write(self.style.SUCCESS(f'Successfully updated {updated_count:,} annotations to new format'))

        finally:
            # Re-enable cache invalidation signals
            post_save.connect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        # Send cache invalidation signals at the very end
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
