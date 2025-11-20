"""
Management command to complete ambi_lemma fields by extracting all possible lemmas
from morphological_analysis and updating ambi_lemma to contain all unique lemmas separated by pipes.
Processes per unique snippet to avoid N+1 queries.
"""
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.db import transaction
from core.models import UnifiedAnnotation
from core.services.morpheus_service import MorpheusService
import logging
import re

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Complete ambi_lemma fields by extracting all possible lemmas from morphological_analysis'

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

    def extract_lemmas_from_morphological_analysis(self, morphological_analysis):
        """
        Extract all unique lemmas from a morphological_analysis string.
        Format: "lemma1 POS: details | lemma2 POS: details | ..."
        Returns: "lemma1|lemma2|..."
        """
        if not morphological_analysis or not morphological_analysis.strip():
            return None

        lemmas = set()

        # Split by " | " to get individual analyses
        analyses = morphological_analysis.split(' | ')

        for analysis in analyses:
            analysis = analysis.strip()
            if not analysis:
                continue

            # Extract lemma (everything before the first space)
            parts = analysis.split()
            if parts:
                lemma = parts[0].strip()
                # Clean up any trailing punctuation
                lemma = lemma.rstrip('.,;:')
                if lemma:
                    lemmas.add(lemma)

        # Return lemmas sorted and joined by pipes
        if lemmas:
            return '|'.join(sorted(lemmas))

        return None

    def handle(self, *args, **options):
        dry_run = options.get('dry_run')
        batch_size = options.get('batch_size')

        # Query for PS annotations that have morphological_analysis but might need ambi_lemma completion
        # We focus on records that have morphological_analysis data
        annotations_to_process = UnifiedAnnotation.objects.filter(
            source_type='ps',
            morphological_analysis__isnull=False
        ).exclude(
            morphological_analysis=''
        )

        total_to_process = annotations_to_process.count()

        if total_to_process == 0:
            self.stdout.write(self.style.SUCCESS('No annotations found to process!'))
            return

        # Collect unique snippets for efficient processing (exclude snippets with whitespace)
        self.stdout.write(f'Found {total_to_process:,} annotations with morphological_analysis to process')
        unique_snippets = set(
            annotations_to_process.filter(
                ~Q(snippet__contains=' ')
            ).values_list('snippet', flat=True)
        )
        self.stdout.write(f'Found {len(unique_snippets):,} unique snippets without whitespace to re-analyze')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No updates will be made'))
            return

        # Temporarily disable cache invalidation signals to avoid N+1 cache clears
        from django.db.models.signals import post_save
        from core.signals import invalidate_caches_on_annotation_change
        post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        try:
            # Extract lemma data from existing morphological_analysis data
            self.stdout.write('Extracting complete lemma data from existing morphological_analysis...')

            # Cache for complete lemma data per snippet
            complete_ambi_lemma_cache = {}

            processed = 0

            # Get all annotations grouped by snippet to extract lemmas from existing morphological_analysis
            snippet_annotations = {}
            for ann in annotations_to_process.filter(snippet__in=unique_snippets):
                snippet = ann.snippet
                if snippet not in snippet_annotations:
                    snippet_annotations[snippet] = []
                snippet_annotations[snippet].append(ann)

            for snippet, annotations in snippet_annotations.items():
                # Use the morphological_analysis from the first annotation (they should all be the same for the same snippet)
                morphological_analysis = annotations[0].morphological_analysis

                if morphological_analysis:
                    # Extract all unique lemmas from the morphological_analysis
                    all_lemmas = self.extract_lemmas_from_morphological_analysis(morphological_analysis)
                    if all_lemmas and '|' in all_lemmas:  # Only cache if it has multiple lemmas
                        complete_ambi_lemma_cache[snippet] = all_lemmas

                processed += 1
                if processed % 100 == 0:
                    self.stdout.write(f'  Processed {processed}/{len(snippet_annotations)} unique snippets')

            self.stdout.write(self.style.SUCCESS(f'Processed {len(snippet_annotations)} unique snippets'))
            self.stdout.write(f'  Snippets with multiple lemmas: {len(complete_ambi_lemma_cache)}')

            # Update annotations in batches
            self.stdout.write('Updating annotations with complete lemma data...')
            updated_count = 0

            # Process in batches of annotations
            offset = 0
            while offset < total_to_process:
                batch_qs = annotations_to_process[offset:offset + batch_size]
                batch_annotations = list(batch_qs)

                if not batch_annotations:
                    break

                with transaction.atomic():
                    for ann in batch_annotations:
                        snippet = ann.snippet
                        # Skip snippets with whitespace
                        if ' ' in snippet:
                            continue

                        # Update ambi_lemma with complete lemma list if we have data for this snippet
                        if snippet in complete_ambi_lemma_cache:
                            new_ambi_lemma = complete_ambi_lemma_cache[snippet]
                            current_ambi_lemma = ann.ambi_lemma or ''

                            # Only update if the new ambi_lemma has more lemmas than current
                            should_update = False
                            if '|' in new_ambi_lemma and '|' not in current_ambi_lemma:
                                should_update = True
                            elif '|' in new_ambi_lemma and '|' in current_ambi_lemma:
                                if new_ambi_lemma.count('|') > current_ambi_lemma.count('|'):
                                    should_update = True

                            if should_update and new_ambi_lemma != current_ambi_lemma:
                                ann.ambi_lemma = new_ambi_lemma
                                ann.disambiguated_lemma = None
                                ann.save(update_fields=['ambi_lemma', 'disambiguated_lemma'])
                                updated_count += 1

                offset += batch_size

                if updated_count > 0 and updated_count % 1000 == 0:
                    self.stdout.write(f'  Updated {updated_count} annotations so far...')

            self.stdout.write(self.style.SUCCESS(f'Successfully updated {updated_count:,} annotations with complete lemma data'))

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
