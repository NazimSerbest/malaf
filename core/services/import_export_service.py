import csv
import io
import sys
import tempfile
import os
from typing import List, Dict, Any, Optional
from django.db import transaction
from django.core.files.uploadedfile import UploadedFile
from django.contrib import messages
from core.models import PS, Tag, QU, ImportExportLog
from core.services.cache_service import cache_service
import logging

logger = logging.getLogger(__name__)

# Increase CSV field size limit to handle large text fields
csv.field_size_limit(sys.maxsize)


class ImportExportService:
    """Service for handling CSV import/export operations"""
    
    def __init__(self):
        self.supported_models = {
            'ps': PS,
            'tag': Tag,
            'qu': QU
        }
    
    def export_to_csv(self, model_name: str, queryset=None, columns=None) -> Dict[str, Any]:
        """Export model data to CSV format with caching"""
        try:
            if model_name not in self.supported_models:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = self.supported_models[model_name]
            
            if queryset is None:
                queryset = model.objects.all()
            
            if columns is None:
                columns = [field.name for field in model._meta.fields]
            
            # Create cache key for this export
            cache_key = f"export_{model_name}_{hash(str(columns))}_{queryset.count()}"
            
            # Try to get from cache first
            cached_result = cache_service.get(cache_key, prefix="export")
            if cached_result:
                logger.info(f"Export cache HIT for {model_name}")
                return cached_result
            
            # Create CSV in memory
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow(columns)
            
            # Write data with batch processing for large datasets
            batch_size = 1000
            total_count = 0
            
            for i in range(0, queryset.count(), batch_size):
                batch = queryset[i:i + batch_size]
                for obj in batch:
                    row = []
                    for column in columns:
                        value = getattr(obj, column, '')
                        if value is None:
                            value = ''
                        row.append(str(value))
                    writer.writerow(row)
                total_count += len(batch)
            
            csv_content = output.getvalue()
            output.close()
            
            # Log export
            self._log_operation('export', model_name, total_count, columns)
            
            result = {
                'success': True,
                'csv_content': csv_content,
                'filename': f'{model_name}_export.csv',
                'record_count': total_count
            }
            
            # Cache the result for 30 minutes
            cache_service.set(cache_key, result, timeout=1800, prefix="export")
            
            return result
            
        except Exception as e:
            logger.error(f"Export failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def import_from_csv(self, model_name: str, csv_file: UploadedFile, 
                       columns: List[str] = None, skip_header: bool = True) -> Dict[str, Any]:
        """Import data from CSV file"""
        try:
            if model_name not in self.supported_models:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = self.supported_models[model_name]
            
            # Read CSV content
            content = csv_file.read().decode('utf-8')
            csv_reader = csv.reader(io.StringIO(content))
            
            if skip_header:
                header = next(csv_reader)  # Skip header row
                if columns is None:
                    columns = header
            
            records_created = 0
            records_updated = 0
            errors = []
            
            with transaction.atomic():
                for row_num, row in enumerate(csv_reader, start=2 if skip_header else 1):
                    try:
                        if not row or all(cell.strip() == '' for cell in row):
                            continue
                        
                        # Create or update record
                        if columns:
                            data = dict(zip(columns, row))
                        else:
                            # Use model field names
                            field_names = [field.name for field in model._meta.fields]
                            data = dict(zip(field_names, row))
                        
                        # Validate required fields based on model
                        if model_name == 'ps':
                            # PS requires (Author OR Title) + Passage_Level1_Number
                            has_author_or_title = (data.get('author', '').strip() or data.get('title', '').strip())
                            has_passage_level1_number = data.get('passage_level1_number', '').strip()
                            if not has_author_or_title:
                                errors.append(f"Row {row_num}: Either 'author' or 'title' is required")
                                continue
                            if not has_passage_level1_number:
                                errors.append(f"Row {row_num}: 'passage_level1_number' is required")
                                continue
                        elif model_name == 'ps2':
                            required_fields = ['author', 'title']  # PS2 requires author and title
                        else:
                            required_fields = ['name']  # Default for other models
                        
                        for field in required_fields:
                            if field in data and (not data[field] or data[field].strip() == ''):
                                errors.append(f"Row {row_num}: {field} is required but empty")
                                continue
                        
                        # Remove None values and empty strings
                        data = {k: v for k, v in data.items() if v is not None and v != ''}
                        
                        # Handle unique fields for update vs create
                        if hasattr(model, 'get_unique_fields'):
                            unique_fields = model.get_unique_fields()
                        else:
                            # Default unique fields
                            unique_fields = ['id']
                        
                        # Try to find existing record
                        existing_record = None
                        if 'id' in data and data['id']:
                            try:
                                existing_record = model.objects.get(id=data['id'])
                            except (model.DoesNotExist, ValueError):
                                pass
                        
                        if existing_record:
                            # Update existing record
                            for field, value in data.items():
                                if field != 'id' and hasattr(existing_record, field):
                                    setattr(existing_record, field, value)
                            existing_record.save()
                            records_updated += 1
                        else:
                            # Create new record - only include valid fields
                            valid_data = {}
                            for field, value in data.items():
                                if hasattr(model, field):
                                    valid_data[field] = value
                            
                            if valid_data:  # Only create if we have valid data
                                model.objects.create(**valid_data)
                                records_created += 1
                            
                    except Exception as e:
                        errors.append(f"Row {row_num}: {str(e)}")
                        logger.error(f"Import error at row {row_num}: {str(e)}")
            
            # Log import
            self._log_operation('import', model_name, records_created + records_updated, columns)
            
            return {
                'success': True,
                'records_created': records_created,
                'records_updated': records_updated,
                'errors': errors,
                'total_processed': len(list(csv.reader(io.StringIO(content)))) - (1 if skip_header else 0)
            }
            
        except Exception as e:
            logger.error(f"Import failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def export_columns(self, model_name: str, selected_columns: List[str]) -> Dict[str, Any]:
        """Export specific columns from a model"""
        try:
            if model_name not in self.supported_models:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = self.supported_models[model_name]
            
            # Validate columns exist
            valid_columns = [field.name for field in model._meta.fields]
            invalid_columns = [col for col in selected_columns if col not in valid_columns]
            if invalid_columns:
                raise ValueError(f"Invalid columns: {invalid_columns}")
            
            return self.export_to_csv(model_name, columns=selected_columns)
            
        except Exception as e:
            logger.error(f"Column export failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def export_without_hyperlinks(self, model_name: str) -> Dict[str, Any]:
        """Export data with hyperlinks removed"""
        try:
            if model_name not in self.supported_models:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = self.supported_models[model_name]
            queryset = model.objects.all()
            
            # Create CSV in memory with hyperlinks removed
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Get all field names
            field_names = [field.name for field in model._meta.fields]
            
            # Write header
            writer.writerow(field_names)
            
            # Write data with hyperlinks removed
            for obj in queryset:
                row = []
                for field_name in field_names:
                    value = getattr(obj, field_name, '')
                    if value is None:
                        value = ''
                    elif field_name in ['content_text', 'answer', 'editions', 'commentaries', 'translations']:
                        # Remove hyperlinks from text fields
                        value = self._remove_hyperlinks(str(value))
                    else:
                        value = str(value)
                    row.append(value)
                writer.writerow(row)
            
            csv_content = output.getvalue()
            output.close()
            
            # Log export
            self._log_operation('export', model_name, len(queryset), field_names)
            
            return {
                'success': True,
                'csv_content': csv_content,
                'filename': f'{model_name}_export_no_hyperlinks.csv',
                'record_count': len(queryset)
            }
            
        except Exception as e:
            logger.error(f"Export without hyperlinks failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _remove_hyperlinks(self, text: str) -> str:
        """Remove hyperlinks from text while preserving the link text"""
        if not text:
            return text
        
        import re
        # Remove hyperlink tags but keep the text content
        # Pattern: <a href="...">text</a> -> text
        pattern = r'<a\s+href="[^"]*"[^>]*>(.*?)</a>'
        return re.sub(pattern, r'\1', text)
    
    def _log_operation(self, operation_type: str, model_name: str, record_count: int, columns: List[str] = None):
        """Log import/export operations"""
        try:
            ImportExportLog.objects.create(
                action=operation_type,
                status='success',
                message=f"{operation_type.title()} of {record_count} records from {model_name}",
                details=f"Columns: {', '.join(columns) if columns else 'All columns'}"
            )
        except Exception as e:
            logger.error(f"Failed to log operation: {str(e)}")
    
    def get_model_columns(self, model_name: str) -> List[str]:
        """Get available columns for a model"""
        if model_name not in self.supported_models:
            return []
        
        model = self.supported_models[model_name]
        return [field.name for field in model._meta.fields]
    
    def validate_csv_file(self, csv_file: UploadedFile) -> Dict[str, Any]:
        """Validate CSV file before import"""
        try:
            if not csv_file.name.endswith('.csv'):
                return {
                    'valid': False,
                    'error': 'File must be a CSV file'
                }
            
            # Check file size (limit to 150MB)
            if csv_file.size > 150 * 1024 * 1024:
                return {
                    'valid': False,
                    'error': 'File size exceeds 150MB limit'
                }
            
            # Try to read first few lines
            content = csv_file.read().decode('utf-8')
            csv_reader = csv.reader(io.StringIO(content))
            
            try:
                header = next(csv_reader)
                if not header:
                    return {
                        'valid': False,
                        'error': 'CSV file appears to be empty'
                    }
                
                # Check if we can read at least one data row
                try:
                    next(csv_reader)
                except StopIteration:
                    return {
                        'valid': False,
                        'error': 'CSV file contains only header row'
                    }
                
                return {
                    'valid': True,
                    'columns': header,
                    'column_count': len(header)
                }
                
            except StopIteration:
                return {
                    'valid': False,
                    'error': 'CSV file appears to be empty'
                }
                
        except Exception as e:
            return {
                'valid': False,
                'error': f'File validation failed: {str(e)}'
            }
