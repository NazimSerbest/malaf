from unittest.mock import Mock, patch
from django.test import TestCase
from core.models import Tag, PS, QU
from core.services.hyperlink_service import HyperlinkService


class HyperlinkServiceTestCase(TestCase):
    """Test cases for HyperlinkService"""
    
    def setUp(self):
        """Set up test environment"""
        self.service = HyperlinkService()
        
        # Create test tags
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
            fileable_under='',
            rgb='#00FF00',
            url='http://broken-url.com'
        )
        
        # Create test PS records with hyperlinks
        self.ps1 = PS.objects.create(
            name='PS001',
            content_text='Text with <a href="001TEST">internal link</a> and <a href="http://example.com">external link</a>'
        )
        
        self.ps2 = PS.objects.create(
            name='PS002',
            content_text='Text with <a href="NONEXISTENT">broken internal link</a>'
        )
        
        # Create test QU records with hyperlinks
        self.qu1 = QU.objects.create(
            name='QU001',
            answer='Answer with <a href="001TEST">internal link</a> and <a href="http://example.com">external link</a>'
        )
    
    def test_extract_hyperlinks_from_text(self):
        """Test extracting hyperlinks from text"""
        text = 'Text with <a href="001TEST">internal link</a> and <a href="http://example.com">external link</a>'
        
        hyperlinks = self.service.extract_hyperlinks_from_text(text)
        
        self.assertEqual(len(hyperlinks), 2)
        
        # Check internal link
        internal_link = hyperlinks[0]
        self.assertEqual(internal_link['href'], '001TEST')
        self.assertEqual(internal_link['text'], 'internal link')
        self.assertEqual(internal_link['type'], 'internal')
        
        # Check external link
        external_link = hyperlinks[1]
        self.assertEqual(external_link['href'], 'http://example.com')
        self.assertEqual(external_link['text'], 'external link')
        self.assertEqual(external_link['type'], 'external')
    
    def test_extract_hyperlinks_empty_text(self):
        """Test extracting hyperlinks from empty text"""
        self.assertEqual(self.service.extract_hyperlinks_from_text(''), [])
        self.assertEqual(self.service.extract_hyperlinks_from_text(None), [])
    
    def test_extract_hyperlinks_no_links(self):
        """Test extracting hyperlinks from text without links"""
        text = 'Plain text without any hyperlinks'
        hyperlinks = self.service.extract_hyperlinks_from_text(text)
        
        self.assertEqual(hyperlinks, [])
    
    def test_classify_hyperlink(self):
        """Test hyperlink classification"""
        # Test internal links
        self.assertEqual(self.service._classify_hyperlink('001TEST'), 'internal')
        self.assertEqual(self.service._classify_hyperlink('tag_code'), 'internal')
        
        # Test external links
        self.assertEqual(self.service._classify_hyperlink('http://example.com'), 'external')
        self.assertEqual(self.service._classify_hyperlink('https://example.com'), 'external')
    
    @patch('core.services.hyperlink_service.requests.Session.head')
    def test_validate_url_success(self, mock_head):
        """Test successful URL validation"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.url = 'http://example.com'
        mock_head.return_value = mock_response
        
        result = self.service.validate_url('http://example.com')
        
        self.assertTrue(result['valid'])
        self.assertEqual(result['status_code'], 200)
        self.assertEqual(result['final_url'], 'http://example.com')
        self.assertTrue(result['accessible'])
    
    @patch('core.services.hyperlink_service.requests.Session.head')
    def test_validate_url_not_found(self, mock_head):
        """Test URL validation with 404 error"""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.url = 'http://example.com/notfound'
        mock_head.return_value = mock_response
        
        result = self.service.validate_url('http://example.com/notfound')
        
        self.assertFalse(result['valid'])
        self.assertEqual(result['status_code'], 404)
        self.assertFalse(result['accessible'])
    
    @patch('core.services.hyperlink_service.requests.Session.head')
    def test_validate_url_timeout(self, mock_head):
        """Test URL validation with timeout"""
        from requests.exceptions import Timeout
        mock_head.side_effect = Timeout('Timeout')
        
        result = self.service.validate_url('http://example.com')
        
        self.assertTrue(result['valid'])
        self.assertFalse(result['accessible'])
        self.assertIn('error', result)
    
    def test_validate_url_invalid_format(self):
        """Test URL validation with invalid format"""
        result = self.service.validate_url('not-a-url')
        
        self.assertFalse(result['valid'])
        self.assertFalse(result['accessible'])
        self.assertIn('error', result)
    
    def test_detect_broken_hyperlinks_all_models(self):
        """Test detecting broken hyperlinks across all models"""
        result = self.service.detect_broken_hyperlinks(check_urls=False)
        
        self.assertTrue(result['success'])
        self.assertIn('broken_links', result)
        self.assertIn('total_broken', result)
        
        # Should find broken internal links (NONEXISTENT tag)
        broken_links = result['broken_links']
        self.assertTrue(len(broken_links) > 0)
        
        # Check that broken internal links are detected
        broken_internal_links = [link for link in broken_links if link['error'].startswith('Tag "')]
        self.assertTrue(len(broken_internal_links) > 0)
    
    def test_detect_broken_hyperlinks_specific_model(self):
        """Test detecting broken hyperlinks for specific model"""
        result = self.service.detect_broken_hyperlinks(model_name='ps', check_urls=False)
        
        self.assertTrue(result['success'])
        self.assertIn('broken_links', result)
        
        # Should only find broken links in PS model
        broken_links = result['broken_links']
        for link in broken_links:
            self.assertEqual(link['model'], 'PS')
    
    def test_detect_broken_hyperlinks_with_url_checking(self):
        """Test detecting broken hyperlinks with URL checking"""
        with patch.object(self.service, 'validate_url') as mock_validate:
            # Mock URL validation to simulate broken external links
            mock_validate.return_value = {
                'valid': True,
                'accessible': False,
                'error': 'Connection error'
            }
            
            result = self.service.detect_broken_hyperlinks(check_urls=True)
            
            self.assertTrue(result['success'])
            self.assertIn('broken_links', result)
    
    def test_fix_hyperlinks_success(self):
        """Test fixing hyperlinks by replacing old code with new code"""
        result = self.service.fix_hyperlinks('001TEST', '003NEW')
        
        self.assertTrue(result['success'])
        self.assertIn('updated_counts', result)
        self.assertIn('total_updated', result)
        
        # Check that references were actually updated
        self.ps1.refresh_from_db()
        self.qu1.refresh_from_db()
        
        self.assertIn('003NEW', self.ps1.content_text)
        self.assertIn('003NEW', self.qu1.answer)
    
    def test_get_hyperlink_statistics(self):
        """Test getting hyperlink statistics"""
        result = self.service.get_hyperlink_statistics()
        
        self.assertTrue(result['success'])
        self.assertIn('statistics', result)
        
        stats = result['statistics']
        self.assertIn('ps', stats)
        self.assertIn('qu', stats)
        self.assertIn('tags', stats)
        self.assertIn('external_domains', stats)
        
        # Check PS statistics
        ps_stats = stats['ps']
        self.assertEqual(ps_stats['total'], 2)
        self.assertEqual(ps_stats['with_hyperlinks'], 2)
        self.assertGreater(ps_stats['percentage'], 0)
        
        # Check QU statistics
        qu_stats = stats['qu']
        self.assertEqual(qu_stats['total'], 1)
        self.assertEqual(qu_stats['with_hyperlinks'], 1)
        self.assertGreater(qu_stats['percentage'], 0)
        
        # Check tag statistics
        tag_stats = stats['tags']
        self.assertEqual(tag_stats['total'], 2)
        self.assertEqual(tag_stats['with_urls'], 2)
        self.assertGreater(tag_stats['percentage'], 0)
    
    def test_check_model_hyperlinks(self):
        """Test checking hyperlinks in a specific model field"""
        broken_links = self.service._check_model_hyperlinks(PS, 'content_text', check_urls=False)
        
        # Should find broken internal links
        self.assertTrue(len(broken_links) > 0)
        
        for link in broken_links:
            self.assertEqual(link['model'], 'PS')
            self.assertEqual(link['field'], 'content_text')
            self.assertIn('href', link)
            self.assertIn('text', link)
            self.assertIn('error', link)
    
    def test_check_tag_hyperlinks(self):
        """Test checking hyperlinks in Tag model"""
        with patch.object(self.service, 'validate_url') as mock_validate:
            # Mock URL validation to simulate broken external links
            mock_validate.return_value = {
                'valid': True,
                'accessible': False,
                'error': 'Connection error'
            }
            
            broken_links = self.service._check_tag_hyperlinks(check_urls=True)
            
            # Should find broken external links
            self.assertTrue(len(broken_links) > 0)
            
            for link in broken_links:
                self.assertEqual(link['model'], 'Tag')
                self.assertEqual(link['field'], 'url')
                self.assertIn('href', link)
                self.assertIn('text', link)
                self.assertIn('error', link)
    
    def test_get_external_domains(self):
        """Test getting external domains statistics"""
        domains = self.service._get_external_domains()
        
        # Should find external domains from our test data
        self.assertTrue(len(domains) > 0)
        
        for domain_info in domains:
            self.assertIn('domain', domain_info)
            self.assertIn('count', domain_info)
            self.assertIsInstance(domain_info['count'], int)
            self.assertGreater(domain_info['count'], 0)
    
    def test_check_model_hyperlinks_empty_field(self):
        """Test checking hyperlinks in empty field"""
        # Create PS record with empty content_text
        ps_empty = PS.objects.create(
            name='PS003',
            content_text=''
        )
        
        broken_links = self.service._check_model_hyperlinks(PS, 'content_text', check_urls=False)
        
        # Should not include records with empty fields
        for link in broken_links:
            self.assertNotEqual(link['record_id'], ps_empty.id)
    
    def test_check_model_hyperlinks_none_field(self):
        """Test checking hyperlinks in None field"""
        # Create PS record with None content_text
        ps_none = PS.objects.create(
            name='PS004',
            content_text=None
        )
        
        broken_links = self.service._check_model_hyperlinks(PS, 'content_text', check_urls=False)
        
        # Should not include records with None fields
        for link in broken_links:
            self.assertNotEqual(link['record_id'], ps_none.id)
    
    def test_extract_hyperlinks_complex_html(self):
        """Test extracting hyperlinks from complex HTML"""
        text = '''
        <p>Some text with <a href="001TEST" class="tag-link">internal link</a> 
        and <a href="http://example.com" target="_blank">external link</a> 
        and <a href="002TEST">another internal</a>.</p>
        '''
        
        hyperlinks = self.service.extract_hyperlinks_from_text(text)
        
        self.assertEqual(len(hyperlinks), 3)
        
        # Check that all links were extracted correctly
        hrefs = [link['href'] for link in hyperlinks]
        self.assertIn('001TEST', hrefs)
        self.assertIn('http://example.com', hrefs)
        self.assertIn('002TEST', hrefs)
        
        # Check that link text was extracted correctly
        texts = [link['text'] for link in hyperlinks]
        self.assertIn('internal link', texts)
        self.assertIn('external link', texts)
        self.assertIn('another internal', texts)
    
    def test_extract_hyperlinks_malformed_html(self):
        """Test extracting hyperlinks from malformed HTML"""
        text = 'Text with <a href="001TEST">unclosed link and <a href="002TEST">nested link</a>'
        
        hyperlinks = self.service.extract_hyperlinks_from_text(text)
        
        # Should still extract what it can
        self.assertTrue(len(hyperlinks) > 0)
        
        # Check that the first complete link is found
        hrefs = [link['href'] for link in hyperlinks]
        self.assertIn('001TEST', hrefs)
