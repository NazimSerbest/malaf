from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from core.models import UnifiedAnnotation
from core.signals import invalidate_cache_signal
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clear language field for UnifiedAnnotation records where source_type is not ps'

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

    def handle(self, *args, **options):
        batch_size = options['batch_size']
        dry_run = options['dry_run']

        # Find annotations with source_type != 'ps' and language is not null/empty
        non_ps_with_language = UnifiedAnnotation.objects.filter(
            ~Q(source_type='ps')
        ).filter(
            Q(snippet_lang__isnull=False) & ~Q(snippet_lang='')
        )

        total_count = non_ps_with_language.count()
        self.stdout.write(f'Found {total_count} annotations with source_type != "ps" that have language values')

        if total_count == 0:
            self.stdout.write('No annotations need updating')
            return

        if dry_run:
            self.stdout.write('DRY RUN - would clear language for the following:')
            samples = list(non_ps_with_language[:10])
            for ann in samples:
                self.stdout.write(f'  Annotation {ann.id}: source_type={ann.source_type}, current_language="{ann.snippet_lang}"')
            if total_count > 10:
                self.stdout.write(f'  ... and {total_count - 10} more')
            return

        # Process in batches
        updated_count = 0

        # Temporarily disable cache invalidation signals to avoid N+1 cache clears
        from django.db.models.signals import post_save
        from core.signals import invalidate_caches_on_annotation_change
        post_save.disconnect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        try:
            # Use iterator to avoid loading all objects into memory
            annotations_iterator = non_ps_with_language.iterator(chunk_size=batch_size)

            # Process in batches
            batch = []
            for annotation in annotations_iterator:
                batch.append(annotation)

                if len(batch) >= batch_size:
                    # Process the batch
                    with transaction.atomic():
                        for ann in batch:
                            ann.snippet_lang = None
                            # Use update_fields to be explicit about what we're updating
                            ann.save(update_fields=['language'])

                    updated_count += len(batch)
                    batch = []

                    # Progress reporting
                    if updated_count % (batch_size * 10) == 0:  # Progress every 10 batches
                        self.stdout.write(f'Updated {updated_count}/{total_count} annotations')

            # Process remaining items in the last batch
            if batch:
                with transaction.atomic():
                    for ann in batch:
                        ann.language = None
                        ann.save(update_fields=['language'])

                updated_count += len(batch)

        finally:
            # Re-enable cache invalidation signals
            post_save.connect(invalidate_caches_on_annotation_change, sender=UnifiedAnnotation)

        self.stdout.write(self.style.SUCCESS(
            f'Successfully cleared language field for {updated_count} annotations'
        ))

        # Send cache invalidation signals at the very end
        self.stdout.write('Sending cache invalidation signals...')
        try:
            invalidate_cache_signal.send(sender=self.__class__)
            self.stdout.write(self.style.SUCCESS('Cache invalidation signals sent'))
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Error sending cache invalidation signals: {e}'))
