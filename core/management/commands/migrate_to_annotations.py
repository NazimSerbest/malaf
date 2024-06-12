from django.core.management.base import BaseCommand
from django.db import transaction
from django.contrib.auth import get_user_model
from core.models import PS, Tag, QU, UnifiedAnnotation, QUAnnotation
from core.services.migration_service import DataMigrationService
import re
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Migrate existing data from bracket markup format to the new annotation system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be migrated without actually doing it',
        )
        parser.add_argument(
            '--user',
            type=str,
            help='Username to associate with the migration',
        )
        parser.add_argument(
            '--model',
            choices=['ps', 'qu', 'tag', 'all'],
            default='all',
            help='Which model to migrate (default: all)',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        model = options['model']
        
        # Get user if specified
        user = None
        if options['user']:
            try:
                user = get_user_model().objects.get(username=options['user'])
            except get_user_model().DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f'User "{options["user"]}" not found')
                )
                return
        
        migration_service = DataMigrationService()
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN MODE - No changes will be made')
            )
        
        try:
            if model in ['ps', 'all']:
                self.stdout.write('Migrating PS records...')
                self._migrate_ps_records(dry_run, user)
            
            if model in ['qu', 'all']:
                self.stdout.write('Migrating QU records...')
                self._migrate_qu_records(dry_run, user)
            
            if model in ['tag', 'all']:
                self.stdout.write('Migrating Tag.fileable_under...')
                self._migrate_tag_fileable_under(dry_run, user)
            
            self.stdout.write(
                self.style.SUCCESS('Migration completed successfully!')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Migration failed: {str(e)}')
            )
            raise
    
    def _migrate_ps_records(self, dry_run, user):
        """Migrate PS records from bracket markup to annotations"""
        ps_records = PS.objects.filter(content_text__isnull=False).exclude(content_text='')
        
        self.stdout.write(f'Found {ps_records.count()} PS records with content_text')
        
        migrated_count = 0
        annotation_count = 0
        
        for ps in ps_records:
            if not ps.content_text:
                # Extract clean text if not already done
                content_text = self._extract_content_text(ps.content_text)
                if not dry_run:
                    ps.content_text = content_text
                    ps.save()
                migrated_count += 1
            
            # Parse bracket markup and create annotations
            annotations_created = self._parse_bracket_markup(ps, dry_run, user)
            annotation_count += annotations_created
            
            if annotations_created > 0:
                self.stdout.write(f'  PS {ps.name}: {annotations_created} annotations')
        
        self.stdout.write(f'Migrated {migrated_count} PS records with {annotation_count} total annotations')
    
    def _migrate_qu_records(self, dry_run, user):
        """Migrate QU records from bracket markup to annotations"""
        qu_records = QU.objects.filter(answer__isnull=False).exclude(answer='')
        
        self.stdout.write(f'Found {qu_records.count()} QU records with answer text')
        
        annotation_count = 0
        
        for qu in qu_records:
            # Parse bracket markup and create annotations
            annotations_created = self._parse_qu_bracket_markup(qu, dry_run, user)
            annotation_count += annotations_created
            
            if annotations_created > 0:
                self.stdout.write(f'  QU {qu.name}: {annotations_created} annotations')
        
        self.stdout.write(f'Migrated {annotation_count} total annotations in QU records')
    
    def _migrate_tag_fileable_under(self, dry_run, user):
        """Migrate Tag.fileable_under from bracket markup to annotations"""
        tags = Tag.objects.filter(fileable_under__isnull=False).exclude(fileable_under='')
        
        self.stdout.write(f'Found {tags.count()} tags with fileable_under text')
        
        migrated_count = 0
        
        for tag in tags:
            if '[' in tag.fileable_under and ']' in tag.fileable_under:
                # Extract clean text and create annotations
                content_text = self._extract_content_text(tag.fileable_under)
                if not dry_run:
                    tag.fileable_under = content_text
                    tag.save()
                
                # Parse bracket markup and create annotations
                annotations_created = self._parse_tag_fileable_under_markup(tag, dry_run, user)
                migrated_count += 1
                
                if annotations_created > 0:
                    self.stdout.write(f'  Tag {tag.code}: {annotations_created} annotations')
        
        self.stdout.write(f'Migrated {migrated_count} tags with fileable_under annotations')
    
    def _extract_content_text(self, content_text):
        """Extract clean text by removing all bracket markup"""
        if not content_text:
            return ""
        
        # Remove all [object=...]...[/object] patterns
        content_text = re.sub(r'\[object=[^\]]+\](.*?)\[/object\]', r'\1', content_text)
        
        # Clean up any remaining whitespace issues
        content_text = re.sub(r'\s+', ' ', content_text).strip()
        
        return content_text
    
    def _parse_bracket_markup(self, ps, dry_run, user):
        """Parse [object=Tag_CODE_INSTANCE]text[/object] and [object=Tag_CODE1_INSTANCE1|Tag_CODE2_INSTANCE2]text[/object] markup into annotations"""
        if not ps.content_text or not ps.content_text:
            return 0
        
        annotations_created = 0
        
        # Pattern to match [object=Tag_CODE_INSTANCE]text[/object] and pipe-separated tags
        pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
        
        matches = list(re.finditer(pattern, ps.content_text))
        
        for match in matches:
            try:
                object_content = match.group(1)
                snippet_text = match.group(2)
                
                # Parse the object content - it can be single tag or pipe-separated tags
                tag_entries = object_content.split('|')
                
                for tag_entry in tag_entries:
                    # Check if this is a Tag entry (starts with Tag_)
                    if not tag_entry.startswith('Tag_'):
                        continue
                    
                    # Parse Tag_CODE_INSTANCE format
                    tag_parts = tag_entry.split('_')
                    if len(tag_parts) < 3:
                        continue
                    
                    tag_code = tag_parts[1]  # The code part
                    instance = tag_parts[2]  # The instance part
                    
                    # Find the tag
                    try:
                        tag = Tag.objects.get(id=tag_code)
                    except Tag.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'Tag with code "{tag_code}" not found for PS {ps.name}')
                        )
                        continue
                    
                    # Find the snippet in clean text
                    snippet_positions = self._find_snippet_positions(ps.content_text, snippet_text)
                    
                    if not snippet_positions:
                        self.stdout.write(
                            self.style.WARNING(f'Snippet "{snippet_text}" not found in clean text for PS {ps.name}')
                        )
                        continue
                    
                    # Create annotation for each occurrence
                    for start_offset, end_offset in snippet_positions:
                        # Check if annotation already exists
                        existing = UnifiedAnnotation.objects.filter(
                            text_record=ps,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            tag=tag
                        ).first()
                        
                        if not existing and not dry_run:
                            UnifiedAnnotation.objects.create(
                                text_record=ps,
                                start_offset=start_offset,
                                end_offset=end_offset,
                                tag=tag,
                                annotation_type='tag',
                                created_by=user
                            )
                            annotations_created += 1
                        elif not existing and dry_run:
                            annotations_created += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error parsing annotation in PS {ps.name}: {str(e)}')
                )
                continue
        
        return annotations_created
    
    def _parse_qu_bracket_markup(self, qu, dry_run, user):
        """Parse QU answer bracket markup into annotations"""
        if not qu.answer:
            return 0
        
        annotations_created = 0
        
        # Pattern to match [object=Tag_CODE_INSTANCE]text[/object] and [object=PS_NAME]text[/object]
        tag_pattern = r'\[object=Tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        ps_pattern = r'\[object=PS_([^\]]+)\](.*?)\[/object\]'
        
        # Process tag annotations
        tag_matches = list(re.finditer(tag_pattern, qu.answer))
        for match in tag_matches:
            try:
                tag_code = match.group(1)
                instance = match.group(2)
                snippet_text = match.group(3)
                
                # Find the tag
                try:
                    tag = Tag.objects.get(id=tag_code)
                except Tag.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f'Tag with code "{tag_code}" not found for QU {qu.name}')
                    )
                    continue
                
                # Find the snippet in answer text
                snippet_positions = self._find_snippet_positions(qu.answer, snippet_text)
                
                if not snippet_positions:
                    self.stdout.write(
                        self.style.WARNING(f'Snippet "{snippet_text}" not found in answer for QU {qu.name}')
                    )
                    continue
                
                # Create annotation for each occurrence
                for start_offset, end_offset in snippet_positions:
                    # Check if annotation already exists
                    existing = QUAnnotation.objects.filter(
                        text_record=qu,
                        start_offset=start_offset,
                        end_offset=end_offset,
                        tag=tag
                    ).first()
                    
                    if not existing and not dry_run:
                        QUAnnotation.objects.create(
                            text_record=qu,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            tag=tag,
                            annotation_type='tag',
                            created_by=user
                        )
                        annotations_created += 1
                    elif not existing and dry_run:
                        annotations_created += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error parsing tag annotation in QU {qu.name}: {str(e)}')
                )
                continue
        
        # Process PS annotations (these would need a different approach since PS is not a Tag)
        # For now, we'll just log them
        ps_matches = list(re.finditer(ps_pattern, qu.answer))
        if ps_matches:
            self.stdout.write(
                self.style.WARNING(f'Found {len(ps_matches)} PS references in QU {qu.name} - these need special handling')
            )
        
        return annotations_created
    
    def _parse_tag_fileable_under_markup(self, tag, dry_run, user):
        """Parse Tag.fileable_under bracket markup into annotations"""
        if not tag.fileable_under:
            return 0
        
        annotations_created = 0
        
        # Pattern to match [object=Tag_CODE_INSTANCE]text[/object]
        pattern = r'\[object=Tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        
        matches = list(re.finditer(pattern, tag.fileable_under))
        
        for match in matches:
            try:
                tag_code = match.group(1)
                instance = match.group(2)
                snippet_text = match.group(3)
                
                # Find the referenced tag
                try:
                    referenced_tag = Tag.objects.get(id=tag_code)
                except Tag.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f'Referenced tag with code "{tag_code}" not found for tag {tag.code}')
                    )
                    continue
                
                # Find the snippet in clean text
                content_text = self._extract_content_text(tag.fileable_under)
                snippet_positions = self._find_snippet_positions(content_text, snippet_text)
                
                if not snippet_positions:
                    self.stdout.write(
                        self.style.WARNING(f'Snippet "{snippet_text}" not found in clean text for tag {tag.code}')
                    )
                    continue
                
                # Create annotation for each occurrence
                for start_offset, end_offset in snippet_positions:
                    # Check if annotation already exists
                    existing = UnifiedAnnotation.objects.filter(
                        text_record=tag,
                        start_offset=start_offset,
                        end_offset=end_offset,
                        tag=referenced_tag
                    ).first()
                    
                    if not existing and not dry_run:
                        UnifiedAnnotation.objects.create(
                            text_record=tag,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            tag=referenced_tag,
                            annotation_type='tag',
                            created_by=user
                        )
                        annotations_created += 1
                    elif not existing and dry_run:
                        annotations_created += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error parsing annotation in tag {tag.code}: {str(e)}')
                )
                continue
        
        return annotations_created
    
    def _find_snippet_positions(self, text, snippet):
        """Find all positions of a snippet in text"""
        positions = []
        start = 0
        
        while True:
            pos = text.find(snippet, start)
            if pos == -1:
                break
            positions.append((pos, pos + len(snippet)))
            start = pos + 1
        
        return positions
