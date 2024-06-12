from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import QU, Tag, UnifiedAnnotation


class Command(BaseCommand):
    help = 'Batch add a Tag as UnifiedAnnotation to QU records filtered by name substring.'

    def add_arguments(self, parser):
        parser.add_argument('--tag', required=True, help='Exact Tag.name to add as annotation')
        parser.add_argument('--name-contains', required=True, help='Substring to filter QU.name (case-insensitive)')
        parser.add_argument('--dry-run', action='store_true', help='Do not write changes, only report')

    def handle(self, *args, **options):
        tag_name = options['tag']
        name_contains = options['name_contains']
        dry_run = options['dry_run']

        try:
            tag = Tag.objects.get(name=tag_name)
        except Tag.DoesNotExist:
            raise CommandError(f'Tag with name "{tag_name}" not found')

        queryset = QU.objects.filter(name__icontains=name_contains)
        total = queryset.count()
        created = 0
        skipped = 0

        self.stdout.write(self.style.NOTICE(f'Found {total} QU records with name containing "{name_contains}"'))
        self.stdout.write(self.style.NOTICE(f'Tag to add: {tag.name} (id={tag.id})'))

        with transaction.atomic():
            for qu in queryset.iterator():
                exists = UnifiedAnnotation.objects.filter(
                    source_type='qu',
                    source_id=qu.id,
                    target_type='tag',
                    target_id=tag.id,
                ).exists()
                if exists:
                    skipped += 1
                    continue

                if dry_run:
                    created += 1
                    continue

                UnifiedAnnotation.objects.create(
                    source_type='qu',
                    source_id=qu.id,
                    source_name=qu.name,
                    target_type='tag',
                    target_id=tag.id,
                    target_name=tag.name,
                    start_offset=0,
                    end_offset=0,
                    snippet='',
                    annotation_type='Manual',
                    confidence=1.0,
                )
                created += 1

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(f'Created: {created}, Skipped (already present): {skipped}'))
        if dry_run:
            self.stdout.write(self.style.WARNING('Dry run mode: No changes were persisted'))


