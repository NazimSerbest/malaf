"""
Management command to repopulate parsing_options field for PS annotations.
Analyzes snippets using Morpheus morphological analyzer for both Greek and Latin:
- Greek snippets: Use MorpheusService for "lemma | morphological analysis" strings
- Latin snippets: Use MorpheusService for "lemma | morphological analysis" strings
Processes per unique snippet for efficiency and only updates parsing_options column.
"""
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
# from core.services.latin_declension_service import LatinDeclensionService  # Disabled due to Python 3.13 compatibility
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Repopulate parsing_options field for PS annotations based on snippet language detection'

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
        parser.add_argument(
            '--test-ids',
            nargs='+',
            type=int,
            help='Test on specific annotation IDs (comma-separated)',
        )

    def handle(self, *args, **options):
        batch_size = options.get('batch_size')
        dry_run = options.get('dry_run')
        limit = options.get('limit')
        chunk_size = options.get('chunk_size')
        test_ids = options.get('test_ids')

        # Base query: PS annotations
        base_query = Q(source_type='ps')

        if test_ids:
            # Test on specific IDs
            base_query = base_query & Q(id__in=test_ids)
            self.stdout.write(self.style.WARNING(f'TEST MODE: Processing only {len(test_ids)} specific annotations'))
        else:
            self.stdout.write('Processing all PS annotations')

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
        elif test_ids:
            # For test IDs, process all at once
            annotations_qs = full_annotations_qs
            total_annotations = annotations_qs.count()
            unique_snippets = all_unique_snippets
            chunks = [(0, total_annotations)]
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

        # Initialize services
        morpheus_service = MorpheusService()
        # latin_service = LatinDeclensionService()  # Disabled due to Python 3.13 compatibility

        # Cache for parsing_options data
        parsing_options_cache = {}

        processed_snippets = 0
        snippets_with_data = 0
        snippets_without_data = 0
        greek_snippets = 0
        latin_snippets = 0

        self.stdout.write('Analyzing snippets with morphological analyzers...')

        for snippet in unique_snippets:
            try:
                if not snippet or not snippet.strip():
                    parsing_options_cache[snippet] = None
                    snippets_without_data += 1
                    continue

                snippet_text = snippet.strip()

                # Detect language
                language = UnifiedAnnotation.detect_snippet_language(snippet_text)

                parsing_options = None

                if language == 'Greek':
                    greek_snippets += 1
                    try:
                        # Analyze Greek snippet with Morpheus
                        form_result = morpheus_service.analyze_greek_form(snippet_text)
                        if form_result['success']:
                            formatted_morphology = form_result.get('formatted_morphology', '')
                            if formatted_morphology:
                                # Store the full morphological analysis string
                                parsing_options = formatted_morphology
                                snippets_with_data += 1
                            else:
                                parsing_options = None
                                snippets_without_data += 1
                        else:
                            parsing_options = None
                            snippets_without_data += 1
                    except Exception as e:
                        logger.warning(f"Morpheus analysis failed for Greek snippet '{snippet_text}': {str(e)}")
                        parsing_options = None
                        snippets_without_data += 1

                elif language == 'Latin':
                    latin_snippets += 1
                    try:
                        # Analyze Latin snippet with Morpheus (Pycollatinus has compatibility issues)
                        betacode_form = morpheus_service._to_betacode(snippet_text)
                        morpheus_result = morpheus_service._run_morpheus_analysis(betacode_form, language='latin')

                        if morpheus_result:
                            morpheus_forms, analysis = morpheus_service._parse_morpheus_output(morpheus_result, language='latin')
                            filtered_analysis = analysis  # Don't filter for Latin

                            if filtered_analysis:
                                # Format the morphological analysis for Latin
                                formatted_morphology = morpheus_service._format_morphological_analysis(filtered_analysis, language='latin')
                                if formatted_morphology:
                                    # Store the full morphological analysis string
                                    parsing_options = formatted_morphology
                                    snippets_with_data += 1
                                else:
                                    parsing_options = None
                                    snippets_without_data += 1
                            else:
                                parsing_options = None
                                snippets_without_data += 1
                        else:
                            parsing_options = None
                            snippets_without_data += 1
                    except Exception as e:
                        logger.warning(f"Morpheus analysis failed for Latin snippet '{snippet_text}': {str(e)}")
                        parsing_options = None
                        snippets_without_data += 1

                else:
                    # Unknown/other language
                    logger.debug(f"Skipping snippet with unknown language '{snippet_text}' (detected: {language})")
                    snippets_without_data += 1

                parsing_options_cache[snippet] = parsing_options

            except Exception as e:
                logger.warning(f"Analysis failed for snippet '{snippet}': {str(e)}")
                parsing_options_cache[snippet] = None
                snippets_without_data += 1

            processed_snippets += 1
            if processed_snippets % 100 == 0:
                self.stdout.write(f'  Analyzed {processed_snippets}/{len(unique_snippets)} snippets')

        self.stdout.write(self.style.SUCCESS(f'Analyzed {len(unique_snippets)} unique snippets'))
        self.stdout.write(f'  Greek snippets: {greek_snippets}')
        self.stdout.write(f'  Latin snippets: {latin_snippets}')
        self.stdout.write(f'  Snippets with parsing_options data: {snippets_with_data}')
        self.stdout.write(f'  Snippets without parsing_options data: {snippets_without_data}')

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

                    # Update annotations in this chunk using bulk_update to avoid N+1 signal issues
                    # Collect all annotations that need updating
                    annotations_to_update = []
                    chunk_annotations = list(chunk_qs)

                    for ann in chunk_annotations:
                        snippet = ann.snippet
                        if snippet in parsing_options_cache:
                            new_parsing_options = parsing_options_cache[snippet]
                            # Only update if the value has changed
                            if ann.parsing_options != new_parsing_options:
                                ann.parsing_options = new_parsing_options
                                annotations_to_update.append(ann)

                    # Bulk update all annotations in this chunk
                    if annotations_to_update:
                        with transaction.atomic():
                            UnifiedAnnotation.objects.bulk_update(
                                annotations_to_update,
                                ['parsing_options'],
                                batch_size=batch_size
                            )

                    updated_count += len(chunk_annotations)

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
            self.stdout.write(f'  Greek snippets: {greek_snippets}')
            self.stdout.write(f'  Latin snippets: {latin_snippets}')
            self.stdout.write(f'  Snippets with parsing_options data: {snippets_with_data}')
            self.stdout.write(f'  Snippets without parsing_options data: {snippets_without_data}')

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
