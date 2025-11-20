from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from core.models import UnifiedAnnotation
from core.signals import invalidate_cache_signal
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Populate language field for UnifiedAnnotation records based on snippet character detection'

    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of annotations to process per batch'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without actually updating'
        )

    def detect_language_from_snippet(self, snippet):
        """
        Detect language from snippet text based on character ranges.
        Returns 'Greek' if Greek characters are found, 'Latin' otherwise.
        """
        if not snippet:
            return 'Latin'  # Default fallback

        # Greek character ranges (including extended Greek)
        greek_ranges = [
            (0x0370, 0x03FF),  # Greek and Coptic
            (0x1F00, 0x1FFF),  # Greek Extended
        ]

        for char in snippet:
            code = ord(char)
            for start, end in greek_ranges:
                if start <= code <= end:
                    return 'Greek'

        # If no Greek characters found, assume Latin
        return 'Latin'

    def handle(self, *args, **options):
        batch_size = options['batch_size']
        dry_run = options['dry_run']

        # Find annotations with empty language field
        empty_lang_annotations = UnifiedAnnotation.objects.filter(
            Q(snippet_lang__isnull=True) | Q(snippet_lang='')
        )

        total_count = empty_lang_annotations.count()
        self.stdout.write(f'Found {total_count} annotations with empty language field')

        if total_count == 0:
            self.stdout.write('No annotations need updating')
            return

        if dry_run:
            self.stdout.write('DRY RUN - analyzing language detection:')

            # Sample some annotations for preview (limit to avoid memory issues)
            sample_size = min(10, total_count)
            samples = list(empty_lang_annotations[:sample_size])

            greek_count = 0
            latin_count = 0

            for ann in samples:
                detected_lang = self.detect_language_from_snippet(ann.snippet)
                if detected_lang == 'Greek':
                    greek_count += 1
                else:
                    latin_count += 1
                self.stdout.write(f'  Annotation {ann.id}: snippet="{ann.snippet[:50]}..." -> {detected_lang}')

            # Estimate totals
            remaining = total_count - sample_size
            if remaining > 0:
                # Rough estimate based on sample
                if sample_size > 0:
                    greek_ratio = greek_count / sample_size
                    estimated_greek = int(greek_ratio * total_count)
                    estimated_latin = total_count - estimated_greek
                    self.stdout.write(f'  Estimated totals: Greek: {estimated_greek}, Latin: {estimated_latin}')
                self.stdout.write(f'  ... and {remaining} more')

            return

        # Process in batches with progress tracking
        updated_count = 0
        greek_count = 0
        latin_count = 0

        # Temporarily disable cache invalidation signals to avoid N+1 cache clears
        from django.db.models.signals import post_save
        from core.signals import invalidate_caches_on_annotation_change
        post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        try:
            # Use iterator to avoid loading all objects into memory
            annotations_iterator = empty_lang_annotations.iterator(chunk_size=batch_size)

            # Process in batches
            batch = []
            for annotation in annotations_iterator:
                batch.append(annotation)

                if len(batch) >= batch_size:
                    # Process the batch
                    with transaction.atomic():
                        for ann in batch:
                            detected_lang = self.detect_language_from_snippet(ann.snippet)

                            if detected_lang == 'Greek':
                                greek_count += 1
                            else:
                                latin_count += 1

                            ann.snippet_lang = detected_lang
                            # Use update_fields to be explicit about what we're updating
                            ann.save(update_fields=['language'])

                    updated_count += len(batch)
                    batch = []

                    # Progress reporting
                    if updated_count % (batch_size * 10) == 0:  # Progress every 10 batches
                        self.stdout.write(f'Updated {updated_count}/{total_count} annotations (Greek: {greek_count}, Latin: {latin_count})')

            # Process remaining items in the last batch
            if batch:
                with transaction.atomic():
                    for ann in batch:
                        detected_lang = self.detect_language_from_snippet(ann.snippet)

                        if detected_lang == 'Greek':
                            greek_count += 1
                        else:
                            latin_count += 1

                        ann.language = detected_lang
                        ann.save(update_fields=['language'])

                updated_count += len(batch)

        finally:
            # Re-enable cache invalidation signals
            post_save.connect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        self.stdout.write(self.style.SUCCESS(
            f'Successfully updated {updated_count} annotations '
            f'(Greek: {greek_count}, Latin: {latin_count})'
        ))

        # Send cache invalidation signals at the very end
        self.stdout.write('Sending cache invalidation signals...')
        try:
            invalidate_cache_signal.send(sender=self.__class__)
            self.stdout.write(self.style.SUCCESS('Cache invalidation signals sent'))
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Error sending cache invalidation signals: {e}'))
