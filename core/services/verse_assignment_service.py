"""
Service for assigning verse values to PS records based on author-title mappings.
"""
from typing import Dict, Tuple
import logging
from django.db import transaction
from django.db.models import Q

from core.models import PS
from core.services.verse_mapping_service import VerseMappingService

logger = logging.getLogger(__name__)


class VerseAssignmentService:
    """Service to assign verse values to PS records."""
    
    def __init__(self, tlg_xml_path: str, phi_xml_path: str):
        self.verse_mapping = VerseMappingService()
        self.verse_mapping.load_verse_mappings(tlg_xml_path, phi_xml_path)
        self.stats = {
            'total_ps_records': 0,
            'matched_verse_works': 0,
            'updated_records': 0,
            'skipped_records': 0,
            'errors': 0
        }
        
    def assign_verse_values(self, dry_run: bool = False) -> Dict[str, int]:
        """
        Assign verse values to PS records based on author-title mappings.
        
        Args:
            dry_run: If True, don't actually update records, just count matches
            
        Returns:
            Dictionary with statistics about the operation
        """
        logger.info(f"Starting verse assignment {'(DRY RUN)' if dry_run else ''}...")
        
        # Reset stats
        self.stats = {
            'total_ps_records': 0,
            'matched_verse_works': 0,
            'updated_records': 0,
            'skipped_records': 0,
            'errors': 0
        }
        
        try:
            # Get all PS records that have both author and title
            ps_records = PS.objects.filter(
                Q(author__isnull=False) & ~Q(author=''),
                Q(title__isnull=False) & ~Q(title='')
            ).exclude(
                form='Verse'  # Skip records already marked as verse
            )
            
            self.stats['total_ps_records'] = ps_records.count()
            logger.info(f"Found {self.stats['total_ps_records']} PS records to process")
            
            if dry_run:
                # Just count matches without updating
                for ps_record in ps_records:
                    if self.verse_mapping.is_verse_work(ps_record.author, ps_record.title):
                        self.stats['matched_verse_works'] += 1
            else:
                # Actually update records
                with transaction.atomic():
                    for ps_record in ps_records:
                        try:
                            if self.verse_mapping.is_verse_work(ps_record.author, ps_record.title):
                                ps_record.form = 'Verse'
                                ps_record.save(update_fields=['form'])
                                self.stats['updated_records'] += 1
                                self.stats['matched_verse_works'] += 1
                                
                                if self.stats['updated_records'] % 100 == 0:
                                    logger.info(f"Updated {self.stats['updated_records']} records...")
                            else:
                                self.stats['skipped_records'] += 1
                                
                        except Exception as e:
                            logger.error(f"Error updating PS record {ps_record.id}: {e}")
                            self.stats['errors'] += 1
                            
        except Exception as e:
            logger.error(f"Error during verse assignment: {e}")
            raise
            
        logger.info(f"Verse assignment completed. Stats: {self.stats}")
        return self.stats
        
    def get_verse_works_count(self) -> int:
        """Get the number of verse works in the mapping."""
        return self.verse_mapping.get_verse_works_count()
        
    def get_stats(self) -> Dict[str, int]:
        """Get the current statistics."""
        return self.stats.copy()
        
    def validate_mapping(self) -> Dict[str, int]:
        """
        Validate the mapping by checking how many PS records would be affected.
        
        Returns:
            Dictionary with validation statistics
        """
        logger.info("Validating verse mapping...")
        
        # Count PS records that would be updated
        ps_records = PS.objects.filter(
            Q(author__isnull=False) & ~Q(author=''),
            Q(title__isnull=False) & ~Q(title='')
        ).exclude(form='Verse')
        
        total_records = ps_records.count()
        verse_matches = 0
        
        for ps_record in ps_records:
            if self.verse_mapping.is_verse_work(ps_record.author, ps_record.title):
                verse_matches += 1
                
        validation_stats = {
            'total_ps_records': total_records,
            'would_be_updated': verse_matches,
            'verse_works_in_mapping': self.get_verse_works_count()
        }
        
        logger.info(f"Validation complete: {validation_stats}")
        return validation_stats
