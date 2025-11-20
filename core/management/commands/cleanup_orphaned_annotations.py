"""
Management command to clean up orphaned UnifiedAnnotations.

This command identifies and removes UnifiedAnnotation records that reference
non-existent source or target records (e.g., deleted Tags, PS, or QU records).
"""

import logging
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from core.models import UnifiedAnnotation, Tag, PS, QU

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clean up orphaned UnifiedAnnotations that reference non-existent records'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be deleted without actually deleting',
        )
        parser.add_argument(
            '--source-type',
            choices=['tag', 'ps', 'qu'],
            help='Only clean up annotations for specific source type',
        )
        parser.add_argument(
            '--target-type',
            choices=['tag', 'ps', 'qu', 'tag_relationship'],
            help='Only clean up annotations for specific target type',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        source_type_filter = options.get('source_type')
        target_type_filter = options.get('target_type')

        self.stdout.write('Starting orphaned UnifiedAnnotations cleanup...')

        # Build the base queryset
        queryset = UnifiedAnnotation.objects.all()

        if source_type_filter:
            queryset = queryset.filter(source_type=source_type_filter)
            self.stdout.write(f'Filtering by source type: {source_type_filter}')

        if target_type_filter:
            queryset = queryset.filter(target_type=target_type_filter)
            self.stdout.write(f'Filtering by target type: {target_type_filter}')

        # Get all annotations to check
        annotations = list(queryset.values_list(
            'id', 'source_type', 'source_id', 'target_type', 'target_id'
        ))

        if not annotations:
            self.stdout.write('No annotations found to check.')
            return

        self.stdout.write(f'Checking {len(annotations)} annotations...')

        orphaned_ids = []
        checked_count = 0

        for annotation_id, source_type, source_id, target_type, target_id in annotations:
            checked_count += 1

            # Check source exists
            source_exists = self._record_exists(source_type, source_id)
            if not source_exists:
                orphaned_ids.append(annotation_id)
                if dry_run:
                    self.stdout.write(
                        f'  Would delete annotation {annotation_id}: source {source_type} {source_id} does not exist'
                    )
                continue

            # Check target exists (skip tag_relationship as it's not a direct model reference)
            if target_type != 'tag_relationship':
                target_exists = self._record_exists(target_type, target_id)
                if not target_exists:
                    orphaned_ids.append(annotation_id)
                    if dry_run:
                        self.stdout.write(
                            f'  Would delete annotation {annotation_id}: target {target_type} {target_id} does not exist'
                        )
                    continue

            # Progress indicator
            if checked_count % 1000 == 0:
                self.stdout.write(f'Checked {checked_count} annotations...')

        if not orphaned_ids:
            self.stdout.write('No orphaned annotations found.')
            return

        self.stdout.write(f'Found {len(orphaned_ids)} orphaned annotations.')

        if dry_run:
            self.stdout.write('Dry run complete. Use --dry-run=False to actually delete.')
            return

        # Perform the deletion
        try:
            with transaction.atomic():
                deleted_count, _ = UnifiedAnnotation.objects.filter(
                    id__in=orphaned_ids
                ).delete()

                self.stdout.write(
                    self.style.SUCCESS(
                        f'Successfully deleted {deleted_count} orphaned UnifiedAnnotations.'
                    )
                )

        except Exception as e:
            raise CommandError(f'Error during cleanup: {str(e)}')

    def _record_exists(self, record_type, record_id):
        """Check if a record of the given type and ID exists."""
        if record_id is None:
            return False

        try:
            if record_type == 'tag':
                return Tag.objects.filter(id=record_id).exists()
            elif record_type == 'ps':
                return PS.objects.filter(id=record_id).exists()
            elif record_type == 'qu':
                return QU.objects.filter(id=record_id).exists()
            else:
                # Unknown type - consider it orphaned
                return False
        except Exception:
            # If there's any error checking, consider it orphaned
            return False
