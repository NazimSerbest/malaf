"""
Service for backing up PS records before risky operations.
"""
import json
import os
from datetime import datetime
from typing import List, Dict, Any
import logging

from django.db import transaction
from core.models import PS

logger = logging.getLogger(__name__)


class PSBackupService:
    """Service to backup PS records before modifications."""
    
    def __init__(self, backup_dir: str = None):
        if backup_dir is None:
            backup_dir = os.path.join(os.getcwd(), 'backups', 'ps_backups')
        
        self.backup_dir = backup_dir
        os.makedirs(self.backup_dir, exist_ok=True)
        
    def backup_ps_records(self, ps_ids: List[int], operation_name: str = "ps_multiplication") -> str:
        """
        Backup PS records to a JSON file.
        
        Args:
            ps_ids: List of PS record IDs to backup
            operation_name: Name of the operation for the backup file
            
        Returns:
            Path to the backup file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{operation_name}_backup_{timestamp}.json"
        backup_path = os.path.join(self.backup_dir, backup_filename)
        
        try:
            # Get the PS records
            ps_records = PS.objects.filter(id__in=ps_ids)
            
            backup_data = {
                'operation': operation_name,
                'timestamp': timestamp,
                'record_count': len(ps_ids),
                'records': []
            }
            
            for ps in ps_records:
                record_data = {
                    'id': ps.id,
                    'name': ps.name,
                    'author': ps.author,
                    'title': ps.title,
                    'passage_level1': ps.passage_level1,
                    'passage_level1_number': ps.passage_level1_number,
                    'passage_level2': ps.passage_level2,
                    'passage_level2_number': ps.passage_level2_number,
                    'passage_level3': ps.passage_level3,
                    'passage_level3_number': ps.passage_level3_number,
                    'content_text': ps.content_text,
                    'source': ps.source,
                    'lang': ps.lang,
                    'date': ps.date,
                    'form': ps.form,
                }
                backup_data['records'].append(record_data)
            
            # Write backup to file
            with open(backup_path, 'w', encoding='utf-8') as f:
                json.dump(backup_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Backed up {len(ps_ids)} PS records to {backup_path}")
            return backup_path
            
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            raise
            
    def restore_ps_records(self, backup_path: str) -> Dict[str, int]:
        """
        Restore PS records from a backup file.
        
        Args:
            backup_path: Path to the backup file
            
        Returns:
            Dictionary with restoration statistics
        """
        try:
            with open(backup_path, 'r', encoding='utf-8') as f:
                backup_data = json.load(f)
            
            stats = {
                'restored': 0,
                'errors': 0,
                'skipped': 0
            }
            
            with transaction.atomic():
                for record_data in backup_data['records']:
                    try:
                        ps_id = record_data['id']
                        
                        # Check if record still exists
                        if PS.objects.filter(id=ps_id).exists():
                            # Update existing record
                            ps = PS.objects.get(id=ps_id)
                            for field, value in record_data.items():
                                if field != 'id' and hasattr(ps, field):
                                    setattr(ps, field, value)
                            ps.save()
                            stats['restored'] += 1
                        else:
                            # Create new record
                            PS.objects.create(**record_data)
                            stats['restored'] += 1
                            
                    except Exception as e:
                        logger.error(f"Error restoring PS record {record_data.get('id', 'unknown')}: {e}")
                        stats['errors'] += 1
            
            logger.info(f"Restoration completed: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Error restoring from backup {backup_path}: {e}")
            raise
            
    def list_backups(self) -> List[Dict[str, Any]]:
        """List all available backup files."""
        backups = []
        
        try:
            for filename in os.listdir(self.backup_dir):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.backup_dir, filename)
                    stat = os.stat(filepath)
                    
                    backup_info = {
                        'filename': filename,
                        'filepath': filepath,
                        'size': stat.st_size,
                        'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                        'modified': datetime.fromtimestamp(stat.st_mtime).isoformat()
                    }
                    backups.append(backup_info)
            
            # Sort by creation time (newest first)
            backups.sort(key=lambda x: x['created'], reverse=True)
            return backups
            
        except Exception as e:
            logger.error(f"Error listing backups: {e}")
            return []
            
    def get_backup_info(self, backup_path: str) -> Dict[str, Any]:
        """Get information about a specific backup file."""
        try:
            with open(backup_path, 'r', encoding='utf-8') as f:
                backup_data = json.load(f)
            
            return {
                'operation': backup_data.get('operation', 'unknown'),
                'timestamp': backup_data.get('timestamp', 'unknown'),
                'record_count': backup_data.get('record_count', 0),
                'file_size': os.path.getsize(backup_path)
            }
            
        except Exception as e:
            logger.error(f"Error reading backup info from {backup_path}: {e}")
            return {}
