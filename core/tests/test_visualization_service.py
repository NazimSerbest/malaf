from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Tag, PS, QU
from core.services.visualization_service import VisualizationService


class VisualizationServiceTestCase(TestCase):
    """Test cases for VisualizationService"""
    
    def setUp(self):
        """Set up test environment"""
        self.service = VisualizationService()
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpass'
        )
        
        # Create test tags with hierarchy
        self.root_tag = Tag.objects.create(
            code='ROOT',
            name='Root Tag',
            fileable_under='',
            rgb='#FF0000'
        )
        
        self.child_tag1 = Tag.objects.create(
            code='CHILD1',
            name='Child Tag 1',
            fileable_under=f'[object=tag_ROOT_1]{self.root_tag.name}[/object]',
            rgb='#00FF00'
        )
        
        self.child_tag2 = Tag.objects.create(
            code='CHILD2',
            name='Child Tag 2',
            fileable_under=f'[object=tag_ROOT_1]{self.root_tag.name}[/object]',
            rgb='#0000FF'
        )
        
        self.grandchild_tag = Tag.objects.create(
            code='GRANDCHILD',
            name='Grandchild Tag',
            fileable_under=f'[object=tag_CHILD1_1]{self.child_tag1.name}[/object]',
            rgb='#FFFF00'
        )
        
        # Create test PS records with tag references
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text=f'Text with [object=Tag_{self.root_tag.code}_1]{self.root_tag.name}[/object]'
        )
        
        self.ps2 = PS.objects.create(
            name='PS002',
            content_text=f'Text with [object=Tag_{self.child_tag1.code}_1]{self.child_tag1.name}[/object]'
        )
        
        # Create test QU records with tag references
        self.qu1 = QU.objects.create(
            name='QU001',
            answer=f'Answer with [object=Tag_{self.root_tag.code}_1]{self.root_tag.name}[/object]'
        )
        
        self.qu2 = QU.objects.create(
            name='QU002',
            answer=f'Answer with [object=Tag_{self.child_tag2.code}_1]{self.child_tag2.name}[/object]'
        )
    
    def test_get_tag_hierarchy_success(self):
        """Test successful tag hierarchy generation"""
        result = self.service.get_tag_hierarchy()
        
        self.assertTrue(result['success'])
        self.assertIn('hierarchy', result)
        self.assertIn('total_tags', result)
        
        hierarchy = result['hierarchy']
        self.assertEqual(result['total_tags'], 4)
        
        # Should have one root tag
        self.assertEqual(len(hierarchy), 1)
        root_node = hierarchy[0]
        self.assertEqual(root_node['name'], 'Root Tag')
        self.assertEqual(root_node['code'], 'ROOT')
        
        # Should have two children
        self.assertEqual(len(root_node['children']), 2)
        child_codes = [child['code'] for child in root_node['children']]
        self.assertIn('CHILD1', child_codes)
        self.assertIn('CHILD2', child_codes)
        
        # One child should have a grandchild
        child1_node = next(child for child in root_node['children'] if child['code'] == 'CHILD1')
        self.assertEqual(len(child1_node['children']), 1)
        self.assertEqual(child1_node['children'][0]['code'], 'GRANDCHILD')
    
    def test_get_tag_visualization_data_hierarchical(self):
        """Test getting tag visualization data in hierarchical mode"""
        result = self.service.get_tag_visualization_data(mode='hierarchical')
        
        self.assertTrue(result['success'])
        self.assertIn('tags', result)
        self.assertIn('connections', result)
        self.assertIn('mode', result)
        self.assertIn('total_tags', result)
        self.assertIn('total_connections', result)
        
        self.assertEqual(result['mode'], 'hierarchical')
        self.assertEqual(result['total_tags'], 4)
        
        # Should have hierarchical connections
        connections = result['connections']
        hierarchical_connections = [conn for conn in connections if conn['type'] == 'hierarchical']
        self.assertGreater(len(hierarchical_connections), 0)
    
    def test_get_tag_visualization_data_ps_connections(self):
        """Test getting tag visualization data in PS connections mode"""
        result = self.service.get_tag_visualization_data(mode='ps_connections')
        
        self.assertTrue(result['success'])
        self.assertEqual(result['mode'], 'ps_connections')
        self.assertEqual(result['total_tags'], 4)
        
        # Should have PS connections
        connections = result['connections']
        ps_connections = [conn for conn in connections if conn['type'] == 'ps_connection']
        self.assertGreater(len(ps_connections), 0)
    
    def test_get_tag_visualization_data_qu_connections(self):
        """Test getting tag visualization data in QU connections mode"""
        result = self.service.get_tag_visualization_data(mode='qu_connections')
        
        self.assertTrue(result['success'])
        self.assertEqual(result['mode'], 'qu_connections')
        self.assertEqual(result['total_tags'], 4)
        
        # Should have QU connections
        connections = result['connections']
        qu_connections = [conn for conn in connections if conn['type'] == 'qu_connection']
        self.assertGreater(len(qu_connections), 0)
    
    def test_get_tag_visualization_data_combined(self):
        """Test getting tag visualization data in combined mode"""
        result = self.service.get_tag_visualization_data(mode='combined')
        
        self.assertTrue(result['success'])
        self.assertEqual(result['mode'], 'combined')
        self.assertEqual(result['total_tags'], 4)
        
        # Should have all types of connections
        connections = result['connections']
        hierarchical_connections = [conn for conn in connections if conn['type'] == 'hierarchical']
        ps_connections = [conn for conn in connections if conn['type'] == 'ps_connection']
        qu_connections = [conn for conn in connections if conn['type'] == 'qu_connection']
        
        self.assertGreater(len(hierarchical_connections), 0)
        self.assertGreater(len(ps_connections), 0)
        self.assertGreater(len(qu_connections), 0)
    
    def test_get_tag_visualization_data_with_search(self):
        """Test getting tag visualization data with search term"""
        result = self.service.get_tag_visualization_data(mode='hierarchical', search_term='Root')
        
        self.assertTrue(result['success'])
        self.assertEqual(result['total_tags'], 1)  # Only Root Tag should match
        
        tags = result['tags']
        self.assertEqual(len(tags), 1)
        self.assertEqual(tags[0]['name'], 'Root Tag')
    
    def test_get_tag_visualization_data_with_tag_code(self):
        """Test getting tag visualization data with specific tag code"""
        result = self.service.get_tag_visualization_data(mode='ps_connections', tag_code='ROOT')
        
        self.assertTrue(result['success'])
        
        # Should only have connections involving ROOT tag
        connections = result['connections']
        for connection in connections:
            self.assertIn('ROOT', [connection['source'], connection['target']])
    
    def test_get_tag_ps_connections_specific_tag(self):
        """Test getting PS connections for a specific tag"""
        result = self.service.get_tag_ps_connections('ROOT')
        
        self.assertTrue(result['success'])
        self.assertIn('ps_entries', result)
        self.assertIn('total_connections', result)
        
        self.assertEqual(result['total_connections'], 1)
        ps_entries = result['ps_entries']
        self.assertEqual(len(ps_entries), 1)
        self.assertEqual(ps_entries[0]['name'], 'PS001')
    
    def test_get_tag_ps_connections_all_tags(self):
        """Test getting PS connections for all tags"""
        result = self.service.get_tag_ps_connections()
        
        self.assertTrue(result['success'])
        self.assertIn('ps_entries', result)
        self.assertIn('total_connections', result)
        
        self.assertEqual(result['total_connections'], 2)  # PS001 and PS002
        ps_entries = result['ps_entries']
        self.assertEqual(len(ps_entries), 2)
    
    def test_get_tag_ps_connections_nonexistent_tag(self):
        """Test getting PS connections for non-existent tag"""
        result = self.service.get_tag_ps_connections('NONEXISTENT')
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])
    
    def test_get_tag_qu_connections_specific_tag(self):
        """Test getting QU connections for a specific tag"""
        result = self.service.get_tag_qu_connections('ROOT')
        
        self.assertTrue(result['success'])
        self.assertIn('qu_entries', result)
        self.assertIn('total_connections', result)
        
        self.assertEqual(result['total_connections'], 1)
        qu_entries = result['qu_entries']
        self.assertEqual(len(qu_entries), 1)
        self.assertEqual(qu_entries[0]['name'], 'QU001')
    
    def test_get_tag_qu_connections_all_tags(self):
        """Test getting QU connections for all tags"""
        result = self.service.get_tag_qu_connections()
        
        self.assertTrue(result['success'])
        self.assertIn('qu_entries', result)
        self.assertIn('total_connections', result)
        
        self.assertEqual(result['total_connections'], 2)  # QU001 and QU002
        qu_entries = result['qu_entries']
        self.assertEqual(len(qu_entries), 2)
    
    def test_get_tag_qu_connections_nonexistent_tag(self):
        """Test getting QU connections for non-existent tag"""
        result = self.service.get_tag_qu_connections('NONEXISTENT')
        
        self.assertFalse(result['success'])
        self.assertIn('not found', result['error'])
    
    def test_get_visualization_statistics(self):
        """Test getting visualization statistics"""
        result = self.service.get_visualization_statistics()
        
        self.assertTrue(result['success'])
        self.assertIn('statistics', result)
        
        stats = result['statistics']
        self.assertEqual(stats['total_tags'], 4)
        self.assertEqual(stats['tags_with_children'], 2)  # ROOT and CHILD1
        self.assertEqual(stats['root_tags'], 2)  # Tags without children
        self.assertEqual(stats['ps_with_tags'], 2)
        self.assertEqual(stats['qu_with_tags'], 2)
        self.assertEqual(stats['total_connections'], 4)  # PS + QU connections
