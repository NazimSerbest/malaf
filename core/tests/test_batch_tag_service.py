from django.test import TestCase
from core.services.batch_tag_service import BatchTagService
from core.models import PS, Tag


class BatchTagServiceTest(TestCase):
    def setUp(self):
        self.service = BatchTagService()
        
        # Create a test tag
        self.tag = Tag.objects.create(
            code='TEST',
            name='Test Tag',
            rgb='#ff0000'
        )
        
        # Create a test PS record with multiple instances of the same snippet
        self.ps = PS.objects.create(
            name='Test PS',
            content_text='The word example appears here. Later in the text, example appears again. And example appears a third time.'
        )
    
    def test_find_whole_word_positions(self):
        """Test that whole word positions are found correctly"""
        text = "The word example appears here. Later in the text, example appears again."
        positions = self.service._find_whole_word_positions(text, "example")
        
        # Should find 2 instances of "example"
        self.assertEqual(len(positions), 2)
        
        # Check the actual positions
        self.assertEqual(text[positions[0][0]:positions[0][1]], "example")
        self.assertEqual(text[positions[1][0]:positions[1][1]], "example")
    
    def test_is_snippet_already_tagged(self):
        """Test that snippet tagging detection works correctly"""
        text = "The word [object=Tag_TEST_1]example[/object] appears here."
        
        # Should detect that "example" is already tagged with TEST
        self.assertTrue(self.service._is_snippet_already_tagged(text, "example", "TEST", 9, 16))
        
        # Should not detect tagging for untagged snippet
        text2 = "The word example appears here."
        self.assertFalse(self.service._is_snippet_already_tagged(text2, "example", "TEST", 9, 16))
    
    def test_add_tag_to_record(self):
        """Test adding a tag to a specific snippet position"""
        # Add tag to the first "example" in the text
        result = self.service._add_tag_to_record(self.ps, "TEST", "ps", "example", 9, 16)
        
        self.assertTrue(result)
        
        # Check that the tag was added correctly
        self.ps.refresh_from_db()
        self.assertIn("[object=Tag_TEST_1]example[/object]", self.ps.content_text)
        
        # Check that the rest of the text is preserved
        self.assertIn("The word", self.ps.content_text)
        self.assertIn("appears here", self.ps.content_text)
    
    def test_add_tag_to_multiple_snippets(self):
        """Test adding tags to all instances of a snippet"""
        # Add tags to all "example" instances
        tags_added = self.service._add_tag_to_multiple_snippets(self.ps, "TEST", "ps", "example")
        
        # Should add 3 tags (one for each "example")
        self.assertEqual(tags_added, 3)
        
        # Check that all instances are tagged
        self.ps.refresh_from_db()
        self.assertIn("[object=Tag_TEST_1]example[/object]", self.ps.content_text)
        self.assertIn("[object=Tag_TEST_2]example[/object]", self.ps.content_text)
        self.assertIn("[object=Tag_TEST_3]example[/object]", self.ps.content_text)
    
    def test_prevent_duplicate_tags(self):
        """Test that the same snippet cannot be tagged with the same tag twice"""
        # First, add a tag
        result1 = self.service._add_tag_to_record(self.ps, "TEST", "ps", "example", 9, 16)
        self.assertTrue(result1)
        
        # Try to add the same tag to the same snippet again
        result2 = self.service._add_tag_to_record(self.ps, "TEST", "ps", "example", 9, 16)
        self.assertFalse(result2)  # Should fail
    
    def test_z_index_ordering(self):
        """Test that z-index ordering is maintained correctly"""
        # Add tags to multiple instances
        self.service._add_tag_to_multiple_snippets(self.ps, "TEST", "ps", "example")
        
        self.ps.refresh_from_db()
        
        # Check that z-index values are sequential (1, 2, 3)
        self.assertIn("[object=Tag_TEST_1]", self.ps.content_text)
        self.assertIn("[object=Tag_TEST_2]", self.ps.content_text)
        self.assertIn("[object=Tag_TEST_3]", self.ps.content_text)
        
        # Check that no duplicate z-index values exist
        text = self.ps.content_text
        import re
        z_indices = re.findall(r'\[object=Tag_TEST_(\d+)\]', text)
        self.assertEqual(len(z_indices), len(set(z_indices)))  # All unique
        self.assertEqual(set(z_indices), {'1', '2', '3'})  # Sequential

    def test_snippet_content_preservation(self):
        """Test that snippet content is preserved when tags are added"""
        # Create a PS record with specific content
        ps = PS.objects.create(
            name='Content Test PS',
            content_text='The word example appears here. Later in the text, example appears again.'
        )
        
        # Add a tag to the first "example"
        result = self.service._add_tag_to_record(ps, "TEST", "ps", "example", 9, 16)
        self.assertTrue(result)
        
        # Refresh and check the content
        ps.refresh_from_db()
        
        # The snippet content should be preserved exactly
        self.assertIn("[object=Tag_TEST_1]example[/object]", ps.content_text)
        
        # The original snippet "example" should still be there, just wrapped in tags
        # Check that the text structure is correct
        expected_text = "The word [object=Tag_TEST_1]example[/object] appears here. Later in the text, example appears again."
        self.assertEqual(ps.content_text, expected_text)
        
        # Verify that no additional content was added
        # The text should only have the original content plus the tag wrappers
        original_length = len("The word example appears here. Later in the text, example appears again.")
        tag_wrapper_length = len("[object=Tag_TEST_1]") + len("[/object]")
        expected_length = original_length + tag_wrapper_length
        
        self.assertEqual(len(ps.content_text), expected_length)

    def test_remove_preview_functionality(self):
        """Test that remove preview functionality works correctly"""
        # Create a PS record with tagged content
        ps = PS.objects.create(
            name='Remove Test PS',
            content_text='The word [object=Tag_TEST_1]example[/object] appears here. Later in the text, [object=Tag_TEST_2]example[/object] appears again.'
        )
        
        # Test the preview for removing the TEST tag
        result = self.service.preview_batch_tag(
            model_name='ps',
            search_criteria={'snippets': ['word']},  # Use 'word' instead of 'example' to avoid conflicts
            tag_code='TEST',
            action='remove'
        )
        
        self.assertTrue(result['success'])
        self.assertIn('preview_data', result)
        self.assertIn('skipped_data', result)
        
        # Should find 1 instance to remove (the word "word" is not tagged, so it should be skipped)
        self.assertEqual(result['total_actions'], 0)
        
        # Now test with a snippet that is actually tagged
        result2 = self.service.preview_batch_tag(
            model_name='ps',
            search_criteria={'snippets': ['example']},
            tag_code='TEST',
            action='remove'
        )
        
        self.assertTrue(result2['success'])
        
        # Check that the preview data contains the correct information
        preview_data = result2['preview_data']
        self.assertEqual(len(preview_data), 2)
        
        # Check that existing_hyperlink contains the tagged text
        for item in preview_data:
            self.assertEqual(item['action'], 'remove')
            self.assertIn('existing_hyperlink', item)
            self.assertIn('[object=Tag_TEST_', item['existing_hyperlink'])
            self.assertIn('example', item['existing_hyperlink'])
            self.assertIn('[/object]', item['existing_hyperlink'])
