#!/usr/bin/env python3
"""
Test script to simulate failed login attempts
"""
import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.contrib.auth.signals import user_login_failed
from django.http import HttpRequest
from django.contrib.auth import authenticate
from core.models import UserActivityLog

def test_failed_login():
    # Create a mock request
    request = HttpRequest()
    request.method = 'POST'
    request.POST = {
        'username': 'test_failed_user',
        'password': 'wrong_password'
    }
    request.META = {
        'REMOTE_ADDR': '127.0.0.1',
        'HTTP_USER_AGENT': 'Test Script'
    }
    request.path = '/admin/login/'

    # Simulate failed login by calling the signal directly
    credentials = {'username': 'test_failed_user'}
    user_login_failed.send(sender=None, request=request, credentials=credentials)

    print("Failed login signal sent")

    # Check if failed login was logged
    failed_logins = UserActivityLog.objects.filter(action='login_failed').order_by('-timestamp')[:1]
    if failed_logins:
        log = failed_logins[0]
        print(f"Failed login logged: {log.timestamp}")
        print(f"User: {log.user_display()}")
        print(f"IP: {log.ip_address}")
        print(f"Country: {log.country}")
        print(f"Details: {log.details}")
    else:
        print("No failed login attempts logged")

if __name__ == "__main__":
    test_failed_login()
