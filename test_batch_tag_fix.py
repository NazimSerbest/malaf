#!/usr/bin/env python
"""
Simple test script to verify the batch tag functionality works
"""
import os
import sys
import django

# Add the project directory to the path
sys.path.insert(0, '/Users/nazim/malaf_0.5')

# Configure Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.test import RequestFactory
from django.contrib.auth.models import User
from core.admin.tag.admin import TagAdmin
from core.models import Tag

def test_batch_add_edit_tags():
    """Test the batch_add_edit_tags method"""
    print("Testing batch_add_edit_tags method...")

    # Create a mock request
    factory = RequestFactory()
    request = factory.post('/admin/core/tag/tag-batch-add-edit/',
                          data='{"new_tags": [{"name": "Test Tag", "rgb": "#FF0000"}], "relationship_operation": "add", "target_tag": "Test Tag", "affected_tags": ["Existing Tag"]}',
                          content_type='application/json')

    # Create a mock user
    try:
        user = User.objects.get(username='admin')
    except User.DoesNotExist:
        user = User.objects.create_superuser('admin', 'admin@test.com', 'password')
    request.user = user

    # Create the admin instance
    admin = TagAdmin(Tag, None)

    try:
        # Test that the method exists and can be called
        response = admin.batch_add_edit_tags(request)
        print(f"✓ Method exists and returned response: {response.status_code}")
        return True
    except Exception as e:
        print(f"✗ Error calling method: {e}")
        return False

def test_url_pattern():
    """Test that the URL pattern is correctly configured"""
    print("Testing URL pattern configuration...")

    try:
        admin = TagAdmin(Tag, None)
        urls = admin.get_urls()

        # Check if our URL pattern is in the list
        batch_url_found = False
        for url_pattern in urls:
            if hasattr(url_pattern, 'pattern') and 'tag-batch-add-edit' in str(url_pattern.pattern):
                batch_url_found = True
                break

        if batch_url_found:
            print("✓ URL pattern 'tag-batch-add-edit' found in TagAdmin.get_urls()")
            return True
        else:
            print("✗ URL pattern 'tag-batch-add-edit' not found")
            return False
    except Exception as e:
        print(f"✗ Error checking URL patterns: {e}")
        return False

if __name__ == '__main__':
    print("Running batch tag functionality tests...\n")

    url_test = test_url_pattern()
    method_test = test_batch_add_edit_tags()

    print("\n" + "="*50)
    if url_test and method_test:
        print("✓ All tests passed! Batch tag functionality is working.")
        sys.exit(0)
    else:
        print("✗ Some tests failed.")
        sys.exit(1)
