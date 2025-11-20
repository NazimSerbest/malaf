from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Tag, PS, QU
from core.services.qu_service import QUService


class QUServiceTestCase(TestCase):
    """Test cases for QUService"""
    
    def setUp(self):
        """Set up test environment"""
        self.service = QUService()
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpass'
        )
        
        # Create test tags
        self.tag1 = Tag.objects.create(
            code='001TEST',
            name='Test Tag 1',
            fileable_under='',
            rgb='#FF0000'
        )
        
        self.tag2 = Tag.objects.create(
            code='002TEST',
            name='Test Tag 2',
            fileable_under='',
            rgb='#00FF00'
        )
        
        # Create test PS records
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Some text without tags'
        )
        
        self.ps2 = PS.objects.create(
            name='PS002',
            content_text='Text with [object=Tag_001TEST_1]001TEST tag[/object]'
        )
        
        # Create test QU records
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='QU text without tags'
        )
        
        self.qu2 = QU.objects.create(
            name='QU002',
            answer='QU text with [object=Tag_001TEST_1]001TEST tag[/object]'
        )
        
        self.qu3 = QU.objects.create(
            name='QU003',
            answer='Another QU text without tags'
        )
    
    def test_get_qu_records_no_filters(self):
        """Test getting QU records without filters"""
        records = self.service.get_qu_records()
        
        self.assertEqual(len(records), 3)
        self.assertIn(self.qu1, records)
        self.assertIn(self.qu2, records)
        self.assertIn(self.qu3, records)
    
    def test_get_qu_records_with_name_filter(self):
        """Test getting QU records with name filter"""
        filters = {'name': ['QU001', 'QU003']}
        records = self.service.get_qu_records(filters)
        
        self.assertEqual(len(records), 2)
        self.assertIn(self.qu1, records)
        self.assertIn(self.qu3, records)
        self.assertNotIn(self.qu2, records)
    
    def test_get_qu_records_with_answer_filter(self):
        """Test getting QU records with answer filter"""
        filters = {'answer': '001TEST'}
        records = self.service.get_qu_records(filters)
        
        self.assertEqual(len(records), 1)
        self.assertIn(self.qu2, records)
        self.assertNotIn(self.qu1, records)
        self.assertNotIn(self.qu3, records)
    
    def test_search_qu_by_hyperlink_tag(self):
        """Test searching QU records by tag hyperlink"""
        result = self.service.search_qu_by_hyperlink('tag', '001TEST')
        
        self.assertTrue(result['success'])
        self.assertEqual(len(result['qu_results']), 1)
        self.assertIn(self.qu2, result['qu_results'])
        # Note: tag_results will be empty because we're searching for tag_001TEST_ pattern
        # which doesn't exist in tag names or fileable_under fields
        self.assertIsInstance(result['tag_results'], list)
        self.assertEqual(len(result['ps_results']), 1)
        self.assertIn(self.ps2, result['ps_results'])
    
    def test_search_qu_by_hyperlink_qu(self):
        """Test searching QU records by QU hyperlink"""
        result = self.service.search_qu_by_hyperlink('qu', str(self.qu1.id))
        
        self.assertTrue(result['success'])
        # Should find QU records that reference this QU
        self.assertIsInstance(result['qu_results'], list)
        self.assertIsInstance(result['ps_results'], list)
        self.assertIsInstance(result['tag_results'], list)
    
    def test_update_qu_record_success(self):
        """Test successful QU record update"""
        result = self.service.update_qu_record(self.qu1.id, 'answer', 'Updated answer')
        
        self.assertTrue(result['success'])
        self.assertIn('updated successfully', result['message'])
        
        # Verify the update
        self.qu1.refresh_from_db()
        self.assertEqual(self.qu1.answer, 'Updated answer')
    
    def test_update_qu_record_not_found(self):
        """Test QU record update with non-existent ID"""
        result = self.service.update_qu_record(99999, 'answer', 'Updated answer')
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])
    
    def test_save_inline_edit_answer(self):
        """Test saving inline edit for answer field"""
        new_answer = 'Answer with [object=Tag_002TEST_1]002TEST tag[/object]'
        result = self.service.save_inline_edit(self.qu1.id, 'answer', new_answer)
        
        self.assertTrue(result['success'])
        self.assertIn('html', result)
        self.assertIn('names_html', result)
        self.assertIn('object_count', result)
        
        # Verify the update
        self.qu1.refresh_from_db()
        self.assertEqual(self.qu1.answer, new_answer)
    
    def test_save_inline_edit_not_found(self):
        """Test saving inline edit for non-existent QU record"""
        result = self.service.save_inline_edit(99999, 'answer', 'New answer')
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])
    
    def test_get_qu_statistics(self):
        """Test getting QU statistics"""
        result = self.service.get_qu_statistics()
        
        self.assertTrue(result['success'])
        self.assertIn('statistics', result)
        
        stats = result['statistics']
        self.assertEqual(stats['total_qu'], 3)
        self.assertEqual(stats['qu_with_tags'], 1)
        self.assertEqual(stats['qu_without_tags'], 2)
        self.assertAlmostEqual(stats['percentage_tagged'], 33.33, places=1)
    
    def test_parse_hyperlinks_empty_text(self):
        """Test parsing hyperlinks with empty text"""
        text, objects = self.service._parse_hyperlinks('')
        
        self.assertEqual(text, '')
        self.assertEqual(objects, [])
    
    def test_parse_hyperlinks_no_tags(self):
        """Test parsing hyperlinks with text containing no tags"""
        text = 'Plain text without any tags'
        processed_text, objects = self.service._parse_hyperlinks(text)
        
        self.assertEqual(processed_text, text)
        self.assertEqual(objects, [])
    
    def test_parse_hyperlinks_with_tags(self):
        """Test parsing hyperlinks with text containing tags"""
        text = 'Text with [object=Tag_001TEST_1]001TEST tag[/object]'
        processed_text, objects = self.service._parse_hyperlinks(text)
        
        # The text should be processed and contain hyperlink spans
        self.assertNotEqual(processed_text, text)  # Should be processed
        self.assertIn('<span class="content-hyperlink"', processed_text)
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0]['name'], 'Test Tag 1')
        self.assertEqual(objects[0]['code'], '001TEST')
    
    def test_parse_hyperlinks_multiple_tags(self):
        """Test parsing hyperlinks with multiple tags"""
        text = 'Text with [object=Tag_001TEST_1|Tag_002TEST_1]multiple tags[/object]'
        processed_text, objects = self.service._parse_hyperlinks(text)
        
        # The text should be processed and contain hyperlink spans
        self.assertNotEqual(processed_text, text)  # Should be processed
        self.assertIn('<span class="content-hyperlink"', processed_text)
        self.assertEqual(len(objects), 2)
        
        # Check that both tags are included
        tag_names = [obj['name'] for obj in objects]
        self.assertIn('Test Tag 1', tag_names)
        self.assertIn('Test Tag 2', tag_names)
    
    def test_parse_hyperlinks_with_ps_reference(self):
        """Test parsing hyperlinks with PS reference"""
        text = f'Text with [object=PS_{self.ps1.id}_1]PS reference[/object]'
        processed_text, objects = self.service._parse_hyperlinks(text)
        
        self.assertNotEqual(processed_text, text)  # Should be processed
        self.assertIn('<span class="content-hyperlink"', processed_text)
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0]['name'], 'PS001')
        self.assertEqual(objects[0]['code'], str(self.ps1.id))
    
    def test_parse_hyperlinks_with_qu_reference(self):
        """Test parsing hyperlinks with QU reference"""
        text = f'Text with [object=QU_{self.qu1.id}_1]QU reference[/object]'
        processed_text, objects = self.service._parse_hyperlinks(text)
        
        self.assertNotEqual(processed_text, text)  # Should be processed
        self.assertIn('<span class="content-hyperlink"', processed_text)
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0]['name'], 'QU001')
        self.assertEqual(objects[0]['code'], str(self.qu1.id))
    
    def test_mix_colors_single_color(self):
        """Test mixing a single color"""
        colors = ['#FF0000']
        result = self.service._mix_colors(colors)
        
        self.assertEqual(result, '#FF0000')
    
    def test_mix_colors_multiple_colors(self):
        """Test mixing multiple colors"""
        colors = ['#FF0000', '#00FF00']  # Red and Green
        result = self.service._mix_colors(colors)
        
        # Should be a mix of red and green (yellow-ish)
        self.assertNotEqual(result, '#FF0000')
        self.assertNotEqual(result, '#00FF00')
        self.assertTrue(result.startswith('#'))
        self.assertEqual(len(result), 7)
    
    def test_mix_colors_empty_list(self):
        """Test mixing colors with empty list"""
        colors = []
        result = self.service._mix_colors(colors)
        
        self.assertEqual(result, '#666666')  # Default gray
