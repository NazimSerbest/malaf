"""
Enhanced Import Service with progress tracking, validation, preview capabilities,
persistent file management, and multi-file batch processing
"""

import csv
import io
import sys
import tempfile
import os
import json
import re
import glob
import shutil
from typing import List, Dict, Any, Optional, Generator
from django.db import transaction
from django.core.files.uploadedfile import UploadedFile
from django.contrib import messages
from django.core.cache import cache
from django.utils import timezone
from django.conf import settings
from core.models import PS, PS2, Tag, QU, ImportExportLog, UnifiedAnnotation
from core.services.cache_service import cache_service
import logging

logger = logging.getLogger(__name__)

# Increase CSV field size limit to handle large text fields
csv.field_size_limit(sys.maxsize)


class EnhancedImportValidator:
    """Enhanced validation for import data"""
    
    def __init__(self):
        self.model_fields = {
            'ps': [field.name for field in PS._meta.fields],
            'tag': [field.name for field in Tag._meta.fields],
            'qu': [field.name for field in QU._meta.fields]
        }
    
    def validate_csv_structure(self, file_path: str, model_name: str) -> Dict[str, Any]:
        """Validate CSV structure against model requirements"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                headers = reader.fieldnames
                
                if not headers:
                    return {
                        'valid': False,
                        'error': 'CSV file has no headers'
                    }
                
                # Check for required fields
                required_fields = self._get_required_fields(model_name)
                missing_fields = [field for field in required_fields if field not in headers]
                
                if missing_fields:
                    return {
                        'valid': False,
                        'error': f'Missing required fields: {", ".join(missing_fields)}'
                    }
                
                # Check for invalid fields
                valid_fields = self.model_fields.get(model_name, [])
                invalid_fields = [field for field in headers if field not in valid_fields]
                
                return {
                    'valid': True,
                    'headers': headers,
                    'required_fields': required_fields,
                    'missing_fields': missing_fields,
                    'invalid_fields': invalid_fields,
                    'field_count': len(headers)
                }
                
        except Exception as e:
            return {
                'valid': False,
                'error': f'CSV structure validation failed: {str(e)}'
            }
    
    def validate_data_types(self, data: Dict[str, str], model_name: str) -> Dict[str, Any]:
        """Validate data types and constraints"""
        errors = []
        warnings = []
        
        # Validate name field (required for all models)
        if 'name' in data:
            name = data['name'].strip()
            if not name:
                errors.append('Name field cannot be empty')
            elif len(name) > 40:
                errors.append('Name field cannot exceed 40 characters')
            elif not re.match(r'^[a-zA-Z0-9_.\s()-]+$', name):
                errors.append('Name can only contain letters, numbers, hyphens, underscores, dots, spaces, and parentheses')
        
        # Model-specific validation
        if model_name == 'ps':
            if 'content_text' in data and data['content_text']:
                if len(data['content_text']) > 1000000:  # 1MB limit
                    warnings.append('Clean text is very large (>1MB)')
        
        elif model_name == 'tag':
            if 'code' in data:
                code = data['code'].strip()
                if not code:
                    errors.append('Tag code cannot be empty')
                elif len(code) > 50:
                    errors.append('Tag code cannot exceed 50 characters')
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def preview_import_data(self, file_path: str, limit: int = 10) -> Dict[str, Any]:
        """Preview first N rows of import data"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                headers = reader.fieldnames
                preview_rows = []
                
                for i, row in enumerate(reader):
                    if i >= limit:
                        break
                    preview_rows.append(row)
                
                return {
                    'success': True,
                    'headers': headers,
                    'preview_rows': preview_rows,
                    'total_previewed': len(preview_rows)
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _get_required_fields(self, model_name: str) -> List[str]:
        """Get required fields for a model"""
        required_fields = {
            'ps': ['name'],
            'tag': ['code', 'name'],
            'qu': ['name']
        }
        return required_fields.get(model_name, [])


class DataTransformer:
    """Transform data during import"""
    
    def __init__(self):
        self.transformations = {
            'trim_whitespace': self._trim_whitespace,
            'normalize_newlines': self._normalize_newlines,
            'clean_html': self._clean_html,
            'validate_encoding': self._validate_encoding
        }
    
    def apply_transformations(self, data: Dict[str, str], transformation_types: List[str]) -> Dict[str, str]:
        """Apply specified transformations to data"""
        transformed_data = data.copy()
        
        for field, value in transformed_data.items():
            if value:
                for transform_type in transformation_types:
                    if transform_type in self.transformations:
                        transformed_data[field] = self.transformations[transform_type](value)
        
        return transformed_data
    
    def _trim_whitespace(self, value: str) -> str:
        """Trim leading and trailing whitespace"""
        return value.strip()
    
    def _normalize_newlines(self, value: str) -> str:
        """Normalize different newline formats to \n"""
        return value.replace('\r\n', '\n').replace('\r', '\n')
    
    def _clean_html(self, value: str) -> str:
        """Remove HTML tags"""
        import re
        return re.sub(r'<[^>]+>', '', value)
    
    def _validate_encoding(self, value: str) -> str:
        """Ensure proper UTF-8 encoding"""
        try:
            return value.encode('utf-8').decode('utf-8')
        except UnicodeError:
            return value.encode('utf-8', errors='ignore').decode('utf-8')


class ImportProgressTracker:
    """Track import progress and provide real-time updates"""
    
    def __init__(self, import_id: str, total_records: int):
        self.import_id = import_id
        self.total_records = total_records
        self.processed_records = 0
        self.created_records = 0
        self.updated_records = 0
        self.skipped_records = 0
        self.errors = []
        self.start_time = None
        self.current_phase = "initializing"
    
    def start_import(self):
        """Start tracking import progress"""
        self.start_time = timezone.now()
        self.current_phase = "processing"
        self._update_cache()
    
    def update_progress(self, created: int = 0, updated: int = 0, skipped: int = 0, error: str = None):
        """Update import progress"""
        self.processed_records += 1
        self.created_records += created
        self.updated_records += updated
        self.skipped_records += skipped
        
        if error:
            self.errors.append({
                'record_number': self.processed_records,
                'error': error
            })
        
        self._update_cache()
    
    def complete_import(self):
        """Mark import as complete"""
        self.current_phase = "completed"
        self._update_cache()
    
    def get_progress(self) -> Dict[str, Any]:
        """Get current progress information"""
        progress_percentage = (self.processed_records / self.total_records * 100) if self.total_records > 0 else 0
        
        return {
            'import_id': self.import_id,
            'phase': self.current_phase,
            'total_records': self.total_records,
            'processed_records': self.processed_records,
            'created_records': self.created_records,
            'updated_records': self.updated_records,
            'skipped_records': self.skipped_records,
            'error_count': len(self.errors),
            'progress_percentage': round(progress_percentage, 2),
            'errors': self.errors[-10:] if self.errors else []  # Last 10 errors
        }
    
    def _update_cache(self):
        """Update progress in cache"""
        cache.set(f'import_progress_{self.import_id}', self.get_progress(), timeout=3600)


class PersistentFileManager:
    """Manages persistent file uploads and session-based workflows"""
    
    def __init__(self):
        self.upload_base_dir = os.path.join(settings.BASE_DIR, 'temp', 'upload')
        self.ensure_upload_directory()
    
    def ensure_upload_directory(self):
        """Ensure upload directory exists"""
        os.makedirs(self.upload_base_dir, exist_ok=True)
    
    def save_uploaded_files(self, files: List[UploadedFile], session_id: str) -> Dict[str, Any]:
        """Save uploaded files to persistent directory with session management"""
        session_dir = os.path.join(self.upload_base_dir, session_id)
        os.makedirs(session_dir, exist_ok=True)
        
        # Clean up any existing files in the session directory
        self.cleanup_session_files(session_id)
        
        saved_files = []
        for uploaded_file in files:
            if uploaded_file.name.endswith('.csv'):
                file_path = os.path.join(session_dir, uploaded_file.name)
                with open(file_path, 'wb+') as destination:
                    for chunk in uploaded_file.chunks():
                        destination.write(chunk)
                saved_files.append({
                    'path': file_path,
                    'name': uploaded_file.name,
                    'size': uploaded_file.size
                })
        
        return {
            'session_dir': session_dir,
            'files': saved_files,
            'file_count': len(saved_files)
        }
    
    def cleanup_session_files(self, session_id: str):
        """Clean up files for a specific session"""
        session_dir = os.path.join(self.upload_base_dir, session_id)
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
    
    def find_latest_csv(self, directory: str, model_name: str) -> Optional[str]:
        """Find the most recent CSV file for a given model"""
        pattern = os.path.join(directory, f'{model_name}_*.csv')
        files = glob.glob(pattern)
        if not files:
            return None
        # Return the most recent file (highest timestamp)
        return max(files, key=os.path.getctime)
    
    def get_session_files(self, session_id: str) -> List[Dict[str, Any]]:
        """Get list of files in a session directory"""
        session_dir = os.path.join(self.upload_base_dir, session_id)
        if not os.path.exists(session_dir):
            return []
        
        files = []
        for filename in os.listdir(session_dir):
            if filename.endswith('.csv'):
                file_path = os.path.join(session_dir, filename)
                files.append({
                    'name': filename,
                    'path': file_path,
                    'size': os.path.getsize(file_path),
                    'modified': os.path.getmtime(file_path)
                })
        
        return sorted(files, key=lambda x: x['modified'], reverse=True)


class MultiFileBatchProcessor:
    """Handles multi-file batch processing across different models"""
    
    def __init__(self, import_service):
        self.import_service = import_service
        self.file_manager = PersistentFileManager()
    
    def process_multiple_files(self, session_id: str, options: Dict[str, Any]) -> Dict[str, Any]:
        """Process multiple CSV files in batch"""
        session_dir = os.path.join(self.file_manager.upload_base_dir, session_id)
        if not os.path.exists(session_dir):
            return {
                'success': False,
                'error': 'Session directory not found'
            }
        
        results = {
            'ps': {'created': 0, 'updated': 0, 'skipped': 0, 'errors': []},
            'tag': {'created': 0, 'updated': 0, 'skipped': 0, 'errors': []},
            'qu': {'created': 0, 'updated': 0, 'skipped': 0, 'errors': []},
            'total_files_processed': 0
        }
        
        # Process each model type
        for model_name in ['ps', 'tag', 'qu']:
            csv_file = self.file_manager.find_latest_csv(session_dir, model_name.upper())
            if csv_file and os.path.exists(csv_file):
                try:
                    model_results = self.import_service._perform_import(
                        csv_file, model_name, options, None
                    )
                    results[model_name].update(model_results)
                    results['total_files_processed'] += 1
                except Exception as e:
                    results[model_name]['errors'].append(f"File processing error: {str(e)}")
        
        return {
            'success': True,
            'results': results
        }


class EnhancedImportService:
    """Enhanced import service with progress tracking, validation, preview, and persistent file management"""
    
    def __init__(self):
        self.validator = EnhancedImportValidator()
        self.transformer = DataTransformer()
        self.file_manager = PersistentFileManager()
        self.batch_processor = MultiFileBatchProcessor(self)
        self.supported_models = {
            'ps': PS,
            'tag': Tag,
            'qu': QU
        }
    
    def preview_import(self, file_path: str, model_name: str, preview_limit: int = 10) -> Dict[str, Any]:
        """Preview import data with validation"""
        try:
            # Validate CSV structure
            structure_validation = self.validator.validate_csv_structure(file_path, model_name)
            if not structure_validation['valid']:
                return {
                    'success': False,
                    'error': structure_validation['error']
                }
            
            # Get data preview
            preview_data = self.validator.preview_import_data(file_path, preview_limit)
            if not preview_data['success']:
                return {
                    'success': False,
                    'error': preview_data['error']
                }
            
            # Validate preview data
            validation_results = []
            for i, row in enumerate(preview_data['preview_rows']):
                validation = self.validator.validate_data_types(row, model_name)
                validation_results.append({
                    'row_number': i + 1,
                    'valid': validation['valid'],
                    'errors': validation['errors'],
                    'warnings': validation['warnings']
                })
            
            return {
                'success': True,
                'structure_validation': structure_validation,
                'preview_data': preview_data,
                'validation_results': validation_results,
                'summary': {
                    'total_rows_previewed': len(preview_data['preview_rows']),
                    'valid_rows': len([r for r in validation_results if r['valid']]),
                    'invalid_rows': len([r for r in validation_results if not r['valid']])
                }
            }
            
        except Exception as e:
            logger.error(f"Preview import failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def import_with_progress(self, file_path: str, model_name: str, options: Dict[str, Any]) -> Dict[str, Any]:
        """Import data with real-time progress tracking"""
        import uuid
        
        import_id = str(uuid.uuid4())
        
        try:
            # Count total records for progress tracking
            total_records = self._count_csv_records(file_path)
            
            # Initialize progress tracker
            progress_tracker = ImportProgressTracker(import_id, total_records)
            progress_tracker.start_import()
            
            # Perform import
            result = self._perform_import(file_path, model_name, options, progress_tracker)
            
            # Complete progress tracking
            progress_tracker.complete_import()
            
            return {
                'success': True,
                'import_id': import_id,
                'result': result,
                'progress': progress_tracker.get_progress()
            }
            
        except Exception as e:
            logger.error(f"Import with progress failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'import_id': import_id
            }
    
    def get_import_progress(self, import_id: str) -> Dict[str, Any]:
        """Get current import progress"""
        progress = cache.get(f'import_progress_{import_id}')
        if progress:
            return {
                'success': True,
                'progress': progress
            }
        else:
            return {
                'success': False,
                'error': 'Import progress not found or expired'
            }
    
    def _count_csv_records(self, file_path: str) -> int:
        """Count total records in CSV file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                return sum(1 for _ in reader)
        except Exception:
            return 0
    
    def _perform_import(self, file_path: str, model_name: str, options: Dict[str, Any], progress_tracker: ImportProgressTracker) -> Dict[str, Any]:
        """Perform the actual import with progress updates"""
        model = self.supported_models[model_name]
        results = {
            'created': 0,
            'updated': 0,
            'skipped': 0,
            'errors': []
        }
        
        # Apply transformations if specified
        transformations = options.get('transformations', [])
        
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    # Apply transformations
                    if transformations:
                        row = self.transformer.apply_transformations(row, transformations)
                    
                    # Validate data
                    validation = self.validator.validate_data_types(row, model_name)
                    if not validation['valid']:
                        error_msg = f"Row {row_num}: {', '.join(validation['errors'])}"
                        results['errors'].append(error_msg)
                        progress_tracker.update_progress(error=error_msg)
                        continue
                    
                    # Import record
                    import_result = self._import_single_record(model, row, options)
                    
                    if import_result['action'] == 'created':
                        results['created'] += 1
                        progress_tracker.update_progress(created=1)
                    elif import_result['action'] == 'updated':
                        results['updated'] += 1
                        progress_tracker.update_progress(updated=1)
                    else:
                        results['skipped'] += 1
                        progress_tracker.update_progress(skipped=1)
                    
                except Exception as e:
                    error_msg = f"Row {row_num}: {str(e)}"
                    results['errors'].append(error_msg)
                    progress_tracker.update_progress(error=error_msg)
                    logger.error(f"Error importing row {row_num}: {str(e)}")
        
        return results
    
    def _import_single_record(self, model, row: Dict[str, str], options: Dict[str, Any]) -> Dict[str, Any]:
        """Import a single record with duplicate handling"""
        # This is a simplified version - the full implementation would handle
        # all the complex duplicate detection and field strategies from the original system
        
        if model == PS:
            return self._import_ps_record(row, options)
        elif model == Tag:
            return self._import_tag_record(row, options)
        elif model == QU:
            return self._import_qu_record(row, options)
        
        return {'action': 'skipped', 'reason': 'Unknown model'}
    
    def _import_ps_record(self, row: Dict[str, str], options: Dict[str, Any]) -> Dict[str, Any]:
        """Import PS record with standoff annotation compatibility and PS2 relationship integrity"""
        name = row.get('name', '').strip()
        if not name:
            return {'action': 'skipped', 'reason': 'Missing name'}
        
        # Check for existing record
        existing_ps = PS.objects.filter(name=name).first()
        
        if existing_ps:
            # Handle duplicate based on options
            duplicate_strategy = options.get('duplicate_strategy', 'skip')
            
            if duplicate_strategy == 'skip':
                return {'action': 'skipped', 'reason': 'Duplicate exists'}
            elif duplicate_strategy == 'update':
                # Update existing record
                for field in ['content_text', 'name_sort', 'translations']:
                    if field in row and row[field]:
                        setattr(existing_ps, field, row[field])
                existing_ps.save()
                
                # Ensure corresponding PS2 record exists and update it
                try:
                    ps2, created = PS2.objects.get_or_create(name=name)
                    if row.get('editions'):
                        ps2.set_editions_text(row.get('editions', '') or '')
                    if row.get('commentaries'):
                        ps2.set_commentaries_text(row.get('commentaries', '') or '')
                    ps2.save()
                    
                    if created:
                        logger.info(f"Created new PS2 record for updated PS: {name}")
                    else:
                        logger.info(f"Updated existing PS2 record for PS: {name}")
                        
                except Exception as e:
                    logger.error(f"Failed to create/update PS2 record for updated PS {name}: {str(e)}")
                    # Don't fail the entire import, but log the error
                    return {'action': 'updated', 'record_id': existing_ps.id, 'warning': f'PS2 update failed: {str(e)}'}
                
                return {'action': 'updated', 'record_id': existing_ps.id}
        else:
            # Create new record
            ps = PS.objects.create(
                name=name,
                content_text=row.get('content_text', '') or None,
                name_sort=row.get('name_sort', '') or None,
                translations=row.get('translations', '') or None
            )
            
            # ALWAYS create corresponding PS2 record (every PS must have a PS2)
            try:
                ps2, created = PS2.objects.get_or_create(name=name)
                if row.get('editions'):
                    ps2.set_editions_text(row.get('editions', '') or '')
                if row.get('commentaries'):
                    ps2.set_commentaries_text(row.get('commentaries', '') or '')
                ps2.save()
                
                if created:
                    logger.info(f"Created new PS2 record for PS: {name}")
                else:
                    logger.info(f"Updated existing PS2 record for PS: {name}")
                    
            except Exception as e:
                logger.error(f"Failed to create/update PS2 record for PS {name}: {str(e)}")
                # Don't fail the entire import, but log the error
                return {'action': 'created', 'record_id': ps.id, 'warning': f'PS2 creation failed: {str(e)}'}
            
            return {'action': 'created', 'record_id': ps.id}
    
    def _import_tag_record(self, row: Dict[str, str], options: Dict[str, Any]) -> Dict[str, Any]:
        """Import Tag record"""
        code = row.get('code', '').strip()
        if not code:
            return {'action': 'skipped', 'reason': 'Missing code'}
        
        existing_tag = Tag.objects.filter(code=code).first()
        
        if existing_tag:
            duplicate_strategy = options.get('duplicate_strategy', 'skip')
            if duplicate_strategy == 'skip':
                return {'action': 'skipped', 'reason': 'Duplicate exists'}
            elif duplicate_strategy == 'update':
                for field in ['name', 'fileable_under', 'rgb', 'url']:
                    if field in row and row[field]:
                        setattr(existing_tag, field, row[field])
                existing_tag.save()
                return {'action': 'updated', 'record_id': existing_tag.id}
        else:
            tag = Tag.objects.create(
                code=code,
                name=row.get('name', ''),
                fileable_under=row.get('fileable_under', '') or None,
                rgb=row.get('rgb', '') or None,
                url=row.get('url', '') or None
            )
            return {'action': 'created', 'record_id': tag.id}
    
    def _import_qu_record(self, row: Dict[str, str], options: Dict[str, Any]) -> Dict[str, Any]:
        """Import QU record"""
        name = row.get('name', '').strip()
        if not name:
            return {'action': 'skipped', 'reason': 'Missing name'}
        
        existing_qu = QU.objects.filter(name=name).first()
        
        if existing_qu:
            duplicate_strategy = options.get('duplicate_strategy', 'skip')
            if duplicate_strategy == 'skip':
                return {'action': 'skipped', 'reason': 'Duplicate exists'}
            elif duplicate_strategy == 'update':
                if 'answer' in row and row['answer']:
                    existing_qu.answer = row['answer']
                    existing_qu.save()
                return {'action': 'updated', 'record_id': existing_qu.id}
        else:
            qu = QU.objects.create(
                name=name,
                answer=row.get('answer', '') or None
            )
            return {'action': 'created', 'record_id': qu.id}
    
    def save_uploaded_files(self, files: List[UploadedFile], session_id: str) -> Dict[str, Any]:
        """Save uploaded files to persistent directory"""
        return self.file_manager.save_uploaded_files(files, session_id)
    
    def get_session_files(self, session_id: str) -> List[Dict[str, Any]]:
        """Get list of files in a session directory"""
        return self.file_manager.get_session_files(session_id)
    
    def cleanup_session_files(self, session_id: str):
        """Clean up files for a specific session"""
        self.file_manager.cleanup_session_files(session_id)
    
    def find_latest_csv(self, directory: str, model_name: str) -> Optional[str]:
        """Find the most recent CSV file for a given model"""
        return self.file_manager.find_latest_csv(directory, model_name)
    
    def process_multiple_files(self, session_id: str, options: Dict[str, Any]) -> Dict[str, Any]:
        """Process multiple CSV files in batch"""
        return self.batch_processor.process_multiple_files(session_id, options)
    
    def simple_append_content(self, existing_content: str, new_content: str) -> str:
        """Simple append logic for basic content merging"""
        if not new_content.strip():
            return existing_content
        
        if existing_content.strip():
            return f"{existing_content}\n{new_content}"
        else:
            return new_content
    
    def append_with_options(self, existing_content: str, new_content: str, append_config: Dict[str, Any]) -> str:
        """Append content with configurable options (simple or toggle headers)"""
        append_mode = append_config.get('mode', 'simple')
        
        if append_mode == 'simple':
            return self.simple_append_content(existing_content, new_content)
        else:
            # Use the existing toggle header logic
            return self.append_with_toggle_headers(existing_content, new_content, append_config)
    
    def append_with_toggle_headers(self, existing_content: str, new_content: str, append_config: Dict[str, Any]) -> str:
        """Append new content with toggle headers at specified position"""
        if not new_content.strip():
            return existing_content
        
        # Get append configuration
        new_header = append_config.get('new_header', '')
        position = append_config.get('position', 'end')
        
        if not new_header.strip():
            # If no header specified, just append at the end
            if existing_content.strip():
                return f"{existing_content}\n{new_content}"
            else:
                return new_content
        
        # Create the new content with header
        header_content = f"#{new_header}:{new_content}"
        
        if not existing_content.strip():
            return header_content
        
        if position == 'end':
            return f"{existing_content}{header_content}"
        
        # Parse existing content to find headers
        headers = re.findall(r'#([^:]+):', existing_content)
        
        if position == 'before':
            before_header = append_config.get('before_header_contains', '')
            if before_header:
                for header in headers:
                    if before_header.lower() in header.lower():
                        # Insert before this header
                        pattern = f"#{re.escape(header)}:"
                        return re.sub(pattern, f"{header_content}#{header}:", existing_content)
        
        elif position == 'after':
            after_header = append_config.get('after_header_contains', '')
            if after_header:
                for header in headers:
                    if after_header.lower() in header.lower():
                        # Insert after this header
                        pattern = f"#{re.escape(header)}:([^#]*)"
                        return re.sub(pattern, f"#{header}:\\1{header_content}", existing_content)
        
        elif position == 'between':
            before_header = append_config.get('before_header_contains', '')
            after_header = append_config.get('after_header_contains', '')
            if before_header and after_header:
                # Find the position between the two headers
                for header in headers:
                    if before_header.lower() in header.lower():
                        pattern = f"#{re.escape(header)}:([^#]*)"
                        return re.sub(pattern, f"#{header}:\\1{header_content}", existing_content)
        
        # Fallback: append at the end
        return f"{existing_content}{header_content}"
