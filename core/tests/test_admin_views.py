from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from core.models import Tag, PS, QU
from core.services.ps_service import PSService
from core.services.qu_service import QUService
from core.services.visualization_service import VisualizationService
from core.services.duplicate_detection_service import DuplicateDetectionService
import json


class AdminViewsTestCase(TestCase):
    """Integration tests for admin views"""
    
    def setUp(self):
        """Set up test environment"""
        self.client = Client()
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpass',
            is_staff=True,
            is_superuser=True
        )
        
        # Create test data
        self.tag1 = Tag.objects.create(
            code='001TEST',
            name='Test Tag 1',
            fileable_under='',
            rgb='#FF0000'
        )
        
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Some tagged text with [object=Tag_001TEST_1]001TEST[/object] tag'
        )
        
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='QU answer text'
        )
        
        # Login
        self.client.login(username='testuser', password='testpass')
    
    def test_ps_admin_changelist(self):
        """Test PS admin changelist view"""
        url = reverse('admin:core_ps_changelist')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'PS001')
        self.assertContains(response, 'Some tagged text')
    
    def test_ps_admin_search_by_hyperlink(self):
        """Test PS admin search by hyperlink"""
        url = reverse('admin:core_ps_search_by_hyperlink')
        response = self.client.get(url, {
            'table': 'tag',
            'code': '001TEST'
        })
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'PS001')
        self.assertContains(response, 'Test Tag 1')
    
    def test_ps_admin_save_inline(self):
        """Test PS admin save inline edit"""
        url = reverse('admin:core_ps_save_inline')
        data = {
            'ps_id': self.ps1.id,
            'field': 'content_text',
            'value': 'Updated tagged text'
        }
        
        response = self.client.post(
            url,
            data=data,
            content_type='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Verify the update
        self.ps1.refresh_from_db()
        self.assertEqual(self.ps1.content_text, 'Updated tagged text')
    
    def test_qu_admin_changelist(self):
        """Test QU admin changelist view"""
        url = reverse('admin:core_qu_changelist')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'QU001')
        self.assertContains(response, 'QU answer text')
    
    def test_qu_admin_save_inline(self):
        """Test QU admin save inline edit"""
        url = reverse('admin:core_qu_save_inline')
        data = {
            'ps_id': self.qu1.id,  # Using ps_id for consistency
            'field': 'answer',
            'value': 'Updated answer'
        }
        
        response = self.client.post(
            url,
            data=data,
            content_type='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        
        self.assertEqual(response.status_code, 200)
        
        # Verify the update
        self.qu1.refresh_from_db()
        self.assertEqual(self.qu1.answer, 'Updated answer')
    
    def test_tag_admin_changelist(self):
        """Test Tag admin changelist view"""
        url = reverse('admin:core_tag_changelist')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '001TEST')
        self.assertContains(response, 'Test Tag 1')
    
    def test_batch_tag_view(self):
        """Test batch tag view"""
        url = reverse('admin:auto_tag')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Batch Tag Management')
    
    def test_batch_tag_preview(self):
        """Test batch tag preview"""
        url = reverse('admin:auto_tag_preview')
        data = {
            'selected_tags': ['001TEST'],
            'snippets': ['PS001'],
            'case_sensitive': True
        }
        
        response = self.client.post(
            url,
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'preview')
    
    def test_hyperlink_detection_view(self):
        """Test hyperlink detection view"""
        url = reverse('admin:detect_broken_hyperlinks')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Detect Broken Hyperlinks')
    
    def test_tag_visualization_view(self):
        """Test tag visualization view"""
        url = reverse('admin:tag_visualization')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Tag Visualization')
    
    def test_tag_visualization_data_api(self):
        """Test tag visualization data API"""
        url = reverse('admin:tag_visualization_data')
        response = self.client.get(url, {'mode': 'hierarchical'})
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'tags')
        self.assertContains(response, 'connections')
    
    def test_cleanup_duplicate_tags_view(self):
        """Test cleanup duplicate tags view"""
        url = reverse('admin:cleanup_duplicate_tags')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Cleanup Duplicate Tags')
    
    def test_import_export_tools_view(self):
        """Test import/export tools view"""
        url = reverse('admin:import_export_tools')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Import/Export Tools')
    
    def test_create_backup_view(self):
        """Test create backup view"""
        url = reverse('admin:create_backup')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'backup')
    
    def test_import_interactive_view(self):
        """Test interactive import view"""
        url = reverse('admin:import_interactive')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Interactive CSV Import')
    
    def test_fix_z_index_view(self):
        """Test fix z-index view"""
        url = reverse('admin:fix_z_index')
        data = {'model_name': 'ps'}
        
        response = self.client.post(url, data)
        
        self.assertEqual(response.status_code, 200)
        # Should return JSON response
        self.assertContains(response, 'success')
    
    def test_unauthorized_access(self):
        """Test unauthorized access to admin views"""
        # Logout
        self.client.logout()
        
        # Try to access admin views
        urls_to_test = [
            reverse('admin:core_ps_changelist'),
            reverse('admin:auto_tag'),
            reverse('admin:detect_broken_hyperlinks'),
            reverse('admin:tag_visualization'),
        ]
        
        for url in urls_to_test:
            response = self.client.get(url)
            # Should redirect to login
            self.assertIn(response.status_code, [302, 403])
    
    def test_ps_service_integration(self):
        """Test PS service integration with admin views"""
        service = PSService()
        
        # Test service methods
        records = service.get_ps_records()
        self.assertEqual(len(records), 1)
        self.assertIn(self.ps1, records)
        
        stats = service.get_ps_statistics()
        self.assertTrue(stats['success'])
        self.assertEqual(stats['statistics']['total_ps'], 1)
    
    def test_qu_service_integration(self):
        """Test QU service integration with admin views"""
        service = QUService()
        
        # Test service methods
        records = service.get_qu_records()
        self.assertEqual(len(records), 1)
        self.assertIn(self.qu1, records)
        
        stats = service.get_qu_statistics()
        self.assertTrue(stats['success'])
        self.assertEqual(stats['statistics']['total_qu'], 1)
    
    def test_visualization_service_integration(self):
        """Test visualization service integration with admin views"""
        service = VisualizationService()
        
        # Test service methods
        hierarchy = service.get_tag_hierarchy()
        self.assertTrue(hierarchy['success'])
        self.assertEqual(hierarchy['total_tags'], 1)
        
        viz_data = service.get_tag_visualization_data(mode='hierarchical')
        self.assertTrue(viz_data['success'])
        self.assertEqual(viz_data['total_tags'], 1)
    
    def test_duplicate_detection_service_integration(self):
        """Test duplicate detection service integration with admin views"""
        service = DuplicateDetectionService()
        
        # Test service methods (without actual CSV files)
        result = service.scan_for_duplicates()
        self.assertTrue(result['success'])
        self.assertIn('duplicates', result)
        self.assertIn('total_duplicates', result)
