#!/usr/bin/env python
"""
Script to create a Django superuser for the Malaf project.
Run this script to create an admin user for accessing the Django admin interface.
"""

import os
import sys
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.contrib.auth.models import User

def create_superuser():
    """Create a superuser if it doesn't exist."""
    username = 'admin'
    email = 'admin@example.com'
    
    # Get password from environment variable or prompt user
    password = os.environ.get('MALAF_ADMIN_PASSWORD')
    if not password:
        import getpass
        password = getpass.getpass('Enter admin password: ')
    
    if User.objects.filter(username=username).exists():
        
        return
    
    try:
        user = User.objects.create_superuser(username, email, password)
        
    except Exception as e:
        print(f"Error creating superuser: {e}")

if __name__ == '__main__':
    create_superuser() 