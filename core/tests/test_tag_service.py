from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Tag, PS, QU
from core.services.tag_service import TagService


class TagServiceTestCase(TestCase):
    """Test cases for TagService"""
    
    def setUp(self):
        """Set up test environment"""
        self.tag_service = TagService()
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpass'
        )
        
        # Create some test tags
        self.tag1 = Tag.objects.create(
            code='001TEST',
            name='Test Tag 1',
            fileable_under='',
            rgb='#FF0000',
            url='http://example.com'
        )
        
        self.tag2 = Tag.objects.create(
            code='002TEST',
            name='Test Tag 2',
            fileable_under='001TEST',
            rgb='#00FF00'
        )
        
        # Create test PS and QU records
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Some text with 001TEST tag'
        )
        
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='Some text with 001TEST tag'
        )
    
    def test_create_tag_success(self):
        """Test successful tag creation"""
        result = self.tag_service.create_tag(
            name='New Test Tag',
            code='003TEST',
            fileable_under='001TEST',
            rgb='#0000FF',
            url='http://new-example.com'
        )
        
        self.assertTrue(result['success'])
        self.assertIn('tag', result)
        self.assertIn('message', result)
        
        # Check that tag was actually created
        tag = Tag.objects.get(id='003TEST')
        self.assertEqual(tag.name, 'New Test Tag')
        self.assertEqual(tag.fileable_under, '001TEST')
        self.assertEqual(tag.rgb, '#0000FF')
        self.assertEqual(tag.url, 'http://new-example.com')
    
    def test_create_tag_with_generated_code(self):
        """Test tag creation with auto-generated code"""
        result = self.tag_service.create_tag(name='Auto Generated Tag')
        
        self.assertTrue(result['success'])
        self.assertIn('tag', result)
        
        # Check that code was generated
        tag = result['tag']
        self.assertTrue(tag.code.startswith('00'))
    
    def test_create_tag_duplicate_code(self):
        """Test tag creation with duplicate code"""
        result = self.tag_service.create_tag(
            name='Duplicate Tag',
            code='001TEST'  # Already exists
        )
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_update_tag_success(self):
        """Test successful tag update"""
        result = self.tag_service.update_tag(
            tag_id=self.tag1.id,
            name='Updated Tag Name',
            rgb='#FFFF00'
        )
        
        self.assertTrue(result['success'])
        self.assertIn('tag', result)
        self.assertIn('message', result)
        
        # Check that tag was actually updated
        self.tag1.refresh_from_db()
        self.assertEqual(self.tag1.name, 'Updated Tag Name')
        self.assertEqual(self.tag1.rgb, '#FFFF00')
    
    def test_update_tag_not_found(self):
        """Test tag update with non-existent tag"""
        result = self.tag_service.update_tag(
            tag_id=99999,
            name='Updated Name'
        )
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_update_tag_duplicate_code(self):
        """Test tag update with duplicate code"""
        result = self.tag_service.update_tag(
            tag_id=self.tag1.id,
            code='002TEST'  # Already exists
        )
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
    
    def test_delete_tag_success(self):
        """Test successful tag deletion"""
        # Create a tag with no references
        isolated_tag = Tag.objects.create(
            code='004ISOLATED',
            name='Isolated Tag'
        )
        
        result = self.tag_service.delete_tag(isolated_tag.id)
        
        self.assertTrue(result['success'])
        self.assertIn('message', result)
        
        # Check that tag was actually deleted
        self.assertFalse(Tag.objects.filter(code='004ISOLATED').exists())
    
    def test_delete_tag_with_references(self):
        """Test tag deletion with existing references"""
        result = self.tag_service.delete_tag(self.tag1.id)
        
        self.assertFalse(result['success'])
        self.assertIn('error', result)
        self.assertIn('references', result)
        
        # Check that tag was not deleted
        self.assertTrue(Tag.objects.filter(code='001TEST').exists())
    
    def test_search_tags(self):
        """Test tag search functionality"""
        # Search by name
        results = self.tag_service.search_tags('Test Tag 1')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].code, '001TEST')
        
        # Search by code
        results = self.tag_service.search_tags('001TEST')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].name, 'Test Tag 1')
        
        # Search with empty query
        results = self.tag_service.search_tags('')
        self.assertEqual(len(results), 2)
        
        # Search with non-existent term
        results = self.tag_service.search_tags('NonExistent')
        self.assertEqual(len(results), 0)
    
    def test_get_tag_hierarchy(self):
        """Test tag hierarchy generation"""
        result = self.tag_service.get_tag_hierarchy()
        
        self.assertTrue(result['success'])
        self.assertIn('hierarchy', result)
        self.assertIn('total_tags', result)
        
        hierarchy = result['hierarchy']
        self.assertEqual(len(hierarchy), 1)  # Only one root tag (tag1)
        
        root_tag = hierarchy[0]
        self.assertEqual(root_tag['code'], '001TEST')
        self.assertEqual(len(root_tag['children']), 1)  # tag2 is child of tag1
        
        child_tag = root_tag['children'][0]
        self.assertEqual(child_tag['code'], '002TEST')
    
    def test_cleanup_duplicate_tags(self):
        """Test duplicate tag cleanup"""
        # Create duplicate tags
        Tag.objects.create(
            code='005DUPLICATE',
            name='Test Tag 1',  # Same name as tag1
            fileable_under=''
        )
        
        Tag.objects.create(
            code='006DUPLICATE',
            name='Test Tag 1',  # Same name as tag1
            fileable_under=''
        )
        
        result = self.tag_service.cleanup_duplicate_tags()
        
        self.assertTrue(result['success'])
        self.assertIn('message', result)
        self.assertIn('merged_count', result)
        
        # Check that duplicates were cleaned up
        duplicate_tags = Tag.objects.filter(name='Test Tag 1')
        self.assertEqual(duplicate_tags.count(), 1)  # Only original should remain
    
    def test_get_tag_statistics(self):
        """Test tag statistics generation"""
        result = self.tag_service.get_tag_statistics()
        
        self.assertTrue(result['success'])
        self.assertIn('statistics', result)
        
        stats = result['statistics']
        self.assertIn('total_tags', stats)
        self.assertIn('tags_with_fileable_under', stats)
        self.assertIn('tags_with_rgb', stats)
        self.assertIn('tags_with_url', stats)
        self.assertIn('top_referenced_tags', stats)
        
        self.assertEqual(stats['total_tags'], 2)
        self.assertEqual(stats['tags_with_fileable_under'], 2)
        self.assertEqual(stats['tags_with_rgb'], 2)
        self.assertEqual(stats['tags_with_url'], 1)
    
    def test_find_tag_references(self):
        """Test finding tag references"""
        references = self.tag_service._find_tag_references('001TEST')
        
        self.assertIn('ps', references)
        self.assertIn('qu', references)
        self.assertIn('tags', references)
        self.assertIn('total_references', references)
        
        self.assertEqual(references['ps'], 1)
        self.assertEqual(references['qu'], 1)  # In answer field only
        self.assertEqual(references['tags'], 1)  # tag2 is filed under tag1
        self.assertEqual(references['total_references'], 3)
    
    def test_update_tag_references(self):
        """Test updating tag references"""
        # Create a new tag to reference
        new_tag = Tag.objects.create(
            code='007NEW',
            name='New Tag'
        )
        
        updated_counts = self.tag_service._update_tag_references('001TEST', '007NEW')
        
        self.assertIn('ps', updated_counts)
        self.assertIn('qu', updated_counts)
        self.assertIn('tags', updated_counts)
        
        # Check that references were actually updated
        self.ps1.refresh_from_db()
        self.qu1.refresh_from_db()
        self.tag2.refresh_from_db()
        
        self.assertIn('007NEW', self.ps1.content_text)
        self.assertIn('007NEW', self.qu1.answer)
        self.assertEqual(self.tag2.fileable_under, '007NEW')
