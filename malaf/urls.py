"""
URL configuration for malaf project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from core.views import home
from core.admin.custom_site import custom_admin_site
from core.views_package.health_views import (
    health_check, detailed_health_check, system_metrics, cache_stats,
    metrics_history, recent_alerts, trigger_health_check, trigger_metrics_collection,
    task_status, monitoring_dashboard, update_alert_thresholds, toggle_monitoring
)
from core.admin.views.favorites_views import (
    get_user_favorites, save_user_favorites, add_user_favorite, remove_user_favorite,
    add_tag_favorite, remove_tag_favorite, search_authors, search_titles
)

urlpatterns = [
    path('', home, name='home'),

    # User favorites endpoints (must come before admin site to avoid catch-all)
    path('admin/favorites/', get_user_favorites, name='get_user_favorites'),
    path('admin/favorites/save/', save_user_favorites, name='save_user_favorites'),
    path('admin/favorites/add/', add_user_favorite, name='add_user_favorite'),
    path('admin/favorites/remove/', remove_user_favorite, name='remove_user_favorite'),
    path('admin/favorites/tag/add/', add_tag_favorite, name='add_tag_favorite'),
    path('admin/favorites/tag/remove/', remove_tag_favorite, name='remove_tag_favorite'),
    path('admin/favorites/search/authors/', search_authors, name='search_authors'),
    path('admin/favorites/search/titles/', search_titles, name='search_titles'),
    
    path('admin/', custom_admin_site.urls),  # Use the custom admin site
    
    # Health check and monitoring endpoints
    path('health/', health_check, name='health_check'),
    path('health/detailed/', detailed_health_check, name='detailed_health_check'),
    path('health/metrics/', system_metrics, name='system_metrics'),
    path('health/cache/', cache_stats, name='cache_stats'),
    path('health/history/', metrics_history, name='metrics_history'),
    path('health/alerts/', recent_alerts, name='recent_alerts'),
    path('health/trigger/', trigger_health_check, name='trigger_health_check'),
    path('health/collect/', trigger_metrics_collection, name='trigger_metrics_collection'),
    path('health/task/<str:task_id>/', task_status, name='task_status'),
    path('health/dashboard/', monitoring_dashboard, name='monitoring_dashboard'),
    path('health/thresholds/', update_alert_thresholds, name='update_alert_thresholds'),
    path('health/toggle/', toggle_monitoring, name='toggle_monitoring'),
    
    # Include health check URLs
    path('health/', include('health_check.urls')),
    
    # Include Prometheus metrics
    path('', include('django_prometheus.urls')),
]

# Static files and media files in development
if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Add Django Debug Toolbar URLs in development
if settings.DEBUG:
    import debug_toolbar
    urlpatterns = [
        path('__debug__/', include(debug_toolbar.urls)),
    ] + urlpatterns