from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import UnifiedAnnotation, PS, QU


class Command(BaseCommand):
    help = 'Backfill language field for UnifiedAnnotation records that have empty language'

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

        # Find annotations with empty language field
        empty_lang_annotations = UnifiedAnnotation.objects.filter(snippet_lang__isnull=True) | UnifiedAnnotation.objects.filter(snippet_lang='')

        total_count = empty_lang_annotations.count()
        self.stdout.write(f'Found {total_count} annotations with empty language field')

        if total_count == 0:
            self.stdout.write('No annotations need updating')
            return

        if dry_run:
            self.stdout.write('DRY RUN - would update the following:')
            sample = empty_lang_annotations[:10]
            for ann in sample:
                lang = None
                if ann.source_type == 'ps':
                    try:
                        ps = PS.objects.get(id=ann.source_id)
                        lang = ps.lang
                    except PS.DoesNotExist:
                        pass
                elif ann.source_type == 'qu':
                    try:
                        qu = QU.objects.get(id=ann.source_id)
                        lang = qu.lang
                    except QU.DoesNotExist:
                        pass
                self.stdout.write(f'  Annotation {ann.id}: source_type={ann.source_type}, source_id={ann.source_id} -> language="{lang}"')
            if total_count > 10:
                self.stdout.write(f'  ... and {total_count - 10} more')
            return

        # Process in batches
        updated_count = 0
        for i in range(0, total_count, batch_size):
            batch = empty_lang_annotations[i:i+batch_size]

            with transaction.atomic():
                for ann in batch:
                    # Get language from source record
                    lang = None
                    if ann.source_type == 'ps':
                        try:
                            ps = PS.objects.get(id=ann.source_id)
                            lang = ps.lang
                        except PS.DoesNotExist:
                            self.stdout.write(f'Warning: PS {ann.source_id} not found for annotation {ann.id}')
                            continue
                    elif ann.source_type == 'qu':
                        # QU objects don't have a lang field, set to None or default
                        lang = None
                    else:
                        self.stdout.write(f'Warning: Unknown source_type {ann.source_type} for annotation {ann.id}')
                        continue

                    # Update the annotation
                    ann.snippet_lang = lang
                    ann.save(update_fields=['snippet_lang'])
                    updated_count += 1

            self.stdout.write(f'Updated {updated_count}/{total_count} annotations...')

        self.stdout.write(f'Successfully updated {updated_count} annotations')