"""
API URL patterns for Malaf
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from django.conf import settings

from .views import (
    PSViewSet, TagViewSet, QUViewSet, BatchTagViewSet,
    ImportExportViewSet, HealthCheckViewSet
)

# Create router and register viewsets
router = DefaultRouter()
router.register(r'ps', PSViewSet, basename='ps')
router.register(r'tags', TagViewSet, basename='tag')
router.register(r'qu', QUViewSet, basename='qu')
router.register(r'batch-tag', BatchTagViewSet, basename='batch-tag')
router.register(r'import-export', ImportExportViewSet, basename='import-export')
router.register(r'health', HealthCheckViewSet, basename='health')

# Schema view for Swagger documentation
schema_view = get_schema_view(
    openapi.Info(
        title=getattr(settings, 'API_TITLE', 'Malaf API'),
        default_version=getattr(settings, 'API_VERSION', 'v1'),
        description=getattr(settings, 'API_DESCRIPTION', 'API for managing textual data with PS, Tag, and QU models'),
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="contact@example.com"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=[],
)

# API URL patterns
urlpatterns = [
    # API endpoints
    path('', include(router.urls)),
    
    # API documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    
    # API authentication
    path('auth/', include('rest_framework.urls')),
]
