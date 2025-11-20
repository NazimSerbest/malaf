"""
Morpheus-based tokenize views for Greek and Latin morphological analysis.

These views replace the current XML-based tokenize system with Morpheus
to generate all possible inflected forms instead of just attested ones.
"""

from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import logging

from core.services.morpheus_service import morpheus_service
from core.services.morpheus_annotation_service import morpheus_annotation_service

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["POST"])
def morpheus_greek_tokenize_view(request):
    """
    Tokenize Greek lemma using Morpheus to generate all possible forms.
    
    This replaces the current system that only provides attested forms
    from the uniqueTokens XML database.
    """
    try:
        data = json.loads(request.body)
        lemma = data.get('lemma', '').strip()
        
        if not lemma:
            return JsonResponse({
                'success': False, 
                'error': 'No lemma provided'
            }, status=400)
        
        # Check if Morpheus is available
        if not morpheus_service.is_available():
            return JsonResponse({
                'success': False,
                'error': 'Morpheus morphological analysis engine is not available. Please contact the administrator.'
            }, status=503)
        
        # Analyze the Greek lemma using Morpheus
        result = morpheus_service.analyze_greek_lemma(lemma)
        
        if result['success']:
            # Prepare response with all possible forms
            response_data = {
                'success': True,
                'tokens': result['forms'],
                'count': result['count'],
                'language': 'greek',
                'analysis': result['analysis'],
                'disambiguation': result['disambiguation'],
                'source': 'morpheus'  # Indicate this comes from Morpheus
            }
            
            # Add disambiguation information if available
            if result['disambiguation']:
                response_data['disambiguation_info'] = {
                    'message': 'Some forms correspond to multiple lemmas. Use the disambiguation field to see all possibilities.',
                    'forms_with_multiple_lemmas': list(result['disambiguation'].keys())
                }
            
            return JsonResponse(response_data)
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Failed to analyze lemma'),
                'language': 'greek'
            }, status=500)
            
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in Greek tokenize view: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
def morpheus_latin_tokenize_view(request):
    """
    Tokenize Latin lemma using Morpheus to generate all possible forms.
    
    This is the new Latin tokenize functionality using Morpheus.
    """
    try:
        data = json.loads(request.body)
        lemma = data.get('lemma', '').strip()
        
        if not lemma:
            return JsonResponse({
                'success': False, 
                'error': 'No lemma provided'
            }, status=400)
        
        # Check if Morpheus is available
        if not morpheus_service.is_available():
            return JsonResponse({
                'success': False,
                'error': 'Morpheus morphological analysis engine is not available. Please contact the administrator.'
            }, status=503)
        
        # Analyze the Latin lemma using Morpheus
        result = morpheus_service.analyze_latin_lemma(lemma)
        
        if result['success']:
            # Prepare response with all possible forms
            response_data = {
                'success': True,
                'tokens': result['forms'],
                'count': result['count'],
                'language': 'latin',
                'analysis': result['analysis'],
                'disambiguation': result['disambiguation'],
                'source': 'morpheus'  # Indicate this comes from Morpheus
            }
            
            # Add disambiguation information if available
            if result['disambiguation']:
                response_data['disambiguation_info'] = {
                    'message': 'Some forms correspond to multiple lemmas. Use the disambiguation field to see all possibilities.',
                    'forms_with_multiple_lemmas': list(result['disambiguation'].keys())
                }
            
            return JsonResponse(response_data)
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Failed to analyze lemma'),
                'language': 'latin'
            }, status=500)
            
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False, 
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error in Latin tokenize view: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def morpheus_status_view(request):
    """
    Check the status of the Morpheus service.
    
    Returns information about Morpheus availability and configuration.
    """
    try:
        is_available = morpheus_service.is_available()
        languages = morpheus_service.get_available_languages()
        
        return JsonResponse({
            'success': True,
            'morpheus_available': is_available,
            'available_languages': languages,
            'morpheus_path': morpheus_service.morpheus_path,
            'morpheus_bin': morpheus_service.morpheus_bin,
            'morpheus_lib': morpheus_service.morpheus_lib
        })
        
    except Exception as e:
        logger.error(f"Error checking Morpheus status: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Failed to check Morpheus status: {str(e)}'
        }, status=500)
