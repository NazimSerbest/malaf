"""
Management command to regenerate ambi_lemma and morphological_analysis fields for PS annotations.
Uses the latest Morpheus system with proper data separation.
Processes per unique snippet for efficiency.
"""
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Regenerate ambi_lemma and morphological_analysis fields for PS annotations using latest Morpheus logic'

    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Batch size for bulk updates (default: 1000)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without actually updating',
        )
        parser.add_argument(
            '--limit',
            type=int,
            help='Limit the number of annotations to process (for testing)',
        )
        parser.add_argument(
            '--chunk-size',
            type=int,
            default=50000,
            help='Process in chunks of this size to avoid memory issues',
        )

    def handle(self, *args, **options):
        batch_size = options.get('batch_size')
        dry_run = options.get('dry_run')
        limit = options.get('limit')
        chunk_size = options.get('chunk_size')

        # Process PS annotations that are missing morphological_analysis OR have old format (starting with POS markers)
        base_query = Q(source_type='ps') & (
            Q(morphological_analysis__isnull=True) |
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

        # Get the full queryset for snippet collection
        full_annotations_qs = UnifiedAnnotation.objects.filter(base_query)

        # Collect unique snippets first (before applying limit)
        self.stdout.write('Collecting unique snippets...')
        all_unique_snippets = set(
            full_annotations_qs.values_list('snippet', flat=True).distinct()
        )

        # Apply limit to processing or process in chunks
        if limit:
            # For limited processing, we need to get a subset of annotations
            # But we still analyze all snippets they contain
            annotations_qs = full_annotations_qs[:limit]
            total_annotations = annotations_qs.count()
            # Get unique snippets from the limited set
            unique_snippets = set(
                annotations_qs.values_list('snippet', flat=True)
            )
            chunks = [(0, limit)]  # Single chunk
        else:
            # Process in automatic chunks to avoid memory issues
            total_annotations = full_annotations_qs.count()
            unique_snippets = all_unique_snippets
            # Create chunks
            chunks = []
            for start in range(0, total_annotations, chunk_size):
                end = min(start + chunk_size, total_annotations)
                chunks.append((start, end - start))  # (offset, limit)

        self.stdout.write(self.style.WARNING(f'Found {total_annotations:,} PS annotations to process'))
        self.stdout.write(f'Found {len(unique_snippets):,} unique snippets to analyze')

        if total_annotations == 0:
            self.stdout.write(self.style.SUCCESS('No annotations to process!'))
            return

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No updates will be made'))

        # Analyze all unique snippets with Morpheus using the latest logic
        self.stdout.write('Analyzing snippets with Morpheus...')
        morpheus_service = MorpheusService()

        # Caches for morphological data
        morphological_analysis_cache = {}
        ambi_lemma_cache = {}

        processed_snippets = 0
        snippets_with_data = 0
        snippets_without_data = 0

        for snippet in unique_snippets:
            try:
                if not snippet or not snippet.strip():
                    morphological_analysis_cache[snippet] = None
                    ambi_lemma_cache[snippet] = None
                    snippets_without_data += 1
                    continue

                # Analyze the snippet using the latest logic (assume Greek for PS)
                form_result = morpheus_service.analyze_greek_form(snippet.strip())
                if form_result['success']:
                    # Get morphological analysis
                    morphological_analysis = form_result.get('formatted_morphology', '')
                    if morphological_analysis:
                        morphological_analysis_cache[snippet] = morphological_analysis
                    else:
                        morphological_analysis_cache[snippet] = None

                    # Get lemma data with fallback logic
                    formatted_disambiguation = form_result.get('formatted_disambiguation', {})
                    if snippet in formatted_disambiguation:
                        lemma_text = formatted_disambiguation[snippet]
                        # If the lemma text looks like morphological analysis, extract the lemma
                        if (lemma_text and (' N:' in lemma_text or ' A:' in lemma_text or ' V:' in lemma_text or
                          len(lemma_text.split()) > 1 or ' masc' in lemma_text or ' fem' in lemma_text or ' neut' in lemma_text)):
                            lemma_text = morpheus_service._extract_lemma_from_morphological_analysis(morphological_analysis)
                        ambi_lemma_cache[snippet] = lemma_text if lemma_text else None
                    elif morphological_analysis:
                        # Fallback: extract lemma from morphological analysis
                        lemma = morpheus_service._extract_lemma_from_morphological_analysis(morphological_analysis)
                        ambi_lemma_cache[snippet] = lemma if lemma else None
                    else:
                        ambi_lemma_cache[snippet] = None

                    if morphological_analysis or ambi_lemma_cache[snippet]:
                        snippets_with_data += 1
                    else:
                        snippets_without_data += 1
                else:
                    morphological_analysis_cache[snippet] = None
                    ambi_lemma_cache[snippet] = None
                    snippets_without_data += 1

            except Exception as e:
                logger.warning(f"Morpheus analysis failed for snippet '{snippet}': {str(e)}")
                morphological_analysis_cache[snippet] = None
                ambi_lemma_cache[snippet] = None
                snippets_without_data += 1

            processed_snippets += 1
            if processed_snippets % 100 == 0:
                self.stdout.write(f'  Analyzed {processed_snippets}/{len(unique_snippets)} snippets')

        self.stdout.write(self.style.SUCCESS(f'Analyzed {len(unique_snippets)} unique snippets'))
        self.stdout.write(f'  Snippets with data: {snippets_with_data}')
        self.stdout.write(f'  Snippets without data: {snippets_without_data}')

        # Update annotations in chunks to avoid memory issues
        if not dry_run:
            # Temporarily disable cache invalidation signals to avoid N+1 cache clears
            from django.db.models.signals import post_save
            from core.signals import invalidate_caches_on_annotation_change
            post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

            try:
                updated_count = 0
                chunk_num = 1

                for offset, chunk_limit in chunks:
                    self.stdout.write(f'Processing chunk {chunk_num}/{len(chunks)} (annotations {offset+1}-{offset+chunk_limit})...')

                    # Get this chunk of annotations
                    chunk_qs = full_annotations_qs[offset:offset + chunk_limit]

                    # Update annotations in this chunk using the global caches
                    BATCH_SIZE = 500  # Process 500 annotations at a time within chunk
                    chunk_offset = 0
                    chunk_total = chunk_qs.count()

                    while chunk_offset < chunk_total:
                        batch_qs = chunk_qs[chunk_offset:chunk_offset + BATCH_SIZE]
                        batch_annotations = list(batch_qs)

                        if not batch_annotations:
                            break

                        with transaction.atomic():
                            for ann in batch_annotations:
                                snippet = ann.snippet
                                if snippet in morphological_analysis_cache:
                                    ann.morphological_analysis = morphological_analysis_cache[snippet]
                                if snippet in ambi_lemma_cache:
                                    ann.ambi_lemma = ambi_lemma_cache[snippet]
                                ann.disambiguated_lemma = None
                                ann.save(update_fields=['morphological_analysis', 'ambi_lemma', 'disambiguated_lemma'])

                        updated_count += len(batch_annotations)
                        chunk_offset += BATCH_SIZE

                        if updated_count % (batch_size * 10) == 0:  # Show progress every 10,000 annotations (batch_size=1000)
                            self.stdout.write(f'  Updated {updated_count}/{total_annotations} annotations')

                    chunk_num += 1

                self.stdout.write(self.style.SUCCESS(f'Successfully updated {updated_count:,} annotations'))

            finally:
                # Re-enable cache invalidation signals
                post_save.connect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        else:
            # Dry run - show statistics
            self.stdout.write(self.style.WARNING('DRY RUN Results:'))
            self.stdout.write(f'  Would update {total_annotations:,} annotations')
            self.stdout.write(f'  Snippets with morphological data: {snippets_with_data}')
            self.stdout.write(f'  Snippets without morphological data: {snippets_without_data}')

        # Send cache invalidation signals at the very end (only for actual updates, not dry run)
        if not dry_run:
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
