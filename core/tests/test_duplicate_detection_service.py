import csv
import os
import tempfile
from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Tag, PS, QU
from core.services.duplicate_detection_service import DuplicateDetectionService


class DuplicateDetectionServiceTestCase(TestCase):
    """Test cases for DuplicateDetectionService"""
    
    def setUp(self):
        """Set up test environment"""
        self.service = DuplicateDetectionService()
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpass'
        )
        
        # Create test data
        self.tag1 = Tag.objects.create(
            code='001TEST',
            name='Test Tag 1',
            fileable_under='',
            rgb='#FF0000',
            url='http://example.com'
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
        
        # Create temporary directory for test CSV files
        self.temp_dir = tempfile.mkdtemp()
        
        # Create test CSV files
        self._create_test_csv_files()
    
    def tearDown(self):
        """Clean up test environment"""
        # Remove temporary directory and files
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def _create_test_csv_files(self):
        """Create test CSV files for testing"""
        # Create PS CSV file
        ps_file = os.path.join(self.temp_dir, 'PS_20250101_120000.csv')
        with open(ps_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=['name', 'content_text', 'editions', 'translations', 'commentaries'])
            writer.writeheader()
            writer.writerow({
                'name': 'PS001',  # Duplicate
                'content_text': 'Updated tagged text',
                'editions': 'Updated editions',
                'translations': 'Updated translations',
                'commentaries': 'Updated commentaries'
            })
            writer.writerow({
                'name': 'PS002',  # New
                'content_text': 'New PS text',
                'editions': 'New editions',
                'translations': 'New translations',
                'commentaries': 'New commentaries'
            })
        
        # Create Tag CSV file
        tag_file = os.path.join(self.temp_dir, 'Tag_20250101_120000.csv')
        with open(tag_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=['code', 'name', 'fileable_under', 'rgb', 'url'])
            writer.writeheader()
            writer.writerow({
                'code': '001TEST',  # Duplicate
                'name': 'Updated Test Tag 1',
                'fileable_under': 'Updated parent',
                'rgb': '#00FF00',
                'url': 'http://updated.com'
            })
            writer.writerow({
                'code': '002TEST',  # New
                'name': 'New Test Tag 2',
                'fileable_under': '',
                'rgb': '#0000FF',
                'url': 'http://new.com'
            })
        
        # Create QU CSV file
        qu_file = os.path.join(self.temp_dir, 'QU_20250101_120000.csv')
        with open(qu_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=['name', 'answer'])
            writer.writeheader()
            writer.writerow({
                'name': 'QU001',  # Duplicate
                'answer': 'Updated QU answer'
            })
            writer.writerow({
                'name': 'QU002',  # New
                'answer': 'New QU answer'
            })
    
    def test_scan_for_duplicates_success(self):
        """Test successful duplicate scanning"""
        result = self.service.scan_for_duplicates(self.temp_dir)
        
        self.assertTrue(result['success'])
        self.assertIn('duplicates', result)
        self.assertIn('total_duplicates', result)
        
        duplicates = result['duplicates']
        self.assertIn('ps', duplicates)
        self.assertIn('tag', duplicates)
        self.assertIn('qu', duplicates)
        
        # Should find duplicates for all models
        self.assertGreater(len(duplicates['ps']), 0)
        self.assertGreater(len(duplicates['tag']), 0)
        self.assertGreater(len(duplicates['qu']), 0)
        
        # Check PS duplicates
        ps_duplicates = duplicates['ps']
        self.assertEqual(len(ps_duplicates), 1)
        self.assertEqual(ps_duplicates[0]['csv_data']['name'], 'PS001')
        self.assertEqual(ps_duplicates[0]['existing_record']['name'], 'PS001')
        
        # Check Tag duplicates
        tag_duplicates = duplicates['tag']
        self.assertEqual(len(tag_duplicates), 1)
        self.assertEqual(tag_duplicates[0]['csv_data']['code'], '001TEST')
        self.assertEqual(tag_duplicates[0]['existing_record']['code'], '001TEST')
        
        # Check QU duplicates
        qu_duplicates = duplicates['qu']
        self.assertEqual(len(qu_duplicates), 1)
        self.assertEqual(qu_duplicates[0]['csv_data']['name'], 'QU001')
        self.assertEqual(qu_duplicates[0]['existing_record']['name'], 'QU001')
    
    def test_scan_for_duplicates_show_all_fields(self):
        """Test duplicate scanning with show_all_fields=True"""
        result = self.service.scan_for_duplicates(self.temp_dir, show_all_fields=True)
        
        self.assertTrue(result['success'])
        
        # Check that all fields are shown even if they match
        ps_duplicates = result['duplicates']['ps']
        if ps_duplicates:
            differences = ps_duplicates[0]['differences']
            self.assertIn('content_text', differences)
            self.assertIn('editions', differences)
            self.assertIn('translations', differences)
            self.assertIn('commentaries', differences)
    
    def test_scan_for_duplicates_show_all_fields_false(self):
        """Test duplicate scanning with show_all_fields=False"""
        result = self.service.scan_for_duplicates(self.temp_dir, show_all_fields=False)
        
        self.assertTrue(result['success'])
        
        # Check that only different fields are shown
        ps_duplicates = result['duplicates']['ps']
        if ps_duplicates:
            differences = ps_duplicates[0]['differences']
            for field, diff in differences.items():
                self.assertTrue(diff['has_difference'], f"Field {field} should have differences")
    
    def test_find_latest_csv(self):
        """Test finding latest CSV file"""
        # Create multiple CSV files with different timestamps
        old_file = os.path.join(self.temp_dir, 'PS_20240101_120000.csv')
        new_file = os.path.join(self.temp_dir, 'PS_20250101_120000.csv')
        
        with open(old_file, 'w') as f:
            f.write('old')
        with open(new_file, 'w') as f:
            f.write('new')
        
        result = self.service._find_latest_csv(self.temp_dir, 'PS')
        
        self.assertEqual(result, new_file)
    
    def test_find_latest_csv_no_files(self):
        """Test finding latest CSV file when no files exist"""
        result = self.service._find_latest_csv(self.temp_dir, 'NONEXISTENT')
        
        self.assertIsNone(result)
    
    def test_compare_ps_fields(self):
        """Test comparing PS fields"""
        csv_row = {
            'content_text': 'New tagged text',
            'editions': 'Some editions',  # Same as existing
            'translations': 'New translations',
            'commentaries': 'Some commentaries'  # Same as existing
        }
        
        differences = self.service._compare_ps_fields(csv_row, self.ps1, show_all_fields=True)
        
        self.assertIn('content_text', differences)
        self.assertIn('editions', differences)
        self.assertIn('translations', differences)
        self.assertIn('commentaries', differences)
        
        # Check that differences are correctly identified
        self.assertTrue(differences['content_text']['has_difference'])
        self.assertFalse(differences['editions']['has_difference'])
        self.assertTrue(differences['translations']['has_difference'])
        self.assertFalse(differences['commentaries']['has_difference'])
    
    def test_compare_tag_fields(self):
        """Test comparing Tag fields"""
        csv_row = {
            'name': 'New name',
            'fileable_under': '',  # Same as existing
            'rgb': 'New color',
            'url': 'http://example.com'  # Same as existing
        }
        
        differences = self.service._compare_tag_fields(csv_row, self.tag1, show_all_fields=True)
        
        self.assertIn('name', differences)
        self.assertIn('fileable_under', differences)
        self.assertIn('rgb', differences)
        self.assertIn('url', differences)
        
        # Check that differences are correctly identified
        self.assertTrue(differences['name']['has_difference'])
        self.assertFalse(differences['fileable_under']['has_difference'])
        self.assertTrue(differences['rgb']['has_difference'])
        self.assertFalse(differences['url']['has_difference'])
    
    def test_compare_qu_fields(self):
        """Test comparing QU fields"""
        csv_row = {
            'answer': 'New answer'
        }
        
        differences = self.service._compare_qu_fields(csv_row, self.qu1, show_all_fields=True)
        
        self.assertIn('answer', differences)
        self.assertTrue(differences['answer']['has_difference'])
    
    def test_perform_interactive_import_success(self):
        """Test successful interactive import"""
        update_choices = {
            'ps': {'1': True},  # Update first PS record
            'tag': {'1': True},  # Update first Tag record
            'qu': {'1': True}    # Update first QU record
        }
        
        field_choices = {
            'content_text': 'overwrite',
            'editions': 'append',
            'translations': 'skip'
        }
        
        result = self.service.perform_interactive_import(update_choices, field_choices, self.temp_dir)
        
        self.assertTrue(result['success'])
        self.assertIn('results', result)
        
        results = result['results']
        self.assertEqual(results['imported']['ps'], 1)  # PS002
        self.assertEqual(results['updated']['ps'], 1)   # PS001
        self.assertEqual(results['imported']['tag'], 1) # 002TEST
        self.assertEqual(results['updated']['tag'], 1)  # 001TEST
        self.assertEqual(results['imported']['qu'], 1)  # QU002
        self.assertEqual(results['updated']['qu'], 1)   # QU001
    
    def test_perform_interactive_import_no_updates(self):
        """Test interactive import with no updates"""
        update_choices = {}
        
        result = self.service.perform_interactive_import(update_choices, input_dir=self.temp_dir)
        
        self.assertTrue(result['success'])
        
        results = result['results']
        self.assertEqual(results['imported']['ps'], 1)  # PS002 (new)
        self.assertEqual(results['updated']['ps'], 0)   # No updates
        self.assertEqual(results['skipped']['ps'], 1)   # PS001 (already exists)
        self.assertEqual(results['imported']['tag'], 1) # 002TEST (new)
        self.assertEqual(results['updated']['tag'], 0)  # No updates
        self.assertEqual(results['skipped']['tag'], 1)  # 001TEST (already exists)
        self.assertEqual(results['imported']['qu'], 1)  # QU002 (new)
        self.assertEqual(results['updated']['qu'], 0)   # No updates
        self.assertEqual(results['skipped']['qu'], 1)   # QU001 (already exists)
    
    def test_update_ps_record_overwrite(self):
        """Test updating PS record with overwrite strategy"""
        csv_row = {
            'content_text': 'New text',
            'editions': 'New editions',
            'translations': 'New translations',
            'commentaries': 'New commentaries'
        }
        
        field_choices = {
            'content_text': 'overwrite',
            'editions': 'overwrite',
            'translations': 'overwrite',
            'commentaries': 'overwrite'
        }
        
        self.service._update_ps_record(self.ps1, csv_row, field_choices)
        
        self.ps1.refresh_from_db()
        self.assertEqual(self.ps1.content_text, 'New text')
        self.assertEqual(self.ps1.editions, 'New editions')
        self.assertEqual(self.ps1.translations, 'New translations')
        self.assertEqual(self.ps1.commentaries, 'New commentaries')
    
    def test_update_ps_record_append(self):
        """Test updating PS record with append strategy"""
        csv_row = {
            'content_text': 'Appended text',
            'editions': 'Appended editions'
        }
        
        field_choices = {
            'content_text': 'append',
            'editions': 'append'
        }
        
        self.service._update_ps_record(self.ps1, csv_row, field_choices)
        
        self.ps1.refresh_from_db()
        self.assertIn('Some tagged text', self.ps1.content_text)
        self.assertIn('Appended text', self.ps1.content_text)
        self.assertIn('Some editions', self.ps1.editions)
        self.assertIn('Appended editions', self.ps1.editions)
    
    def test_update_ps_record_skip(self):
        """Test updating PS record with skip strategy"""
        original_content_text = self.ps1.content_text
        original_editions = self.ps1.editions
        
        csv_row = {
            'content_text': 'Skipped text',
            'editions': 'Skipped editions'
        }
        
        field_choices = {
            'content_text': 'skip',
            'editions': 'skip'
        }
        
        self.service._update_ps_record(self.ps1, csv_row, field_choices)
        
        self.ps1.refresh_from_db()
        self.assertEqual(self.ps1.content_text, original_content_text)
        self.assertEqual(self.ps1.editions, original_editions)
