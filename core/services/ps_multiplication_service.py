"""
Service for multiplying PS records by splitting them into line-based chunks.
"""
from typing import List, Dict, Any, Tuple
import logging
from django.db import transaction

from core.models import PS
from core.services.ps_backup_service import PSBackupService
from core.services.ps_line_splitting_service import PSLineSplittingService

logger = logging.getLogger(__name__)


class PSMultiplicationService:
    """Service to multiply PS records by splitting them into line-based chunks."""
    
    def __init__(self, lines_per_chunk: int = 25):
        self.lines_per_chunk = lines_per_chunk
        self.backup_service = PSBackupService()
        self.splitting_service = PSLineSplittingService(lines_per_chunk)
        self.stats = {
            'total_candidates': 0,
            'valid_candidates': 0,
            'records_backed_up': 0,
            'records_multiplied': 0,
            'new_records_created': 0,
            'original_records_deleted': 0,
            'errors': 0
        }
        
    def find_candidates(self) -> List[PS]:
        """Find PS records that meet the multiplication criteria."""
        candidates = PS.objects.filter(
            form='Verse',
            passage_level2__isnull=True
        ).exclude(
            passage_level1='Fragment'
        ).exclude(
            content_text__isnull=True
        ).exclude(
            content_text=''
        )
        
        return list(candidates)
        
    def analyze_candidates(self, candidates: List[PS]) -> List[Tuple[PS, Dict[str, Any]]]:
        """
        Analyze candidates to determine which can be split.
        
        Args:
            candidates: List of PS records to analyze
            
        Returns:
            List of tuples (ps_record, analysis_result)
        """
        valid_candidates = []
        
        for ps_record in candidates:
            # Validate criteria
            is_valid, reason = self.splitting_service.validate_splitting_criteria(ps_record)
            
            if is_valid:
                # Analyze for splitting
                analysis = self.splitting_service.analyze_ps_record(ps_record)
                if analysis['can_split']:
                    valid_candidates.append((ps_record, analysis))
                    logger.debug(f"Valid candidate: {ps_record.name} - {reason}")
                else:
                    logger.debug(f"Invalid candidate (cannot split): {ps_record.name} - {analysis['reason']}")
            else:
                logger.debug(f"Invalid candidate (criteria): {ps_record.name} - {reason}")
                
        return valid_candidates
        
    def multiply_ps_record(self, ps_record: PS, analysis: Dict[str, Any], dry_run: bool = False) -> Dict[str, Any]:
        """
        Multiply a single PS record by splitting it into chunks.
        
        Args:
            ps_record: PS record to multiply
            analysis: Analysis result from splitting service
            dry_run: If True, don't actually create/delete records
            
        Returns:
            Dictionary with operation results
        """
        result = {
            'original_id': ps_record.id,
            'original_name': ps_record.name,
            'chunks_created': 0,
            'new_record_ids': [],
            'success': False,
            'error': None
        }
        
        try:
            # Create chunk records data
            chunk_records_data = self.splitting_service.create_chunk_records_data(ps_record, analysis)
            
            if not chunk_records_data:
                result['error'] = 'No chunk records data created'
                return result
                
            if dry_run:
                result['chunks_created'] = len(chunk_records_data)
                result['success'] = True
                logger.info(f"DRY RUN: Would create {len(chunk_records_data)} chunks for {ps_record.name}")
                return result
                
            # Create new records in transaction
            with transaction.atomic():
                new_records = []
                for chunk_data in chunk_records_data:
                    new_ps = PS.objects.create(**chunk_data)
                    new_records.append(new_ps)
                    result['new_record_ids'].append(new_ps.id)
                    
                # Delete original record
                original_id = ps_record.id
                ps_record.delete()
                
                result['chunks_created'] = len(new_records)
                result['success'] = True
                
                logger.info(f"Multiplied {ps_record.name} into {len(new_records)} chunks, deleted original (ID: {original_id})")
                
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"Error multiplying PS record {ps_record.name}: {e}")
            
        return result
        
    def multiply_ps_records(self, ps_ids: List[int] = None, dry_run: bool = False, create_backup: bool = True) -> Dict[str, Any]:
        """
        Multiply PS records by splitting them into line-based chunks.
        
        Args:
            ps_ids: Specific PS IDs to multiply (if None, finds all candidates)
            dry_run: If True, don't actually modify records
            create_backup: If True, create backup before multiplication
            
        Returns:
            Dictionary with operation statistics
        """
        # Reset stats
        self.stats = {
            'total_candidates': 0,
            'valid_candidates': 0,
            'records_backed_up': 0,
            'records_multiplied': 0,
            'new_records_created': 0,
            'original_records_deleted': 0,
            'errors': 0
        }
        
        try:
            # Find candidates
            if ps_ids:
                candidates = PS.objects.filter(id__in=ps_ids)
            else:
                candidates = self.find_candidates()
                
            self.stats['total_candidates'] = len(candidates)
            logger.info(f"Found {len(candidates)} candidate records")
            
            # Analyze candidates
            valid_candidates = self.analyze_candidates(candidates)
            self.stats['valid_candidates'] = len(valid_candidates)
            logger.info(f"Found {len(valid_candidates)} valid candidates for multiplication")
            
            if not valid_candidates:
                logger.info("No valid candidates found for multiplication")
                return self.stats
                
            # Create backup if requested and not dry run
            backup_path = None
            if create_backup and not dry_run:
                candidate_ids = [ps.id for ps, _ in valid_candidates]
                backup_path = self.backup_service.backup_ps_records(candidate_ids, "ps_multiplication")
                self.stats['records_backed_up'] = len(candidate_ids)
                logger.info(f"Created backup: {backup_path}")
                
            # Multiply records
            for ps_record, analysis in valid_candidates:
                try:
                    result = self.multiply_ps_record(ps_record, analysis, dry_run)
                    
                    if result['success']:
                        self.stats['records_multiplied'] += 1
                        self.stats['new_records_created'] += result['chunks_created']
                        if not dry_run:
                            self.stats['original_records_deleted'] += 1
                    else:
                        self.stats['errors'] += 1
                        logger.error(f"Failed to multiply {ps_record.name}: {result['error']}")
                        
                except Exception as e:
                    self.stats['errors'] += 1
                    logger.error(f"Error processing {ps_record.name}: {e}")
                    
            # Add backup path to stats
            if backup_path:
                self.stats['backup_path'] = backup_path
                
            logger.info(f"Multiplication completed: {self.stats}")
            return self.stats
            
        except Exception as e:
            logger.error(f"Error in multiply_ps_records: {e}")
            self.stats['errors'] += 1
            raise
            
    def get_stats(self) -> Dict[str, Any]:
        """Get current operation statistics."""
        return self.stats.copy()
        
    def preview_multiplication(self, ps_id: int) -> Dict[str, Any]:
        """
        Preview what would happen if a PS record were multiplied.
        
        Args:
            ps_id: ID of PS record to preview
            
        Returns:
            Dictionary with preview information
        """
        try:
            ps_record = PS.objects.get(id=ps_id)
            
            # Validate criteria
            is_valid, reason = self.splitting_service.validate_splitting_criteria(ps_record)
            
            if not is_valid:
                return {
                    'valid': False,
                    'reason': reason,
                    'preview': None
                }
                
            # Analyze for splitting
            analysis = self.splitting_service.analyze_ps_record(ps_record)
            
            if not analysis['can_split']:
                return {
                    'valid': False,
                    'reason': analysis['reason'],
                    'preview': None
                }
                
            # Create preview data
            chunk_records_data = self.splitting_service.create_chunk_records_data(ps_record, analysis)
            
            preview = {
                'original_record': {
                    'id': ps_record.id,
                    'name': ps_record.name,
                    'author': ps_record.author,
                    'title': ps_record.title,
                    'passage_level1': ps_record.passage_level1,
                    'passage_level1_number': ps_record.passage_level1_number,
                    'line_count': analysis['line_count']
                },
                'chunks': []
            }
            
            for i, chunk_data in enumerate(chunk_records_data):
                chunk_preview = {
                    'chunk_number': i + 1,
                    'passage_level2': chunk_data['passage_level2'],
                    'passage_level2_number': chunk_data['passage_level2_number'],
                    'content_preview': chunk_data['content_text'][:200] + '...' if len(chunk_data['content_text']) > 200 else chunk_data['content_text'],
                    'content_length': len(chunk_data['content_text'])
                }
                preview['chunks'].append(chunk_preview)
                
            return {
                'valid': True,
                'reason': f"Can be split into {len(chunk_records_data)} chunks",
                'preview': preview
            }
            
        except PS.DoesNotExist:
            return {
                'valid': False,
                'reason': f"PS record with ID {ps_id} not found",
                'preview': None
            }
        except Exception as e:
            return {
                'valid': False,
                'reason': f"Error: {str(e)}",
                'preview': None
            }
