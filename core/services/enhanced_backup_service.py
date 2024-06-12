"""
Enhanced backup service with selective table backup support
"""
import os
import shutil
import gzip
import sqlite3
import tempfile
from datetime import datetime
from django.conf import settings
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class EnhancedBackupService:
    """Enhanced service for handling database backup operations with selective table support"""
    
    def __init__(self, backup_dir='backups'):
        self.backup_dir = backup_dir
        self._ensure_backup_dir()
        
        # Table backup configuration
        self.daily_backup_tables = [
            'core_unifiedannotation',
            'core_qu', 
            'core_tag'
        ]
        
        self.monthly_backup_tables = [
            'core_ps',
            'core_ps2'
        ]
    
    def _ensure_backup_dir(self):
        """Ensure backup directory exists"""
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)
    
    def create_full_backup(self):
        """Create a full database backup"""
        try:
            # Get database path
            db_path = settings.DATABASES['default']['NAME']
            
            # Validate database file exists and is accessible
            if not os.path.exists(db_path):
                raise FileNotFoundError(f"Database file not found: {db_path}")
            
            if not os.access(db_path, os.R_OK):
                raise PermissionError(f"Database file not readable: {db_path}")
            
            # Check available disk space (require at least 2x database size)
            db_size = os.path.getsize(db_path)
            backup_dir_stat = os.statvfs(self.backup_dir)
            available_space = backup_dir_stat.f_frsize * backup_dir_stat.f_bavail
            
            if available_space < db_size * 2:
                raise OSError(f"Insufficient disk space. Required: {db_size * 2} bytes, Available: {available_space} bytes")
            
            # Create timestamped backup filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f'malaf_db_full_{timestamp}.sqlite3.gz'
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            # Create compressed backup with progress tracking
            logger.info(f"Starting full backup creation: {backup_path}")
            with open(db_path, 'rb') as db_file:
                with gzip.open(backup_path, 'wb') as gz_file:
                    shutil.copyfileobj(db_file, gz_file)
            
            # Verify backup was created successfully
            if not os.path.exists(backup_path):
                raise OSError("Backup file was not created successfully")
            
            backup_size = os.path.getsize(backup_path)
            if backup_size == 0:
                os.remove(backup_path)
                raise OSError("Backup file is empty")
            
            logger.info(f"Full backup created successfully: {backup_path} ({backup_size} bytes)")
            return {
                'success': True,
                'backup_path': backup_path,
                'backup_filename': backup_filename,
                'timestamp': timestamp,
                'backup_size': backup_size,
                'original_size': db_size,
                'backup_type': 'full'
            }
            
        except Exception as e:
            logger.error(f"Full backup creation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def create_selective_backup(self, tables=None):
        """Create a selective backup of specified tables"""
        try:
            if tables is None:
                tables = self.daily_backup_tables
            
            # Get database path
            db_path = settings.DATABASES['default']['NAME']
            
            # Validate database file exists and is accessible
            if not os.path.exists(db_path):
                raise FileNotFoundError(f"Database file not found: {db_path}")
            
            if not os.access(db_path, os.R_OK):
                raise PermissionError(f"Database file not readable: {db_path}")
            
            # Create timestamped backup filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            tables_str = '_'.join(tables).replace('core_', '')
            backup_filename = f'malaf_db_selective_{tables_str}_{timestamp}.sqlite3.gz'
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            # Create temporary database for selective backup
            with tempfile.NamedTemporaryFile(suffix='.sqlite3', delete=False) as temp_db:
                temp_db_path = temp_db.name
            
            try:
                # Create new database with schema for selected tables
                with sqlite3.connect(db_path) as source_conn:
                    with sqlite3.connect(temp_db_path) as temp_conn:
                        # Get schema for selected tables
                        for table in tables:
                            cursor = source_conn.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}'")
                            schema = cursor.fetchone()
                            if schema and schema[0]:
                                temp_conn.execute(schema[0])
                        
                        # Copy data for selected tables
                        for table in tables:
                            logger.info(f"Backing up table: {table}")
                            source_conn.execute(f"ATTACH DATABASE '{temp_db_path}' AS temp_db")
                            source_conn.execute(f"INSERT INTO temp_db.{table} SELECT * FROM {table}")
                            source_conn.execute("DETACH DATABASE temp_db")
                
                # Create compressed backup
                logger.info(f"Starting selective backup creation: {backup_path}")
                with open(temp_db_path, 'rb') as temp_file:
                    with gzip.open(backup_path, 'wb') as gz_file:
                        shutil.copyfileobj(temp_file, gz_file)
                
                # Verify backup was created successfully
                if not os.path.exists(backup_path):
                    raise OSError("Backup file was not created successfully")
                
                backup_size = os.path.getsize(backup_path)
                if backup_size == 0:
                    os.remove(backup_path)
                    raise OSError("Backup file is empty")
                
                logger.info(f"Selective backup created successfully: {backup_path} ({backup_size} bytes)")
                return {
                    'success': True,
                    'backup_path': backup_path,
                    'backup_filename': backup_filename,
                    'timestamp': timestamp,
                    'backup_size': backup_size,
                    'backup_type': 'selective',
                    'tables': tables
                }
                
            finally:
                # Clean up temporary file
                if os.path.exists(temp_db_path):
                    os.remove(temp_db_path)
            
        except Exception as e:
            logger.error(f"Selective backup creation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def create_smart_backup(self):
        """Create a daily full backup"""
        return self.create_full_backup()
    
    def get_backup_list(self, backup_type=None):
        """Get list of available backups, optionally filtered by type"""
        try:
            if not os.path.exists(self.backup_dir):
                return []
            
            backups = []
            for filename in os.listdir(self.backup_dir):
                if filename.endswith('.sqlite3.gz'):
                    # Determine backup type from filename
                    if 'full' in filename:
                        file_type = 'full'
                    elif 'selective' in filename:
                        file_type = 'selective'
                    else:
                        file_type = 'legacy'
                    
                    # Filter by type if specified
                    if backup_type and file_type != backup_type:
                        continue
                    
                    file_path = os.path.join(self.backup_dir, filename)
                    stat = os.stat(file_path)
                    backups.append({
                        'filename': filename,
                        'path': file_path,
                        'size': stat.st_size,
                        'created': datetime.fromtimestamp(stat.st_ctime),
                        'modified': datetime.fromtimestamp(stat.st_mtime),
                        'type': file_type
                    })
            
            # Sort by creation time, newest first
            backups.sort(key=lambda x: x['created'], reverse=True)
            return backups
            
        except Exception as e:
            logger.error(f"Failed to get backup list: {str(e)}")
            return []
    
    def cleanup_old_backups(self, retention_days=7):
        """Clean up old backup files based on retention policy"""
        try:
            if not os.path.exists(self.backup_dir):
                return {'success': True, 'deleted_count': 0}
            
            cutoff_time = datetime.now().timestamp() - (retention_days * 24 * 60 * 60)
            deleted_count = 0
            
            for filename in os.listdir(self.backup_dir):
                if filename.endswith('.sqlite3.gz'):
                    file_path = os.path.join(self.backup_dir, filename)
                    file_mtime = os.path.getmtime(file_path)
                    
                    if file_mtime < cutoff_time:
                        os.remove(file_path)
                        deleted_count += 1
                        logger.info(f"Deleted old backup: {filename}")
            
            logger.info(f"Cleanup completed: {deleted_count} old backups deleted")
            return {
                'success': True,
                'deleted_count': deleted_count,
                'retention_days': retention_days
            }
            
        except Exception as e:
            logger.error(f"Backup cleanup failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_backup_statistics(self):
        """Get statistics about backup files"""
        try:
            backups = self.get_backup_list()
            
            stats = {
                'total_backups': len(backups),
                'full_backups': len([b for b in backups if b['type'] == 'full']),
                'selective_backups': len([b for b in backups if b['type'] == 'selective']),
                'legacy_backups': len([b for b in backups if b['type'] == 'legacy']),
                'total_size': sum(b['size'] for b in backups),
                'oldest_backup': min(backups, key=lambda x: x['created'])['created'] if backups else None,
                'newest_backup': max(backups, key=lambda x: x['created'])['created'] if backups else None
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get backup statistics: {str(e)}")
            return {}
