from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from core.models import Tag, PS, QU, BatchTagLog, BatchTagCommandLog
from core.services.ps_service import PSService
from core.services.qu_service import QUService
from core.services.batch_tag_service import BatchTagService
from core.services.hyperlink_service import HyperlinkService
import json


class EndToEndTestCase(TestCase):
    """End-to-end tests for complete user workflows"""
    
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
        
        self.tag2 = Tag.objects.create(
            code='002TEST',
            name='Test Tag 2',
            fileable_under='',
            rgb='#00FF00'
        )
        
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Some text without tags'
        )
        
        self.ps2 = PS.objects.create(
            name='PS002',
            content_text='Text with [object=Tag_001TEST_1]001TEST tag[/object]'
        )
        
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='QU text without tags'
        )
        
        # Login
        self.client.login(username='testuser', password='testpass')
    
    def test_complete_batch_tag_workflow(self):
        """Test complete batch tag workflow from UI to database"""
        # Step 1: Access batch tag page
        batch_tag_url = reverse('admin:auto_tag')
        response = self.client.get(batch_tag_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 2: Preview batch tag operation
        preview_url = reverse('admin:auto_tag_preview')
        preview_data = {
            'model_name': 'ps',
            'tag_code': '002TEST',
            'action': 'add',
            'search_criteria': '{"name": ["PS001"]}'
        }
        
        response = self.client.post(preview_url, preview_data)
        self.assertEqual(response.status_code, 200)
        
        # Step 3: Execute batch tag operation
        execute_url = reverse('admin:auto_tag_add')
        execute_data = {
            'selected_actions': [{"snippet": "Some text without tags", "ps_id": 1, "new_hyperlink": "002TEST", "action": "add"}]
        }
        
        response = self.client.post(
            execute_url,
            data=json.dumps(execute_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        

        result = json.loads(response.content)
        self.assertTrue(result['success'])
        
        # Step 4: Verify results in database
        self.ps1.refresh_from_db()
        self.assertIn('[object=Tag_002TEST_1]Some text without tags[/object]', self.ps1.content_text)
        self.assertTrue(self.ps1.content_text.endswith('[object=Tag_002TEST_1]Some text without tags[/object]'))
        
        # Step 5: Check logging
        batch_logs = BatchTagLog.objects.all()
        self.assertGreater(len(batch_logs), 0)
        
        command_logs = BatchTagCommandLog.objects.all()
        self.assertGreater(len(command_logs), 0)
    
    def test_complete_hyperlink_detection_workflow(self):
        """Test complete hyperlink detection workflow"""
        # Step 1: Access hyperlink detection page
        detection_url = reverse('admin:detect_broken_hyperlinks')
        response = self.client.get(detection_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 2: Verify detection results
        service = HyperlinkService()
        result = service.detect_broken_hyperlinks()
        
        self.assertTrue(result['success'])
        self.assertIn('broken_links', result)
        self.assertIn('overlapping_tags', result)
    
    def test_complete_inline_editing_workflow(self):
        """Test complete inline editing workflow"""
        # Step 1: Access PS changelist
        ps_url = reverse('admin:core_ps_changelist')
        response = self.client.get(ps_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 2: Edit PS record inline
        edit_url = reverse('admin:core_ps_save_inline')
        edit_data = {
            'ps_id': self.ps1.id,
            'field': 'content_text',
            'value': 'Updated text with [object=Tag_001TEST_1]001TEST[/object]'
        }
        
        response = self.client.post(
            edit_url,
            data=edit_data,
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        # Step 3: Verify the update
        self.ps1.refresh_from_db()
        self.assertIn('Updated text', self.ps1.content_text)
        self.assertIn('[object=Tag_001TEST_1]', self.ps1.content_text)
        
        # Step 4: Test hyperlink rendering
        service = PSService()
        result = service.save_inline_edit(self.ps1.id, 'content_text', self.ps1.content_text)
        self.assertTrue(result['success'])
        self.assertIn('html', result)
        self.assertIn('content-hyperlink', result['html'])
    
    def test_complete_tag_visualization_workflow(self):
        """Test complete tag visualization workflow"""
        # Step 1: Access tag visualization page
        viz_url = reverse('admin:tag_visualization')
        response = self.client.get(viz_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 2: Get visualization data
        data_url = reverse('admin:tag_visualization_data')
        response = self.client.get(data_url, {'mode': 'hierarchical'})
        self.assertEqual(response.status_code, 200)
        
        # Step 3: Verify data structure
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertIn('hierarchy', data)
        self.assertIn('connections', data)
    
    def test_complete_import_export_workflow(self):
        """Test complete import/export workflow"""
        # Step 1: Access import/export tools
        tools_url = reverse('admin:import_export_tools')
        response = self.client.get(tools_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 2: Create backup
        backup_url = reverse('admin:create_backup')
        response = self.client.post(backup_url)
        self.assertEqual(response.status_code, 200)
        
        # Step 3: Test export functionality
        from core.services.import_export_service import ImportExportService
        service = ImportExportService()
        result = service.export_to_csv('ps')
        
        self.assertTrue(result['success'])
        self.assertIn('csv_content', result)
        self.assertIn('PS001', result['csv_content'])
        self.assertIn('PS002', result['csv_content'])
    
    def test_complete_service_integration_workflow(self):
        """Test complete service integration workflow"""
        # Test PS service
        ps_service = PSService()
        ps_records = ps_service.get_ps_records()
        self.assertEqual(len(ps_records), 2)
        
        ps_stats = ps_service.get_ps_statistics()
        self.assertTrue(ps_stats['success'])
        self.assertEqual(ps_stats['statistics']['total_ps'], 2)
        
        # Test QU service
        qu_service = QUService()
        qu_records = qu_service.get_qu_records()
        self.assertEqual(len(qu_records), 1)
        
        qu_stats = qu_service.get_qu_statistics()
        self.assertTrue(qu_stats['success'])
        self.assertEqual(qu_stats['statistics']['total_qu'], 1)
        
        # Test batch tag service
        batch_service = BatchTagService()
        preview_result = batch_service.preview_batch_tag(
            model_name='ps',
            search_criteria={'name': ['PS001']},
            tag_code='002TEST',
            action='add'
        )
        self.assertTrue(preview_result['success'])
        
        # Test hyperlink service
        hyperlink_service = HyperlinkService()
        detection_result = hyperlink_service.detect_broken_hyperlinks()
        self.assertTrue(detection_result['success'])
    
    def test_error_handling_workflow(self):
        """Test error handling in workflows"""
        # Test invalid PS ID
        edit_url = reverse('admin:core_ps_save_inline')
        edit_data = {
            'ps_id': 99999,  # Non-existent ID
            'field': 'content_text',
            'value': 'Some text'
        }
        
        response = self.client.post(
            edit_url,
            data=edit_data,
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        # Should return error
        result = json.loads(response.content)
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])
        
        # Test invalid batch tag operation
        execute_url = reverse('admin:auto_tag_add')
        execute_data = {
            'selected_actions': []  # Empty actions
        }
        
        response = self.client.post(
            execute_url,
            data=json.dumps(execute_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        # Should handle empty actions gracefully
        result = json.loads(response.content)
        self.assertFalse(result['success'])
        self.assertIn('No actions selected', result['error'])
    
    def test_performance_workflow(self):
        """Test performance with larger datasets"""
        # Create more test data
        for i in range(10):
            PS.objects.create(
                name=f'PERF_PS{i:03d}',
                content_text=f'Text {i} with [object=Tag_001TEST_1]tag[/object]'
            )
        
        # Test PS service with larger dataset
        ps_service = PSService()
        ps_records = ps_service.get_ps_records()
        self.assertEqual(len(ps_records), 12)  # 2 original + 10 new
        
        ps_stats = ps_service.get_ps_statistics()
        self.assertEqual(ps_stats['statistics']['total_ps'], 12)
        self.assertEqual(ps_stats['statistics']['ps_with_tags'], 11)  # 1 original + 10 new
        
        # Test batch tag service with larger dataset
        batch_service = BatchTagService()
        preview_result = batch_service.preview_batch_tag(
            model_name='ps',
            search_criteria={'name': ['PERF_PS']},  # Match all performance PS records
            tag_code='002TEST',
            action='add'
        )
        self.assertTrue(preview_result['success'])
        self.assertGreater(preview_result['preview']['records_found'], 0)
    
    def test_data_consistency_workflow(self):
        """Test data consistency across services"""
        # Create a PS record with specific content
        test_ps = PS.objects.create(
            name='TEST_PS',
            content_text='Original text'
        )
        
        # Update via PS service
        ps_service = PSService()
        update_result = ps_service.update_ps_record(test_ps.id, 'content_text', 'Updated via service')
        self.assertTrue(update_result['success'])
        
        # Verify via direct database access
        test_ps.refresh_from_db()
        self.assertEqual(test_ps.content_text, 'Updated via service')
        
        # Verify via service query
        records = ps_service.get_ps_records({'name': ['TEST_PS']})
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].content_text, 'Updated via service')
        
        # Test batch tag operation consistency
        batch_service = BatchTagService()
        preview_result = batch_service.preview_batch_tag(
            model_name='ps',
            search_criteria={'name': ['TEST_PS']},
            tag_code='001TEST',
            action='add'
        )
        self.assertTrue(preview_result['success'])
        
        # Execute the batch operation
        execute_result = batch_service.execute_batch_tag(
            model_name='ps',
            search_criteria={'name': ['TEST_PS']},
            tag_code='001TEST',
            action='add',
            user=self.user
        )
        self.assertTrue(execute_result['success'])
        
        # Verify the change
        test_ps.refresh_from_db()
        self.assertIn('[object=Tag_001TEST_1]', test_ps.content_text)
