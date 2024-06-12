import re
import logging
from typing import Dict, List, Any, Optional
from django.db import transaction
from django.contrib.auth import get_user_model
from core.models import PS, Tag, QU, UnifiedAnnotation, ImportExportLog

logger = logging.getLogger(__name__)

class DataMigrationService:
    """Service for migrating data from malaf_0.1 to malaf_0.2"""
    
    def __init__(self):
        self.User = get_user_model()
        self.migration_log = []
    
    def migrate_all_data(self, user=None) -> Dict[str, Any]:
        """Migrate all data from malaf_0.1 database to malaf_0.2"""
        results = {
            'ps_migrated': 0,
            'tags_migrated': 0,
            'qu_migrated': 0,
            'annotations_created': 0,
            'errors': [],
            'warnings': []
        }
        
        try:
            with transaction.atomic():
                # Step 1: Migrate PS records
                logger.info("Starting PS migration...")
                ps_results = self._migrate_ps_records(user)
                results['ps_migrated'] = ps_results['migrated']
                results['errors'].extend(ps_results['errors'])
                results['warnings'].extend(ps_results['warnings'])
                
                # Step 2: Migrate Tag records
                logger.info("Starting Tag migration...")
                tag_results = self._migrate_tag_records(user)
                results['tags_migrated'] = tag_results['migrated']
                results['errors'].extend(tag_results['errors'])
                results['warnings'].extend(tag_results['warnings'])
                
                # Step 3: Migrate QU records
                logger.info("Starting QU migration...")
                qu_results = self._migrate_qu_records(user)
                results['qu_migrated'] = qu_results['migrated']
                results['errors'].extend(qu_results['errors'])
                results['warnings'].extend(qu_results['warnings'])
                
                # Step 4: Parse bracket markup and create annotations
                logger.info("Starting annotation creation...")
                annotation_results = self._create_annotations_from_brackets(user)
                results['annotations_created'] = annotation_results['created']
                results['errors'].extend(annotation_results['errors'])
                results['warnings'].extend(annotation_results['warnings'])
                
                # Step 5: Log migration
                self._log_migration(results, user)
                
        except Exception as e:
            logger.error(f"Migration failed: {str(e)}")
            results['errors'].append(f"Migration failed: {str(e)}")
            raise
        
        return results
    
    def _migrate_ps_records(self, user=None) -> Dict[str, Any]:
        """Migrate PS records and extract clean text"""
        results = {'migrated': 0, 'errors': [], 'warnings': []}
        
        for ps in PS.objects.all():
            try:
                # Extract clean text from content_text
                content_text = self._extract_content_text(ps.content_text)
                
                # Update PS record with clean text
                ps.content_text = content_text
                ps.save()
                
                results['migrated'] += 1
                logger.info(f"Migrated PS record: {ps.name}")
                
            except Exception as e:
                error_msg = f"Failed to migrate PS {ps.name}: {str(e)}"
                results['errors'].append(error_msg)
                logger.error(error_msg)
        
        return results
    
    def _migrate_tag_records(self, user=None) -> Dict[str, Any]:
        """Migrate Tag records (no changes needed, just count)"""
        results = {'migrated': 0, 'errors': [], 'warnings': []}
        
        # Tags don't need migration, just count them
        results['migrated'] = Tag.objects.count()
        logger.info(f"Tag records ready: {results['migrated']}")
        
        return results
    
    def _migrate_qu_records(self, user=None) -> Dict[str, Any]:
        """Migrate QU records (no changes needed, just count)"""
        results = {'migrated': 0, 'errors': [], 'warnings': []}
        
        # QU records don't need migration, just count them
        results['migrated'] = QU.objects.count()
        logger.info(f"QU records ready: {results['migrated']}")
        
        return results
    
    def _create_annotations_from_brackets(self, user=None) -> Dict[str, Any]:
        """Parse bracket markup and create annotations"""
        results = {'created': 0, 'errors': [], 'warnings': []}
        
        for ps in PS.objects.filter(content_text__isnull=False).exclude(content_text=''):
            try:
                annotations_created = self._parse_bracket_markup(ps, user)
                results['created'] += annotations_created
                logger.info(f"Created {annotations_created} annotations for PS: {ps.name}")
                
            except Exception as e:
                error_msg = f"Failed to parse brackets for PS {ps.name}: {str(e)}"
                results['errors'].append(error_msg)
                logger.error(error_msg)
        
        return results
    
    def _extract_content_text(self, content_text: str) -> str:
        """Extract clean text by removing all bracket markup"""
        if not content_text:
            return ""
        
        # Remove all [object=...]...[/object] patterns
        content_text = re.sub(r'\[object=[^\]]+\](.*?)\[/object\]', r'\1', content_text)
        
        # Clean up any remaining whitespace issues
        content_text = re.sub(r'\s+', ' ', content_text).strip()
        
        return content_text
    
    def _parse_bracket_markup(self, ps: PS, user=None) -> int:
        """Parse [object=Tag_CODE_INSTANCE]text[/object] markup into annotations"""
        if not ps.content_text or not ps.content_text:
            return 0
        
        annotations_created = 0
        
        # Pattern to match [object=Tag_CODE_INSTANCE]text[/object]
        pattern = r'\[object=Tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        
        matches = list(re.finditer(pattern, ps.content_text))
        
        for match in matches:
            try:
                tag_code = match.group(1)
                instance = match.group(2)
                snippet_text = match.group(3)
                
                # Find the tag
                try:
                    tag = Tag.objects.get(id=tag_code)
                except Tag.DoesNotExist:
                    logger.warning(f"Tag with code '{tag_code}' not found for PS {ps.name}")
                    continue
                
                # Find the snippet in clean text
                snippet_positions = self._find_snippet_positions(ps.content_text, snippet_text)
                
                if not snippet_positions:
                    logger.warning(f"Snippet '{snippet_text}' not found in clean text for PS {ps.name}")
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
                    
                    if not existing:
                        UnifiedAnnotation.objects.create(
                            text_record=ps,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            tag=tag,
                            annotation_type='tag',
                            created_by=user
                        )
                        annotations_created += 1
                
            except Exception as e:
                logger.error(f"Error parsing annotation in PS {ps.name}: {str(e)}")
                continue
        
        return annotations_created
    
    def _find_snippet_positions(self, text: str, snippet: str) -> List[tuple]:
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
    
    def _log_migration(self, results: Dict[str, Any], user=None):
        """Log the migration results"""
        message = f"Migration completed: {results['ps_migrated']} PS, {results['tags_migrated']} Tags, {results['qu_migrated']} QU, {results['annotations_created']} Annotations"
        
        if results['errors']:
            message += f" with {len(results['errors'])} errors"
        
        if results['warnings']:
            message += f" with {len(results['warnings'])} warnings"
        
        ImportExportLog.objects.create(
            user=user,
            action='import',
            status='success' if not results['errors'] else 'error',
            message=message,
            details=f"Migration results: {results}"
        )
    
    def validate_migration(self) -> Dict[str, Any]:
        """Validate that all data was migrated correctly"""
        validation_results = {
            'ps_validation': self._validate_ps_migration(),
            'annotation_validation': self._validate_annotation_migration(),
            'overall_status': 'success'
        }
        
        # Check for any validation failures
        for validation in validation_results.values():
            if isinstance(validation, dict) and validation.get('status') == 'error':
                validation_results['overall_status'] = 'error'
        
        return validation_results
    
    def _validate_ps_migration(self) -> Dict[str, Any]:
        """Validate PS migration"""
        results = {'status': 'success', 'errors': [], 'warnings': []}
        
        # Check that all PS records have content_text
        ps_without_clean = PS.objects.filter(content_text__isnull=True).exclude(content_text='')
        if ps_without_clean.exists():
            results['warnings'].append(f"{ps_without_clean.count()} PS records without content_text")
        
        # Check that content_text doesn't contain bracket markup
        ps_with_brackets = PS.objects.filter(content_text__regex=r'\[object=')
        if ps_with_brackets.exists():
            results['errors'].append(f"{ps_with_brackets.count()} PS records still contain bracket markup")
            results['status'] = 'error'
        
        return results
    
    def _validate_annotation_migration(self) -> Dict[str, Any]:
        """Validate annotation migration"""
        results = {'status': 'success', 'errors': [], 'warnings': []}
        
        # Check that annotations match original bracket markup
        for ps in PS.objects.filter(content_text__isnull=False).exclude(content_text=''):
            original_annotations = self._count_bracket_annotations(ps.content_text)
            new_annotations = ps.annotations.count()
            
            if original_annotations != new_annotations:
                results['warnings'].append(
                    f"PS {ps.name}: {original_annotations} original vs {new_annotations} new annotations"
                )
        
        return results
    
    def _count_bracket_annotations(self, content_text: str) -> int:
        """Count the number of bracket annotations in text"""
        if not content_text:
            return 0
        
        pattern = r'\[object=Tag_[^_]+_\d+\].*?\[/object\]'
        matches = re.findall(pattern, content_text)
        return len(matches)
