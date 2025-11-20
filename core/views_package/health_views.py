import json
import time
from typing import Dict, Any
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.conf import settings
from core.services.monitoring_service import monitoring_service
from core.services.cache_service import cache_service
from core.tasks import system_health_check, collect_metrics
import logging

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["GET"])
def health_check(request) -> JsonResponse:
    """Basic health check endpoint"""
    try:
        # Quick health check
        health_status = monitoring_service.get_system_health()
        
        response_data = {
            'status': health_status['status'],
            'timestamp': time.time(),
            'service': 'malaf',
            'version': getattr(settings, 'VERSION', '0.1.0'),
        }
        
        # Add issues if any
        if health_status.get('issues'):
            response_data['issues'] = health_status['issues']
        
        # Return appropriate HTTP status
        if health_status['status'] == 'healthy':
            status_code = 200
        elif health_status['status'] == 'degraded':
            status_code = 200  # Still responding but with warnings
        else:
            status_code = 503  # Service unavailable
        
        return JsonResponse(response_data, status=status_code)
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JsonResponse({
            'status': 'error',
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def detailed_health_check(request) -> JsonResponse:
    """Detailed health check with all metrics"""
    try:
        # Collect all metrics
        metrics = monitoring_service.collect_all_metrics()
        
        # Get system health
        health_status = monitoring_service.get_system_health()
        
        response_data = {
            'status': health_status['status'],
            'timestamp': time.time(),
            'metrics': metrics,
            'issues': health_status.get('issues', []),
        }
        
        # Return appropriate HTTP status
        if health_status['status'] == 'healthy':
            status_code = 200
        elif health_status['status'] == 'degraded':
            status_code = 200
        else:
            status_code = 503
        
        return JsonResponse(response_data, status=status_code)
        
    except Exception as e:
        logger.error(f"Detailed health check failed: {e}")
        return JsonResponse({
            'status': 'error',
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def system_metrics(request) -> JsonResponse:
    """Get system metrics (requires authentication)"""
    try:
        # Get cached metrics or collect new ones
        cached_metrics = cache_service.get('comprehensive_metrics', prefix="monitoring")
        
        if cached_metrics:
            metrics = cached_metrics
        else:
            metrics = monitoring_service.collect_all_metrics()
        
        return JsonResponse({
            'success': True,
            'metrics': metrics,
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"System metrics failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def cache_stats(request) -> JsonResponse:
    """Get cache statistics"""
    try:
        stats = cache_service.get_stats()
        health = cache_service.health_check()
        
        return JsonResponse({
            'success': True,
            'stats': stats,
            'health': health,
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"Cache stats failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def metrics_history(request) -> JsonResponse:
    """Get metrics history"""
    try:
        hours = int(request.GET.get('hours', 24))
        history = monitoring_service.get_metrics_history(hours)
        
        return JsonResponse({
            'success': True,
            'history': history,
            'hours': hours,
            'count': len(history),
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"Metrics history failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def recent_alerts(request) -> JsonResponse:
    """Get recent alerts"""
    try:
        alerts = cache_service.get('recent_alerts', prefix="monitoring", default=[])
        
        return JsonResponse({
            'success': True,
            'alerts': alerts,
            'count': len(alerts),
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"Recent alerts failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["POST"])
def trigger_health_check(request) -> JsonResponse:
    """Trigger an async health check"""
    try:
        # Start async health check
        task = system_health_check.delay()
        
        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': 'started',
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"Trigger health check failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["POST"])
def trigger_metrics_collection(request) -> JsonResponse:
    """Trigger metrics collection"""
    try:
        # Start async metrics collection
        task = collect_metrics.delay()
        
        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': 'started',
            'timestamp': time.time(),
        })
        
    except Exception as e:
        logger.error(f"Trigger metrics collection failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def task_status(request, task_id: str) -> JsonResponse:
    """Get Celery task status"""
    try:
        from celery.result import AsyncResult
        
        task_result = AsyncResult(task_id)
        
        response_data = {
            'task_id': task_id,
            'status': task_result.status,
            'timestamp': time.time(),
        }
        
        if task_result.ready():
            if task_result.successful():
                response_data['result'] = task_result.result
            else:
                response_data['error'] = str(task_result.info)
        else:
            response_data['info'] = task_result.info
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"Task status check failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["GET"])
def monitoring_dashboard(request) -> JsonResponse:
    """Get monitoring dashboard data"""
    try:
        # Collect all monitoring data
        health_status = monitoring_service.get_system_health()
        cache_stats_data = cache_service.get_stats()
        recent_alerts_data = cache_service.get('recent_alerts', prefix="monitoring", default=[])
        
        # Get metrics history for charts
        history = monitoring_service.get_metrics_history(6)  # Last 6 hours
        
        dashboard_data = {
            'health': health_status,
            'cache': cache_stats_data,
            'alerts': recent_alerts_data,
            'history': history,
            'timestamp': time.time(),
        }
        
        return JsonResponse({
            'success': True,
            'dashboard': dashboard_data,
        })
        
    except Exception as e:
        logger.error(f"Monitoring dashboard failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["POST"])
def update_alert_thresholds(request) -> JsonResponse:
    """Update alert thresholds"""
    try:
        data = json.loads(request.body)
        thresholds = data.get('thresholds', {})
        
        # Validate thresholds
        valid_keys = {
            'cpu_percent', 'memory_percent', 'disk_percent', 
            'slow_query_threshold', 'cache_hit_rate_min', 'error_rate_threshold'
        }
        
        valid_thresholds = {k: v for k, v in thresholds.items() if k in valid_keys}
        
        if valid_thresholds:
            monitoring_service.set_alert_thresholds(valid_thresholds)
            
            return JsonResponse({
                'success': True,
                'message': 'Alert thresholds updated',
                'thresholds': valid_thresholds,
                'timestamp': time.time(),
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'No valid thresholds provided',
                'timestamp': time.time(),
            }, status=400)
            
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data',
            'timestamp': time.time(),
        }, status=400)
    except Exception as e:
        logger.error(f"Update alert thresholds failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)


@login_required
@require_http_methods(["POST"])
def toggle_monitoring(request) -> JsonResponse:
    """Enable or disable monitoring"""
    try:
        data = json.loads(request.body)
        enabled = data.get('enabled', True)
        
        monitoring_service.enable_monitoring(enabled)
        
        return JsonResponse({
            'success': True,
            'message': f'Monitoring {"enabled" if enabled else "disabled"}',
            'enabled': enabled,
            'timestamp': time.time(),
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data',
            'timestamp': time.time(),
        }, status=400)
    except Exception as e:
        logger.error(f"Toggle monitoring failed: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'timestamp': time.time(),
        }, status=500)
