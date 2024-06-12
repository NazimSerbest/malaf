"""
Admin views for PS-PS2 synchronization management
"""

from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.http import JsonResponse
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from core.services.ps_service import PSService
from core.signals import sync_all_ps_to_ps2
import json
import logging

logger = logging.getLogger(__name__)


@staff_member_required
def ps_ps2_sync_status(request):
    """
    Display PS-PS2 synchronization status
    """
    ps_service = PSService()
    sync_status = ps_service.check_ps_ps2_sync_status()
    
    context = {
        'title': 'PS-PS2 Synchronization Status',
        'sync_status': sync_status,
        'is_synchronized': sync_status.get('is_synchronized', False),
        'total_ps': sync_status.get('total_ps', 0),
        'total_ps2': sync_status.get('total_ps2', 0),
        'synced_ps': sync_status.get('synced_ps', 0),
        'sync_percentage': sync_status.get('sync_percentage', 0),
        'ps_without_ps2': sync_status.get('ps_without_ps2', []),
        'ps2_without_ps': sync_status.get('ps2_without_ps', []),
    }
    
    return render(request, 'admin/core/ps_ps2_sync_status.html', context)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def sync_ps_to_ps2(request):
    """
    AJAX endpoint to trigger PS to PS2 synchronization
    """
    try:
        data = json.loads(request.body)
        force = data.get('force', False)
        
        if force:
            # Force sync - create PS2 records for all PS records
            from django.db import transaction
            from core.models import PS, PS2
            
            created_count = 0
            with transaction.atomic():
                ps_records = PS.objects.all()
                for ps_record in ps_records:
                    ps2_record, created = PS2.objects.get_or_create(
                        name=ps_record.name,
                        defaults={
                            'editions': '',
                            'commentaries': ''
                        }
                    )
                    if created:
                        created_count += 1
            
            return JsonResponse({
                'success': True,
                'message': f'Force synchronization completed: {created_count} PS2 records created',
                'created_count': created_count
            })
        else:
            # Normal sync using signal function
            result = sync_all_ps_to_ps2()
            
            if result['success']:
                return JsonResponse({
                    'success': True,
                    'message': f'Synchronization completed: {result["ps2_created"]} PS2 records created',
                    'created_count': result['ps2_created']
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': result['error']
                })
                
    except Exception as e:
        logger.error(f"Error in PS-PS2 sync: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def cleanup_orphaned_ps2(request):
    """
    AJAX endpoint to remove orphaned PS2 records (PS2 records without corresponding PS records)
    """
    try:
        from django.db import transaction
        from core.models import PS, PS2
        
        with transaction.atomic():
            # Find PS2 records without corresponding PS records
            orphaned_ps2 = []
            for ps2_record in PS2.objects.all():
                if not PS.objects.filter(name=ps2_record.name).exists():
                    orphaned_ps2.append(ps2_record.name)
            
            # Delete orphaned PS2 records
            deleted_count = PS2.objects.filter(name__in=orphaned_ps2).delete()[0]
            
            return JsonResponse({
                'success': True,
                'message': f'Cleanup completed: {deleted_count} orphaned PS2 records removed',
                'deleted_count': deleted_count,
                'orphaned_names': orphaned_ps2
            })
            
    except Exception as e:
        logger.error(f"Error in orphaned PS2 cleanup: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })
