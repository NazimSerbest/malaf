import io
import csv
from unittest.mock import Mock, patch
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from core.models import PS, Tag, QU, ImportExportLog
from core.services.import_export_service import ImportExportService


class ImportExportServiceTestCase(TestCase):
    """Test cases for ImportExportService"""
    
    def setUp(self):
        """Set up test environment"""
        self.service = ImportExportService()
        
        # Create test data
        self.tag1 = Tag.objects.create(
            code='001TEST',
            name='Test Tag 1',
            fileable_under='',
            rgb='#FF0000'
        )
        
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Some tagged text',
            editions='Some editions',
            translations='Some translations',
            commentaries='Some commentaries'
        )
        
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='QU answer text'
        )
    
    def test_export_to_csv_success(self):
        """Test successful CSV export"""
        result = self.service.export_to_csv('ps')
        
        self.assertTrue(result['success'])
        self.assertIn('csv_content', result)
        self.assertIn('filename', result)
        self.assertIn('record_count', result)
        
        # Check CSV content
        csv_content = result['csv_content']
        self.assertIn('name', csv_content)
        self.assertIn('content_text', csv_content)
        self.assertIn('PS001', csv_content)
        
        # Verify record count
        self.assertEqual(result['record_count'], 1)
    
    def test_export_to_csv_unsupported_model(self):
        """Test CSV export with unsupported model"""
        result = self.service.export_to_csv('unsupported_model')
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_export_to_csv_with_columns(self):
        """Test CSV export with specific columns"""
        columns = ['name', 'content_text']
        result = self.service.export_to_csv('ps', columns=columns)
        
        self.assertTrue(result['success'])
        
        # Check that only specified columns are included
        csv_content = result['csv_content']
        self.assertIn('name', csv_content)
        self.assertIn('content_text', csv_content)
        self.assertNotIn('editions', csv_content)
        self.assertNotIn('translations', csv_content)
        self.assertNotIn('commentaries', csv_content)
    
    def test_export_to_csv_with_queryset(self):
        """Test CSV export with custom queryset"""
        queryset = PS.objects.filter(name='PS001')
        result = self.service.export_to_csv('ps', queryset=queryset)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['record_count'], 1)
        
        # Test with empty queryset
        empty_queryset = PS.objects.filter(name='NONEXISTENT')
        result = self.service.export_to_csv('ps', queryset=empty_queryset)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['record_count'], 0)
    
    def test_import_from_csv_success(self):
        """Test successful CSV import"""
        # Create CSV content
        csv_content = "name,content_text\nPS002,New tagged text"
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.import_from_csv('ps', csv_file)
        
        self.assertTrue(result['success'])
        self.assertIn('records_created', result)
        self.assertIn('records_updated', result)
        self.assertIn('errors', result)
        
        # Check that record was created
        self.assertEqual(result['records_created'], 1)
        self.assertEqual(result['records_updated'], 0)
        
        # Verify record exists
        ps_record = PS.objects.get(name='PS002')
        self.assertEqual(ps_record.content_text, 'New tagged text')
    
    def test_import_from_csv_update_existing(self):
        """Test CSV import that updates existing record"""
        # Create CSV content with ID
        csv_content = f"id,name,content_text\n{self.ps1.id},PS001,Updated text"
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.import_from_csv('ps', csv_file)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['records_created'], 0)
        self.assertEqual(result['records_updated'], 1)
        
        # Check that record was updated
        self.ps1.refresh_from_db()
        self.assertEqual(self.ps1.content_text, 'Updated text')
    
    def test_import_from_csv_with_errors(self):
        """Test CSV import with errors"""
        # Create CSV content with invalid data
        csv_content = "name,content_text\n,Invalid record"  # Empty name
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.import_from_csv('ps', csv_file)
        
        self.assertTrue(result['success'])
        self.assertIn('errors', result)
        self.assertTrue(len(result['errors']) > 0)
    
    def test_import_from_csv_unsupported_model(self):
        """Test CSV import with unsupported model"""
        csv_file = SimpleUploadedFile(
            "test.csv",
            "name,value\nTest,Value".encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.import_from_csv('unsupported_model', csv_file)
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_export_columns_success(self):
        """Test successful column export"""
        columns = ['name', 'content_text']
        result = self.service.export_columns('ps', columns)
        
        self.assertTrue(result['success'])
        self.assertIn('csv_content', result)
        
        # Check that only specified columns are included
        csv_content = result['csv_content']
        self.assertIn('name', csv_content)
        self.assertIn('content_text', csv_content)
        self.assertNotIn('editions', csv_content)
    
    def test_export_columns_invalid_columns(self):
        """Test column export with invalid columns"""
        columns = ['name', 'invalid_column']
        result = self.service.export_columns('ps', columns)
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_export_without_hyperlinks(self):
        """Test export without hyperlinks"""
        # Create PS record with hyperlinks
        ps_with_links = PS.objects.create(
            name='PS003',
            content_text='Text with <a href="001TEST">link</a> and more text'
        )
        
        result = self.service.export_without_hyperlinks('ps')
        
        self.assertTrue(result['success'])
        self.assertIn('csv_content', result)
        
        # Check that hyperlinks were removed
        csv_content = result['csv_content']
        self.assertIn('link', csv_content)  # Link text should remain
        self.assertNotIn('<a href', csv_content)  # HTML tags should be removed
    
    def test_remove_hyperlinks(self):
        """Test hyperlink removal from text"""
        text_with_links = 'Text with <a href="001TEST">link</a> and <a href="http://example.com">external</a>'
        
        cleaned_text = self.service._remove_hyperlinks(text_with_links)
        
        self.assertEqual(cleaned_text, 'Text with link and external')
    
    def test_remove_hyperlinks_empty_text(self):
        """Test hyperlink removal with empty text"""
        self.assertEqual(self.service._remove_hyperlinks(''), '')
        self.assertEqual(self.service._remove_hyperlinks(None), None)
    
    def test_get_model_columns(self):
        """Test getting model columns"""
        columns = self.service.get_model_columns('ps')
        
        expected_columns = ['id', 'name', 'name_sort', 'content_text', 'editions', 'translations', 'commentaries']
        for col in expected_columns:
            self.assertIn(col, columns)
    
    def test_get_model_columns_unsupported_model(self):
        """Test getting columns for unsupported model"""
        columns = self.service.get_model_columns('unsupported_model')
        self.assertEqual(columns, [])
    
    def test_validate_csv_file_valid(self):
        """Test CSV file validation with valid file"""
        csv_content = "name,value\nTest,Value\nAnother,Value2"
        csv_file = SimpleUploadedFile(
            "test.csv",
            csv_content.encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.validate_csv_file(csv_file)
        
        self.assertTrue(result['valid'])
        self.assertIn('columns', result)
        self.assertIn('column_count', result)
        self.assertEqual(result['column_count'], 2)
    
    def test_validate_csv_file_invalid_extension(self):
        """Test CSV file validation with invalid extension"""
        csv_file = SimpleUploadedFile(
            "test.txt",
            "name,value\nTest,Value".encode('utf-8'),
            content_type='text/plain'
        )
        
        result = self.service.validate_csv_file(csv_file)
        
        self.assertFalse(result['valid'])
        self.assertIn('error', result)
    
    def test_validate_csv_file_too_large(self):
        """Test CSV file validation with file too large"""
        # Create a mock file that's too large
        csv_file = Mock()
        csv_file.name = 'test.csv'
        csv_file.size = 11 * 1024 * 1024  # 11MB
        csv_file.read.return_value = "name,value\nTest,Value".encode('utf-8')
        
        result = self.service.validate_csv_file(csv_file)
        
        self.assertFalse(result['valid'])
        self.assertIn('error', result)
    
    def test_validate_csv_file_empty(self):
        """Test CSV file validation with empty file"""
        csv_file = SimpleUploadedFile(
            "test.csv",
            "".encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.validate_csv_file(csv_file)
        
        self.assertFalse(result['valid'])
        self.assertIn('error', result)
    
    def test_validate_csv_file_header_only(self):
        """Test CSV file validation with header only"""
        csv_file = SimpleUploadedFile(
            "test.csv",
            "name,value".encode('utf-8'),
            content_type='text/csv'
        )
        
        result = self.service.validate_csv_file(csv_file)
        
        self.assertFalse(result['valid'])
        self.assertIn('error', result)
    
    @patch('core.services.import_export_service.ImportExportLog.objects.create')
    def test_log_operation(self, mock_create):
        """Test operation logging"""
        self.service._log_operation('export', 'ps', 5, ['name', 'content_text'])
        
        mock_create.assert_called_once_with(
            action='export',
            status='success',
            message='Export of 5 records from ps',
            details='Columns: name, content_text'
        )
    
    @patch('core.services.import_export_service.ImportExportLog.objects.create')
    def test_log_operation_without_columns(self, mock_create):
        """Test operation logging without columns"""
        self.service._log_operation('import', 'ps', 3)
        
        mock_create.assert_called_once_with(
            action='import',
            status='success',
            message='Import of 3 records from ps',
            details='Columns: All columns'
        )
