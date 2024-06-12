"""
Duplicate Detection Service - Handles duplicate detection for interactive import
"""

import logging
import csv
import os
import glob
from typing import Dict, Any, List, Optional
from django.conf import settings
from core.models import PS, PS2, Tag, QU

logger = logging.getLogger(__name__)


class DuplicateDetectionService:
    """Service for detecting duplicates during interactive import"""
    
    def __init__(self):
        pass
    
    def scan_for_duplicates(self, input_dir: str = 'imports', show_all_fields: bool = True) -> Dict[str, Any]:
        """Scan CSV files for potential duplicates"""
        try:
            duplicates = {
                'ps': [],
                'tag': [],
                'qu': []
            }
            
            # Scan PS duplicates
            ps_file = self._find_latest_csv(input_dir, 'PS')
            if ps_file and os.path.exists(ps_file):
                ps_duplicates = self._scan_ps_duplicates(ps_file, show_all_fields)
                duplicates['ps'] = ps_duplicates
            
            # Scan Tag duplicates
            tag_file = self._find_latest_csv(input_dir, 'Tag')
            if tag_file and os.path.exists(tag_file):
                tag_duplicates = self._scan_tag_duplicates(tag_file, show_all_fields)
                duplicates['tag'] = tag_duplicates
            
            # Scan QU duplicates
            qu_file = self._find_latest_csv(input_dir, 'QU')
            if qu_file and os.path.exists(qu_file):
                qu_duplicates = self._scan_qu_duplicates(qu_file, show_all_fields)
                duplicates['qu'] = qu_duplicates
            
            return {
                'success': True,
                'duplicates': duplicates,
                'total_duplicates': sum(len(dups) for dups in duplicates.values())
            }
            
        except Exception as e:
            logger.error(f"Duplicate scanning failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _find_latest_csv(self, directory: str, prefix: str) -> Optional[str]:
        """Find the latest CSV file with the given prefix"""
        if not os.path.exists(directory):
            return None
        csv_files = [f for f in os.listdir(directory) if f.startswith(prefix) and f.endswith('.csv')]
        if not csv_files:
            return None
        return os.path.join(directory, sorted(csv_files)[-1])
    
    def _scan_ps_duplicates(self, filepath: str, show_all_fields: bool) -> List[Dict[str, Any]]:
        """Scan PS CSV file for duplicates"""
        duplicates = []
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                name = row.get('name', '').strip()
                if not name:
                    continue
                
                # Check for existing PS record
                existing_ps = PS.objects.filter(name=name).first()
                
                if existing_ps:
                    duplicate_info = {
                        'row_num': row_num,
                        'csv_data': row,
                        'existing_record': {
                            'id': existing_ps.id,
                            'name': existing_ps.name,
                            'content_text': existing_ps.content_text,
                            'editions': existing_ps.editions,
                            'translations': existing_ps.translations,
                            'commentaries': existing_ps.commentaries
                        },
                        'differences': self._compare_ps_fields(row, existing_ps, show_all_fields)
                    }
                    duplicates.append(duplicate_info)
        
        return duplicates
    
    def _scan_tag_duplicates(self, filepath: str, show_all_fields: bool) -> List[Dict[str, Any]]:
        """Scan Tag CSV file for duplicates"""
        duplicates = []
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                code = row.get('code', '').strip()
                if not code:
                    continue
                
                # Check for existing Tag record
                existing_tag = Tag.objects.filter(code=code).first()
                
                if existing_tag:
                    duplicate_info = {
                        'row_num': row_num,
                        'csv_data': row,
                        'existing_record': {
                            'id': existing_tag.id,
                            'code': existing_tag.code,
                            'name': existing_tag.name,
                            'fileable_under': existing_tag.fileable_under,
                            'rgb': existing_tag.rgb,
                            'url': existing_tag.url
                        },
                        'differences': self._compare_tag_fields(row, existing_tag, show_all_fields)
                    }
                    duplicates.append(duplicate_info)
        
        return duplicates
    
    def _scan_qu_duplicates(self, filepath: str, show_all_fields: bool) -> List[Dict[str, Any]]:
        """Scan QU CSV file for duplicates"""
        duplicates = []
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                name = row.get('name', '').strip()
                if not name:
                    continue
                
                # Check for existing QU record
                existing_qu = QU.objects.filter(name=name).first()
                
                if existing_qu:
                    duplicate_info = {
                        'row_num': row_num,
                        'csv_data': row,
                        'existing_record': {
                            'id': existing_qu.id,
                            'name': existing_qu.name,
                            'answer': existing_qu.answer
                        },
                        'differences': self._compare_qu_fields(row, existing_qu, show_all_fields)
                    }
                    duplicates.append(duplicate_info)
        
        return duplicates
    
    def _compare_ps_fields(self, csv_row: Dict[str, str], existing_ps: PS, show_all_fields: bool) -> Dict[str, Any]:
        """Compare PS fields between CSV and existing record"""
        differences = {}
        
        # Handle PS fields (content_text, translations)
        ps_fields = ['content_text', 'translations']
        for field in ps_fields:
            csv_value = csv_row.get(field, '').strip()
            existing_value = getattr(existing_ps, field) or ''
            
            if csv_value != existing_value:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': True
                }
            elif show_all_fields:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': False
                }
        
        # Handle PS2 fields (editions, commentaries)
        from core.models import PS2
        ps2 = PS2.objects.filter(name=existing_ps.name).first()
        ps2_fields = ['editions', 'commentaries']
        for field in ps2_fields:
            csv_value = csv_row.get(field, '').strip()
            existing_value = getattr(ps2, field) or '' if ps2 else ''
            
            if csv_value != existing_value:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': True
                }
            elif show_all_fields:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': False
                }
        
        return differences
    
    def _compare_tag_fields(self, csv_row: Dict[str, str], existing_tag: Tag, show_all_fields: bool) -> Dict[str, Any]:
        """Compare Tag fields between CSV and existing record"""
        differences = {}
        
        fields_to_compare = ['name', 'fileable_under', 'rgb', 'url']
        
        for field in fields_to_compare:
            csv_value = csv_row.get(field, '').strip()
            existing_value = getattr(existing_tag, field) or ''
            
            if csv_value != existing_value:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': True
                }
            elif show_all_fields:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': False
                }
        
        return differences
    
    def _compare_qu_fields(self, csv_row: Dict[str, str], existing_qu: QU, show_all_fields: bool) -> Dict[str, Any]:
        """Compare QU fields between CSV and existing record"""
        differences = {}
        
        fields_to_compare = ['answer']
        
        for field in fields_to_compare:
            csv_value = csv_row.get(field, '').strip()
            existing_value = getattr(existing_qu, field) or ''
            
            if csv_value != existing_value:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': True
                }
            elif show_all_fields:
                differences[field] = {
                    'csv_value': csv_value,
                    'existing_value': existing_value,
                    'has_difference': False
                }
        
        return differences
    
    def perform_interactive_import(self, update_choices: Dict[str, Any], field_choices: Dict[str, Any] = None, input_dir: str = 'imports') -> Dict[str, Any]:
        """Perform interactive import based on user choices"""
        try:
            results = {
                'imported': {'ps': 0, 'tag': 0, 'qu': 0},
                'updated': {'ps': 0, 'tag': 0, 'qu': 0},
                'skipped': {'ps': 0, 'tag': 0, 'qu': 0},
                'errors': []
            }
            
            # Import PS records
            ps_results = self._import_ps_interactive(update_choices.get('ps', {}), field_choices, input_dir)
            results['imported']['ps'] = ps_results['imported']
            results['updated']['ps'] = ps_results['updated']
            results['skipped']['ps'] = ps_results['skipped']
            results['errors'].extend(ps_results['errors'])
            
            # Import Tag records
            tag_results = self._import_tag_interactive(update_choices.get('tag', {}), field_choices, input_dir)
            results['imported']['tag'] = tag_results['imported']
            results['updated']['tag'] = tag_results['updated']
            results['skipped']['tag'] = tag_results['skipped']
            results['errors'].extend(tag_results['errors'])
            
            # Import QU records
            qu_results = self._import_qu_interactive(update_choices.get('qu', {}), field_choices, input_dir)
            results['imported']['qu'] = qu_results['imported']
            results['updated']['qu'] = qu_results['updated']
            results['skipped']['qu'] = qu_results['skipped']
            results['errors'].extend(qu_results['errors'])
            
            return {
                'success': True,
                'results': results
            }
            
        except Exception as e:
            logger.error(f"Interactive import failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _import_ps_interactive(self, update_choices: Dict[str, Any], field_choices: Dict[str, Any] = None, input_dir: str = 'imports') -> Dict[str, Any]:
        """Import PS records interactively"""
        results = {'imported': 0, 'updated': 0, 'skipped': 0, 'errors': []}
        
        try:
            ps_file = self._find_latest_csv(input_dir, 'PS')
            if not ps_file:
                return results
            
            with open(ps_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                
                for row_num, row in enumerate(reader, 1):
                    try:
                        name = row.get('name', '').strip()
                        if not name:
                            continue
                        
                        existing_ps = PS.objects.filter(name=name).first()
                        
                        if existing_ps:
                            # Check if user chose to update this record
                            if str(row_num) in update_choices:
                                # Update existing record based on field choices
                                self._update_ps_record(existing_ps, row, field_choices)
                                results['updated'] += 1
                            else:
                                results['skipped'] += 1
                        else:
                            # Create new record
                            PS.objects.create(
                                name=name,
                                content_text=row.get('content_text', ''),
                                translations=row.get('translations', '')
                            )
                            # PS2 record will be created automatically by signals
                            # Update PS2 with editions and commentaries if provided
                            if row.get('editions') or row.get('commentaries'):
                                ps2, created = PS2.objects.get_or_create(name=name)
                                if row.get('editions'):
                                    ps2.editions = row.get('editions', '')
                                if row.get('commentaries'):
                                    ps2.commentaries = row.get('commentaries', '')
                                ps2.save()
                            results['imported'] += 1
                            
                    except Exception as e:
                        results['errors'].append(f"PS row {row_num}: {str(e)}")
                        
        except Exception as e:
            results['errors'].append(f"PS import error: {str(e)}")
        
        return results
    
    def _import_tag_interactive(self, update_choices: Dict[str, Any], field_choices: Dict[str, Any] = None, input_dir: str = 'imports') -> Dict[str, Any]:
        """Import Tag records interactively"""
        results = {'imported': 0, 'updated': 0, 'skipped': 0, 'errors': []}
        
        try:
            tag_file = self._find_latest_csv(input_dir, 'Tag')
            if not tag_file:
                return results
            
            with open(tag_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                
                for row_num, row in enumerate(reader, 1):
                    try:
                        code = row.get('code', '').strip()
                        if not code:
                            continue
                        
                        existing_tag = Tag.objects.filter(code=code).first()
                        
                        if existing_tag:
                            # Check if user chose to update this record
                            if str(row_num) in update_choices:
                                # Update existing record based on field choices
                                self._update_tag_record(existing_tag, row, field_choices)
                                results['updated'] += 1
                            else:
                                results['skipped'] += 1
                        else:
                            # Create new record
                            Tag.objects.create(
                                code=code,
                                name=row.get('name', ''),
                                fileable_under=row.get('fileable_under', ''),
                                rgb=row.get('rgb', ''),
                                url=row.get('url', '')
                            )
                            results['imported'] += 1
                            
                    except Exception as e:
                        results['errors'].append(f"Tag row {row_num}: {str(e)}")
                        
        except Exception as e:
            results['errors'].append(f"Tag import error: {str(e)}")
        
        return results
    
    def _import_qu_interactive(self, update_choices: Dict[str, Any], field_choices: Dict[str, Any] = None, input_dir: str = 'imports') -> Dict[str, Any]:
        """Import QU records interactively"""
        results = {'imported': 0, 'updated': 0, 'skipped': 0, 'errors': []}
        
        try:
            qu_file = self._find_latest_csv(input_dir, 'QU')
            if not qu_file:
                return results
            
            with open(qu_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                
                for row_num, row in enumerate(reader, 1):
                    try:
                        name = row.get('name', '').strip()
                        if not name:
                            continue
                        
                        existing_qu = QU.objects.filter(name=name).first()
                        
                        if existing_qu:
                            # Check if user chose to update this record
                            if str(row_num) in update_choices:
                                # Update existing record based on field choices
                                self._update_qu_record(existing_qu, row, field_choices)
                                results['updated'] += 1
                            else:
                                results['skipped'] += 1
                        else:
                            # Create new record
                            QU.objects.create(
                                name=name,
                                answer=row.get('answer', '')
                            )
                            results['imported'] += 1
                            
                    except Exception as e:
                        results['errors'].append(f"QU row {row_num}: {str(e)}")
                        
        except Exception as e:
            results['errors'].append(f"QU import error: {str(e)}")
        
        return results
    
    def _update_ps_record(self, ps: PS, csv_row: Dict[str, str], field_choices: Dict[str, Any] = None):
        """Update PS record based on field choices"""
        # Handle PS model fields
        ps_fields = ['content_text', 'translations']
        
        for field in ps_fields:
            if field_choices and field in field_choices:
                strategy = field_choices[field]
                csv_value = csv_row.get(field, '').strip()
                existing_value = getattr(ps, field) or ''
                
                if strategy == 'overwrite':
                    setattr(ps, field, csv_value)
                elif strategy == 'append':
                    if existing_value and csv_value:
                        setattr(ps, field, f"{existing_value}\n{csv_value}")
                    elif csv_value:
                        setattr(ps, field, csv_value)
                # 'skip' strategy does nothing
        
        ps.save()
        
        # Handle PS2 model fields (editions, commentaries)
        ps2_fields = ['editions', 'commentaries']
        if any(field_choices and field in field_choices for field in ps2_fields):
            ps2, created = PS2.objects.get_or_create(name=ps.name)
            
            for field in ps2_fields:
                if field_choices and field in field_choices:
                    strategy = field_choices[field]
                    csv_value = csv_row.get(field, '').strip()
                    existing_value = getattr(ps2, field) or ''
                    
                    if strategy == 'overwrite':
                        setattr(ps2, field, csv_value)
                    elif strategy == 'append':
                        if existing_value and csv_value:
                            setattr(ps2, field, f"{existing_value}\n{csv_value}")
                        elif csv_value:
                            setattr(ps2, field, csv_value)
                    # 'skip' strategy does nothing
            
            ps2.save()
    
    def _update_tag_record(self, tag: Tag, csv_row: Dict[str, str], field_choices: Dict[str, Any] = None):
        """Update Tag record based on field choices"""
        fields = ['name', 'fileable_under', 'rgb', 'url']
        
        for field in fields:
            if field_choices and field in field_choices:
                strategy = field_choices[field]
                csv_value = csv_row.get(field, '').strip()
                existing_value = getattr(tag, field) or ''
                
                if strategy == 'overwrite':
                    setattr(tag, field, csv_value)
                elif strategy == 'append':
                    if existing_value and csv_value:
                        setattr(tag, field, f"{existing_value}\n{csv_value}")
                    elif csv_value:
                        setattr(tag, field, csv_value)
                # 'skip' strategy does nothing
        
        tag.save()
    
    def _update_qu_record(self, qu: QU, csv_row: Dict[str, str], field_choices: Dict[str, Any] = None):
        """Update QU record based on field choices"""
        fields = ['answer']
        
        for field in fields:
            if field_choices and field in field_choices:
                strategy = field_choices[field]
                csv_value = csv_row.get(field, '').strip()
                existing_value = getattr(qu, field) or ''
                
                if strategy == 'overwrite':
                    setattr(qu, field, csv_value)
                elif strategy == 'append':
                    if existing_value and csv_value:
                        setattr(qu, field, f"{existing_value}\n{csv_value}")
                    elif csv_value:
                        setattr(qu, field, csv_value)
                # 'skip' strategy does nothing
        
        qu.save()
