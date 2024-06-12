"""
URL configuration for malaf project - Docker version.
Simplified version with API endpoints.
"""
from core.admin.custom_site import custom_admin_site
from django.contrib import admin
from django.urls import path, include
from core.views import home
from core.views_package.health_views import health_check

urlpatterns = [
    path('', home, name='home'),
    path('admin/', custom_admin_site.urls),  # Use the custom admin site
    
    # Health check endpoint
    path('health/', health_check, name='health_check'),
    
    # API endpoints
    path('api/', include('core.api.urls')),
]
