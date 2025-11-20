from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.auth.models import User
from core.models import QU, QUAnnotation, Tag, PS
import re
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Migrate QU.Answer # references to QUAnnotation objects'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview changes without applying them',
        )
        parser.add_argument(
            '--user',
            type=str,
            help='Username to associate with the migration',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        username = options.get('user')
        
        if username:
            try:
                user = User.objects.get(username=username)
            except User.DoesNotExist:
                raise CommandError(f'User "{username}" does not exist')
        else:
            user = None

        self.stdout.write(
            self.style.SUCCESS('Starting QU annotation migration...')
        )

        # Find QU records with #Tags section
        qu_records = QU.objects.filter(answer__contains='#Tags:')
        self.stdout.write(f'Found {qu_records.count()} QU records with #Tags section')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        total_annotations_created = 0
        total_qu_processed = 0

        for qu in qu_records:
            if not qu.answer:
                continue

            annotations_created = self._migrate_qu_record(qu, user, dry_run)
            total_annotations_created += annotations_created
            total_qu_processed += 1

            if total_qu_processed % 10 == 0:
                self.stdout.write(f'Processed {total_qu_processed} QU records...')

        self.stdout.write(
            self.style.SUCCESS(
                f'Migration completed! Processed {total_qu_processed} QU records, '
                f'created {total_annotations_created} annotations'
            )
        )

    def _migrate_qu_record(self, qu, user, dry_run):
        """Migrate a single QU record's #Tags section to annotations"""
        annotations_created = 0
        
        if not qu.answer:
            return annotations_created
        
        # Find the #Tags section
        tags_section_match = re.search(r'#Tags:\s*(.*?)(?:\n|$)', qu.answer, re.DOTALL)
        if not tags_section_match:
            return annotations_created
        
        tags_section = tags_section_match.group(1).strip()
        
        # Find all [object=...] patterns in the tags section
        # Pattern: [object=TableName_CodeOrName_1]snippet[/object]
        pattern = r'\[object=([^_]+)_([^_]+)_(\d+)\](.*?)\[/object\]'
        matches = re.finditer(pattern, tags_section)
        
        for match in matches:
            table_name = match.group(1).lower()  # 'tag' or 'ps'
            code_or_name = match.group(2)
            instance = match.group(3)
            snippet = match.group(4)
            
            # Calculate the actual position in the full answer text
            section_start = tags_section_match.start(1)
            match_start = section_start + match.start()
            match_end = section_start + match.end()
            
            tag = None
            ps_record = None
            
            if table_name == 'tag':
                # Handle Tag reference
                try:
                    # Try to find tag by code
                    tag = Tag.objects.get(id=code_or_name)
                except Tag.DoesNotExist:
                    # Try to find by name if code doesn't work
                    try:
                        tag = Tag.objects.get(name=code_or_name)
                    except Tag.DoesNotExist:
                        pass
            elif table_name == 'ps':
                # Handle PS reference
                try:
                    # PS references use the PS ID
                    ps_record = PS.objects.get(id=code_or_name)
                except (PS.DoesNotExist, ValueError):
                    # If ID doesn't work, try by name
                    try:
                        ps_record = PS.objects.get(name=code_or_name)
                    except PS.DoesNotExist:
                        pass
            
            # Create annotation if we found a match
            if tag or ps_record:
                if not dry_run:
                    annotation, created = QUAnnotation.objects.get_or_create(
                        text_record=qu,
                        start_offset=match_start,
                        end_offset=match_end,
                        tag=tag,
                        ps_record=ps_record,
                        defaults={
                            'annotation_type': f'{table_name}_reference',
                            'created_by': user,
                            'updated_by': user,
                        }
                    )
                    if created:
                        annotations_created += 1
                else:
                    # Dry run - just count and show what would be created
                    annotations_created += 1
                    if tag:
                        self.stdout.write(
                            f'Would create annotation: QU {qu.id} -> Tag "{tag.name}" '
                            f'({match_start}-{match_end})'
                        )
                    if ps_record:
                        self.stdout.write(
                            f'Would create annotation: QU {qu.id} -> PS "{ps_record.name}" '
                            f'({match_start}-{match_end})'
                        )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'No matching {table_name.upper()} found for "{code_or_name}" in QU {qu.id}'
                    )
                )

        return annotations_created
