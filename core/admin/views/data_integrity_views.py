"""
Admin views for data integrity monitoring and management
"""

import json
import logging
from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from core.services.data_integrity_monitor import DataIntegrityMonitor
from core.services.import_safety_service import ImportSafetyService

logger = logging.getLogger(__name__)


@staff_member_required
def data_integrity_dashboard(request):
    """
    Main dashboard for data integrity monitoring
    """
    monitor = DataIntegrityMonitor()
    
    # Get current status
    integrity_status = monitor.check_integrity_status()
    health_score = monitor.get_health_score()
    metrics = monitor.get_integrity_metrics()
    anomalies = monitor.detect_anomalies()
    
    context = {
        'title': 'Data Integrity Dashboard',
        'integrity_status': integrity_status,
        'health_score': health_score,
        'metrics': metrics,
        'anomalies': anomalies,
    }
    
    return render(request, 'admin/core/data_integrity_dashboard.html', context)


@staff_member_required
@require_http_methods(["GET"])
def get_integrity_status(request):
    """
    AJAX endpoint to get current integrity status
    """
    try:
        monitor = DataIntegrityMonitor()
        status = monitor.check_integrity_status(force_refresh=True)
        
        return JsonResponse({
            'success': True,
            'status': status
        })
        
    except Exception as e:
        logger.error(f"Error getting integrity status: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["GET"])
def get_health_metrics(request):
    """
    AJAX endpoint to get health metrics
    """
    try:
        monitor = DataIntegrityMonitor()
        health_score = monitor.get_health_score()
        
        return JsonResponse({
            'success': True,
            'health_score': health_score
        })
        
    except Exception as e:
        logger.error(f"Error getting health metrics: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def repair_data_integrity(request):
    """
    AJAX endpoint to repair data integrity issues
    """
    try:
        data = json.loads(request.body)
        repair_type = data.get('repair_type', 'full')
        
        safety_service = ImportSafetyService()
        
        if repair_type == 'full':
            result = safety_service.full_integrity_repair()
        elif repair_type == 'duplicates':
            result = safety_service.cleanup_duplicates()
        elif repair_type == 'orphaned':
            result = safety_service.cleanup_orphaned_ps2()
        elif repair_type == 'missing':
            result = safety_service.create_missing_ps2_records()
        else:
            return JsonResponse({
                'success': False,
                'error': f'Unknown repair type: {repair_type}'
            })
        
        if result['success']:
            return JsonResponse({
                'success': True,
                'message': f'Repair completed successfully',
                'result': result
            })
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Unknown error')
            })
            
    except Exception as e:
        logger.error(f"Error repairing data integrity: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["GET"])
def get_anomalies(request):
    """
    AJAX endpoint to get current anomalies
    """
    try:
        monitor = DataIntegrityMonitor()
        anomalies = monitor.detect_anomalies()
        
        return JsonResponse({
            'success': True,
            'anomalies': anomalies
        })
        
    except Exception as e:
        logger.error(f"Error getting anomalies: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
def data_integrity_history(request):
    """
    View for data integrity history and trends
    """
    # This would typically involve storing historical data
    # For now, we'll show current status
    monitor = DataIntegrityMonitor()
    current_status = monitor.check_integrity_status()
    
    context = {
        'title': 'Data Integrity History',
        'current_status': current_status,
    }
    
    return render(request, 'admin/core/data_integrity_history.html', context)

