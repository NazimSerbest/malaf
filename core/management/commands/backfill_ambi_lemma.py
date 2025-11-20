"""
Management command to backfill ambi_lemma for existing annotations.
Processes per unique snippet for efficiency.
"""
from django.core.management.base import BaseCommand
from django.db.models import Q
from core.models import UnifiedAnnotation, Tag
from core.services.morpheus_service import MorpheusService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Backfill ambi_lemma field for existing annotations that are missing it'

    def add_arguments(self, parser):
        parser.add_argument(
            '--tag-id',
            type=int,
            help='Only process annotations for a specific tag ID',
        )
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

    def handle(self, *args, **options):
        tag_id = options.get('tag_id')
        batch_size = options.get('batch_size')
        dry_run = options.get('dry_run')

        # Get annotations missing ambi_lemma
        query = Q(ambi_lemma__isnull=True) | Q(ambi_lemma='')
        if tag_id:
            query &= Q(target_id=tag_id)

        annotations_qs = UnifiedAnnotation.objects.filter(query)
        total_annotations = annotations_qs.count()

        self.stdout.write(self.style.WARNING(f'Found {total_annotations:,} annotations missing ambi_lemma'))

        if total_annotations == 0:
            self.stdout.write(self.style.SUCCESS('No annotations to update!'))
            return

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No updates will be made'))

        # Group by unique snippet to minimize Morpheus calls
        self.stdout.write('Collecting unique snippets...')
        unique_snippets = set(
            annotations_qs.values_list('snippet', flat=True).distinct()
        )
        self.stdout.write(f'Found {len(unique_snippets):,} unique snippets')

        # Determine language per tag if tag_id is specified
        language = 'greek'  # Default
        if tag_id:
            try:
                tag = Tag.objects.get(id=tag_id)
                # Try to infer language from tag name or other metadata
                # For now, default to Greek
                self.stdout.write(f'Processing tag: {tag.name} (ID: {tag.id})')
            except Tag.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'Tag {tag_id} not found'))
                return

        # Analyze all unique snippets with Morpheus
        self.stdout.write('Analyzing snippets with Morpheus...')
        morpheus_service = MorpheusService()
        morpheus_cache = {}
        
        processed_snippets = 0
        for snippet in unique_snippets:
            try:
                # For now, assume Greek. In production, you might want to detect language
                form_result = morpheus_service.analyze_greek_form(snippet)
                if form_result['success']:
                    morpheus_cache[snippet] = form_result.get('formatted_morphology', '')
                else:
                    morpheus_cache[snippet] = None
            except Exception as e:
                logger.warning(f"Morpheus analysis failed for snippet '{snippet}': {str(e)}")
                morpheus_cache[snippet] = None
            
            processed_snippets += 1
            if processed_snippets % 100 == 0:
                self.stdout.write(f'  Analyzed {processed_snippets}/{len(unique_snippets)} snippets')

        self.stdout.write(self.style.SUCCESS(f'Analyzed {len(unique_snippets)} unique snippets'))

        # Update annotations per snippet
        if not dry_run:
            self.stdout.write('Updating annotations...')
            updated_count = 0
            
            for snippet, ambi_lemma_value in morpheus_cache.items():
                # Get all annotations for this snippet that need updating
                annotations_to_update = annotations_qs.filter(snippet=snippet)
                count = annotations_to_update.count()
                
                if count > 0:
                    # Bulk update all annotations for this snippet
                    annotations_to_update.update(
                        ambi_lemma=ambi_lemma_value,
                        morphological_analysis=None,
                        disambiguated_lemma=None
                    )
                    updated_count += count
                    
                    if updated_count % 1000 == 0:
                        self.stdout.write(f'  Updated {updated_count}/{total_annotations} annotations')

            self.stdout.write(self.style.SUCCESS(f'Successfully updated {updated_count:,} annotations'))
        else:
            # Dry run - just show statistics
            self.stdout.write(self.style.WARNING('DRY RUN Results:'))
            snippets_with_data = sum(1 for v in morpheus_cache.values() if v)
            snippets_without_data = len(morpheus_cache) - snippets_with_data
            self.stdout.write(f'  Snippets with morphological data: {snippets_with_data}')
            self.stdout.write(f'  Snippets without morphological data: {snippets_without_data}')
            self.stdout.write(f'  Would update {total_annotations:,} annotations')

