"""
Disambiguation views for handling ambiguous annotations.

These views provide functionality for viewing and resolving ambiguous annotations
that have multiple possible lemmas stored in the ambiguity field.
"""

from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_http_methods
import json
import logging

from core.services.morpheus_annotation_service import morpheus_annotation_service

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["GET"])
def get_ambiguous_annotations_view(request):
    """
    Get all annotations that have ambiguity (multiple possible lemmas).
    
    Query parameters:
    - ps_id: Optional PS record ID to filter by
    - limit: Maximum number of annotations to return (default: 100)
    """
    try:
        ps_id = request.GET.get('ps_id')
        limit = int(request.GET.get('limit', 100))
        
        if ps_id:
            ps_id = int(ps_id)
        
        annotations = morpheus_annotation_service.get_ambiguous_annotations(ps_id)
        
        # Apply limit
        if limit > 0:
            annotations = annotations[:limit]
        
        return JsonResponse({
            'success': True,
            'annotations': annotations,
            'count': len(annotations),
            'ps_id': ps_id
        })
        
    except Exception as e:
        logger.error(f"Error getting ambiguous annotations: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
def disambiguate_annotation_view(request):
    """
    Disambiguate a single annotation by selecting the correct lemma.
    
    Body:
    {
        "annotation_id": 123,
        "selected_lemma": "λόγος"
    }
    """
    try:
        data = json.loads(request.body)
        annotation_id = data.get('annotation_id')
        selected_lemma = data.get('selected_lemma')
        
        if not annotation_id or not selected_lemma:
            return JsonResponse({
                'success': False,
                'error': 'annotation_id and selected_lemma are required'
            }, status=400)
        
        result = morpheus_annotation_service.disambiguate_annotation(
            annotation_id, 
            selected_lemma, 
            request.user
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error disambiguating annotation: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
def batch_disambiguate_view(request):
    """
    Batch disambiguate multiple annotations.
    
    Body:
    {
        "disambiguations": [
            {"annotation_id": 123, "selected_lemma": "λόγος"},
            {"annotation_id": 124, "selected_lemma": "λέγω"}
        ]
    }
    """
    try:
        data = json.loads(request.body)
        disambiguations = data.get('disambiguations', [])
        
        if not disambiguations:
            return JsonResponse({
                'success': False,
                'error': 'disambiguations array is required'
            }, status=400)
        
        result = morpheus_annotation_service.batch_disambiguate(
            disambiguations, 
            request.user
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error batch disambiguating: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def disambiguation_stats_view(request):
    """
    Get statistics about ambiguous annotations.
    
    Returns:
    - Total ambiguous annotations
    - Ambiguous annotations by PS record
    - Ambiguous annotations by tag
    """
    try:
        from core.models import UnifiedAnnotation
        from django.db.models import Count
        
        # Total ambiguous annotations
        total_ambiguous = UnifiedAnnotation.objects.filter(
            parsing_options__isnull=False,
            overriding_parse__isnull=True
        ).count()
        
        # Ambiguous annotations by PS record
        ambiguous_by_ps = UnifiedAnnotation.objects.filter(
            parsing_options__isnull=False,
            overriding_parse__isnull=True
        ).values('source_name').annotate(count=Count('id')).order_by('-count')
        
        # Ambiguous annotations by tag
        ambiguous_by_tag = UnifiedAnnotation.objects.filter(
            parsing_options__isnull=False,
            overriding_parse__isnull=True
        ).values('target_name').annotate(count=Count('id')).order_by('-count')
        
        return JsonResponse({
            'success': True,
            'total_ambiguous': total_ambiguous,
            'ambiguous_by_ps': list(ambiguous_by_ps),
            'ambiguous_by_tag': list(ambiguous_by_tag)
        })
        
    except Exception as e:
        logger.error(f"Error getting disambiguation stats: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

