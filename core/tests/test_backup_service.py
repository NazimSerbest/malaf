import os
import tempfile
import shutil
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.conf import settings
from core.services.backup_service import BackupService


class BackupServiceTestCase(TestCase):
    """Test cases for BackupService"""
    
    def setUp(self):
        """Set up test environment"""
        self.temp_dir = tempfile.mkdtemp()
        self.backup_service = BackupService(backup_dir=self.temp_dir)
        
        # Create a mock database file
        self.mock_db_path = os.path.join(self.temp_dir, 'test_db.sqlite3')
        with open(self.mock_db_path, 'w') as f:
            f.write('test database content')
    
    def tearDown(self):
        """Clean up test environment"""
        shutil.rmtree(self.temp_dir)
    
    @patch('core.services.backup_service.settings')
    def test_create_manual_backup_success(self, mock_settings):
        """Test successful backup creation"""
        mock_settings.DATABASES = {
            'default': {'NAME': self.mock_db_path}
        }
        
        result = self.backup_service.create_manual_backup()
        
        self.assertTrue(result['success'])
        self.assertIn('backup_filename', result)
        self.assertIn('backup_path', result)
        self.assertIn('timestamp', result)
        
        # Check that backup file was created
        backup_files = os.listdir(self.temp_dir)
        backup_files = [f for f in backup_files if f.endswith('.sqlite3.gz')]
        self.assertEqual(len(backup_files), 1)
    
    @patch('core.services.backup_service.settings')
    def test_create_manual_backup_failure(self, mock_settings):
        """Test backup creation failure"""
        mock_settings.DATABASES = {
            'default': {'NAME': '/nonexistent/path/db.sqlite3'}
        }
        
        result = self.backup_service.create_manual_backup()
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_get_backup_list_empty(self):
        """Test getting backup list when no backups exist"""
        backups = self.backup_service.get_backup_list()
        self.assertEqual(backups, [])
    
    def test_get_backup_list_with_backups(self):
        """Test getting backup list with existing backups"""
        # Create some mock backup files
        backup_files = [
            'malaf_db_20240101_120000.sqlite3.gz',
            'malaf_db_20240102_120000.sqlite3.gz'
        ]
        
        for filename in backup_files:
            file_path = os.path.join(self.temp_dir, filename)
            with open(file_path, 'w') as f:
                f.write('mock backup content')
        
        backups = self.backup_service.get_backup_list()
        
        self.assertEqual(len(backups), 2)
        self.assertIn('filename', backups[0])
        self.assertIn('path', backups[0])
        self.assertIn('size', backups[0])
        self.assertIn('created', backups[0])
        self.assertIn('modified', backups[0])
    
    @patch('core.services.backup_service.settings')
    def test_restore_backup_success(self, mock_settings):
        """Test successful backup restoration"""
        mock_settings.DATABASES = {
            'default': {'NAME': self.mock_db_path}
        }
        
        # Create a mock backup file with proper gzip content
        backup_filename = 'malaf_db_20240101_120000.sqlite3.gz'
        backup_path = os.path.join(self.temp_dir, backup_filename)
        
        # Create a proper gzipped file
        import gzip
        with gzip.open(backup_path, 'wb') as gz_file:
            gz_file.write(b'mock backup content')
        
        result = self.backup_service.restore_backup(backup_filename)
        
        self.assertTrue(result['success'])
        self.assertIn('restored_from', result)
        self.assertIn('current_backup', result)
    
    def test_restore_backup_file_not_found(self):
        """Test backup restoration with non-existent file"""
        result = self.backup_service.restore_backup('nonexistent_backup.sqlite3.gz')
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_delete_backup_success(self):
        """Test successful backup deletion"""
        # Create a mock backup file
        backup_filename = 'malaf_db_20240101_120000.sqlite3.gz'
        backup_path = os.path.join(self.temp_dir, backup_filename)
        
        with open(backup_path, 'w') as f:
            f.write('mock backup content')
        
        result = self.backup_service.delete_backup(backup_filename)
        
        self.assertTrue(result['success'])
        self.assertIn('deleted_file', result)
        
        # Check that file was actually deleted
        self.assertFalse(os.path.exists(backup_path))
    
    def test_delete_backup_file_not_found(self):
        """Test backup deletion with non-existent file"""
        result = self.backup_service.delete_backup('nonexistent_backup.sqlite3.gz')
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_ensure_backup_dir_creates_directory(self):
        """Test that backup directory is created if it doesn't exist"""
        # Create a new backup service with non-existent directory
        non_existent_dir = os.path.join(self.temp_dir, 'new_backup_dir')
        backup_service = BackupService(backup_dir=non_existent_dir)
        
        # Directory should be created
        self.assertTrue(os.path.exists(non_existent_dir))
        
        # Clean up
        shutil.rmtree(non_existent_dir)
