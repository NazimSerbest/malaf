import os
import shutil
import gzip
import sqlite3
from datetime import datetime
from django.conf import settings
from django.core.files.storage import default_storage
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class BackupService:
    """Service for handling database backup operations"""
    
    def __init__(self, backup_dir='backups'):
        self.backup_dir = backup_dir
        self._ensure_backup_dir()
    
    def _ensure_backup_dir(self):
        """Ensure backup directory exists"""
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)
    
    def create_manual_backup(self):
        """Create a manual backup of the database"""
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
            backup_filename = f'malaf_db_{timestamp}.sqlite3.gz'
            backup_path = os.path.join(self.backup_dir, backup_filename)
            
            # Create compressed backup with progress tracking
            logger.info(f"Starting backup creation: {backup_path}")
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
            
            logger.info(f"Manual backup created successfully: {backup_path} ({backup_size} bytes)")
            return {
                'success': True,
                'backup_path': backup_path,
                'backup_filename': backup_filename,
                'timestamp': timestamp,
                'backup_size': backup_size,
                'original_size': db_size
            }
            
        except Exception as e:
            logger.error(f"Backup creation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_backup_list(self):
        """Get list of available backups"""
        try:
            if not os.path.exists(self.backup_dir):
                return []
            
            backups = []
            for filename in os.listdir(self.backup_dir):
                if filename.endswith('.sqlite3.gz'):
                    file_path = os.path.join(self.backup_dir, filename)
                    stat = os.stat(file_path)
                    backups.append({
                        'filename': filename,
                        'path': file_path,
                        'size': stat.st_size,
                        'created': datetime.fromtimestamp(stat.st_ctime),
                        'modified': datetime.fromtimestamp(stat.st_mtime)
                    })
            
            # Sort by creation time, newest first
            backups.sort(key=lambda x: x['created'], reverse=True)
            return backups
            
        except Exception as e:
            logger.error(f"Failed to get backup list: {str(e)}")
            return []
    
    def restore_backup(self, backup_filename):
        """Restore database from backup"""
        try:
            backup_path = os.path.join(self.backup_dir, backup_filename)
            if not os.path.exists(backup_path):
                raise FileNotFoundError(f"Backup file not found: {backup_filename}")
            
            # Get database path
            db_path = settings.DATABASES['default']['NAME']
            
            # Create backup of current database before restore
            current_backup = self.create_manual_backup()
            if not current_backup['success']:
                raise Exception("Failed to create backup of current database")
            
            # Restore from backup
            with gzip.open(backup_path, 'rb') as gz_file:
                with open(db_path, 'wb') as db_file:
                    shutil.copyfileobj(gz_file, db_file)
            
            logger.info(f"Database restored from backup: {backup_filename}")
            return {
                'success': True,
                'restored_from': backup_filename,
                'current_backup': current_backup['backup_filename']
            }
            
        except Exception as e:
            logger.error(f"Backup restore failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def delete_backup(self, backup_filename):
        """Delete a backup file"""
        try:
            backup_path = os.path.join(self.backup_dir, backup_filename)
            if not os.path.exists(backup_path):
                raise FileNotFoundError(f"Backup file not found: {backup_filename}")
            
            os.remove(backup_path)
            logger.info(f"Backup deleted: {backup_filename}")
            return {
                'success': True,
                'deleted_file': backup_filename
            }
            
        except Exception as e:
            logger.error(f"Backup deletion failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def validate_backup(self, backup_filename):
        """Validate backup file integrity"""
        try:
            backup_path = os.path.join(self.backup_dir, backup_filename)
            if not os.path.exists(backup_path):
                raise FileNotFoundError(f"Backup file not found: {backup_filename}")
            
            # Check if file is a valid gzip file
            try:
                with gzip.open(backup_path, 'rb') as gz_file:
                    # Try to read a small amount to verify gzip integrity
                    gz_file.read(1024)
            except (gzip.BadGzipFile, OSError) as e:
                raise ValueError(f"Invalid gzip file: {str(e)}")
            
            # Check if it's a valid SQLite database
            try:
                with gzip.open(backup_path, 'rb') as gz_file:
                    with open('/tmp/backup_validation.sqlite3', 'wb') as temp_file:
                        shutil.copyfileobj(gz_file, temp_file)
                
                # Try to open as SQLite database
                conn = sqlite3.connect('/tmp/backup_validation.sqlite3')
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                tables = cursor.fetchall()
                conn.close()
                
                # Clean up temp file
                os.remove('/tmp/backup_validation.sqlite3')
                
                if not tables:
                    raise ValueError("Backup file does not contain valid SQLite tables")
                
            except sqlite3.Error as e:
                raise ValueError(f"Invalid SQLite database: {str(e)}")
            
            backup_size = os.path.getsize(backup_path)
            logger.info(f"Backup validation successful: {backup_filename} ({backup_size} bytes, {len(tables)} tables)")
            
            return {
                'success': True,
                'backup_filename': backup_filename,
                'backup_size': backup_size,
                'table_count': len(tables),
                'tables': [table[0] for table in tables]
            }
            
        except Exception as e:
            logger.error(f"Backup validation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def cleanup_old_backups(self, retention_days=30):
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
