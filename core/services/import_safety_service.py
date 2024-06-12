"""
Import Safety Service - Ensures data integrity during import operations
"""

import logging
from typing import Dict, Any, List, Tuple
from django.db import transaction, models
from django.core.exceptions import ValidationError
from core.models import PS, PS2

logger = logging.getLogger(__name__)


class ImportSafetyService:
    """Service for ensuring data integrity during import operations"""
    
    def __init__(self):
        self.pre_import_checks = []
        self.post_import_checks = []
    
    def validate_ps_ps2_integrity(self) -> Dict[str, Any]:
        """
        Validate that PS and PS2 records are properly synchronized
        """
        try:
            ps_count = PS.objects.count()
            ps2_count = PS2.objects.count()
            
            # Check for duplicates
            duplicates = PS2.objects.values('name').annotate(
                count=models.Count('name')
            ).filter(count__gt=1)
            
            # Check for orphaned PS2 records
            orphaned_ps2 = PS2.objects.exclude(
                name__in=PS.objects.values_list('name', flat=True)
            )
            
            # Check for PS records without PS2
            ps_without_ps2 = PS.objects.exclude(
                name__in=PS2.objects.values_list('name', flat=True)
            )
            
            is_valid = (
                ps_count == ps2_count and
                duplicates.count() == 0 and
                orphaned_ps2.count() == 0 and
                ps_without_ps2.count() == 0
            )
            
            return {
                'is_valid': is_valid,
                'ps_count': ps_count,
                'ps2_count': ps2_count,
                'duplicate_count': duplicates.count(),
                'orphaned_ps2_count': orphaned_ps2.count(),
                'ps_without_ps2_count': ps_without_ps2.count(),
                'errors': self._generate_integrity_errors(
                    duplicates, orphaned_ps2, ps_without_ps2
                )
            }
            
        except Exception as e:
            logger.error(f"Error validating PS-PS2 integrity: {str(e)}")
            return {
                'is_valid': False,
                'error': str(e)
            }
    
    def _generate_integrity_errors(self, duplicates, orphaned_ps2, ps_without_ps2) -> List[str]:
        """Generate human-readable error messages"""
        errors = []
        
        if duplicates.count() > 0:
            errors.append(f"Found {duplicates.count()} duplicate PS2 records")
        
        if orphaned_ps2.count() > 0:
            errors.append(f"Found {orphaned_ps2.count()} orphaned PS2 records")
        
        if ps_without_ps2.count() > 0:
            errors.append(f"Found {ps_without_ps2.count()} PS records without corresponding PS2")
        
        return errors
    
    def safe_import_ps_record(self, ps_data: Dict[str, Any], ps2_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Safely import a PS record with corresponding PS2 record
        """
        try:
            with transaction.atomic():
                # Validate input data
                if not ps_data.get('name'):
                    raise ValidationError("PS record must have a name")
                
                name = ps_data['name']
                
                # Check if PS record already exists
                existing_ps = PS.objects.filter(name=name).first()
                existing_ps2 = PS2.objects.filter(name=name).first()
                
                if existing_ps and existing_ps2:
                    # Update existing records
                    for field, value in ps_data.items():
                        if field != 'name' and hasattr(existing_ps, field):
                            setattr(existing_ps, field, value)
                    existing_ps.save()
                    
                    if ps2_data:
                        for field, value in ps2_data.items():
                            if field != 'name' and hasattr(existing_ps2, field):
                                setattr(existing_ps2, field, value)
                        existing_ps2.save()
                    
                    return {
                        'success': True,
                        'action': 'updated',
                        'ps_id': existing_ps.id,
                        'ps2_id': existing_ps2.id
                    }
                
                elif existing_ps and not existing_ps2:
                    # PS exists but PS2 doesn't - create PS2
                    ps2_record = PS2.objects.create(
                        name=name,
                        editions=ps2_data.get('editions', '') if ps2_data else '',
                        commentaries=ps2_data.get('commentaries', '') if ps2_data else ''
                    )
                    
                    # Update PS record
                    for field, value in ps_data.items():
                        if field != 'name' and hasattr(existing_ps, field):
                            setattr(existing_ps, field, value)
                    existing_ps.save()
                    
                    return {
                        'success': True,
                        'action': 'created_ps2',
                        'ps_id': existing_ps.id,
                        'ps2_id': ps2_record.id
                    }
                
                elif not existing_ps and existing_ps2:
                    # PS2 exists but PS doesn't - this is an error condition
                    raise ValidationError(f"PS2 record exists without corresponding PS record: {name}")
                
                else:
                    # Neither exists - create PS (PS2 will be created by signals)
                    ps_record = PS.objects.create(**ps_data)
                    
                    # Get the PS2 record created by signals
                    ps2_record = PS2.objects.filter(name=name).first()
                    
                    # Update PS2 with additional data if provided
                    if ps2_data and ps2_record:
                        if 'editions' in ps2_data:
                            ps2_record.editions = ps2_data['editions']
                        if 'commentaries' in ps2_data:
                            ps2_record.commentaries = ps2_data['commentaries']
                        ps2_record.save()
                    
                    return {
                        'success': True,
                        'action': 'created_both',
                        'ps_id': ps_record.id,
                        'ps2_id': ps2_record.id
                    }
                    
        except Exception as e:
            logger.error(f"Error in safe_import_ps_record: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def cleanup_duplicates(self) -> Dict[str, Any]:
        """
        Clean up duplicate PS2 records, keeping the first one
        """
        try:
            with transaction.atomic():
                from django.db.models import Count
                
                # Find duplicates
                duplicates = PS2.objects.values('name').annotate(
                    count=Count('name')
                ).filter(count__gt=1)
                
                deleted_count = 0
                for dup in duplicates:
                    name = dup['name']
                    ps2_records = PS2.objects.filter(name=name).order_by('id')
                    # Keep the first one, delete the rest
                    for ps2 in ps2_records[1:]:
                        ps2.delete()
                        deleted_count += 1
                
                return {
                    'success': True,
                    'deleted_count': deleted_count,
                    'duplicate_names': [dup['name'] for dup in duplicates]
                }
                
        except Exception as e:
            logger.error(f"Error cleaning up duplicates: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def cleanup_orphaned_ps2(self) -> Dict[str, Any]:
        """
        Clean up PS2 records that don't have corresponding PS records
        """
        try:
            with transaction.atomic():
                orphaned_ps2 = PS2.objects.exclude(
                    name__in=PS.objects.values_list('name', flat=True)
                )
                
                deleted_count = orphaned_ps2.count()
                orphaned_names = list(orphaned_ps2.values_list('name', flat=True))
                orphaned_ps2.delete()
                
                return {
                    'success': True,
                    'deleted_count': deleted_count,
                    'orphaned_names': orphaned_names
                }
                
        except Exception as e:
            logger.error(f"Error cleaning up orphaned PS2 records: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def create_missing_ps2_records(self) -> Dict[str, Any]:
        """
        Create PS2 records for PS records that don't have them
        """
        try:
            with transaction.atomic():
                ps_without_ps2 = PS.objects.exclude(
                    name__in=PS2.objects.values_list('name', flat=True)
                )
                
                created_count = 0
                created_names = []
                
                for ps_record in ps_without_ps2:
                    PS2.objects.create(
                        name=ps_record.name,
                        editions='',
                        commentaries=''
                    )
                    created_count += 1
                    created_names.append(ps_record.name)
                
                return {
                    'success': True,
                    'created_count': created_count,
                    'created_names': created_names
                }
                
        except Exception as e:
            logger.error(f"Error creating missing PS2 records: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def full_integrity_repair(self) -> Dict[str, Any]:
        """
        Perform a full integrity repair of PS/PS2 synchronization
        """
        try:
            results = {
                'duplicates_cleanup': self.cleanup_duplicates(),
                'orphaned_cleanup': self.cleanup_orphaned_ps2(),
                'missing_ps2_creation': self.create_missing_ps2_records(),
                'final_validation': self.validate_ps_ps2_integrity()
            }
            
            return {
                'success': True,
                'results': results
            }
            
        except Exception as e:
            logger.error(f"Error in full integrity repair: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
