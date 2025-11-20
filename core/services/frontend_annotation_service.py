from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views import View
import json
import re
from core.models import PS, Tag, UnifiedAnnotation
from django.db import transaction, IntegrityError
from core.services.annotation_service import AnnotationService


class FrontendAnnotationService:
    """Service for handling frontend annotation operations"""
    
    def __init__(self):
        self.annotation_service = AnnotationService()
    
    def get_annotations_for_text(self, ps_id):
        """Get all annotations for a PS record"""
        try:
            ps = PS.objects.get(id=ps_id)
            annotations = UnifiedAnnotation.objects.filter(source_type='ps', source_id=ps.id).order_by('start_offset')
            return annotations
        except PS.DoesNotExist:
            return []
    
    def create_annotation_from_selection(self, ps_id, start_offset, end_offset, tag_id, user):
        """Create a new annotation from text selection"""
        try:
            ps = PS.objects.get(id=ps_id)
            tag = Tag.objects.get(id=tag_id)
            
            # Create new annotation atomically and idempotently with retry logic
            snippet_text = ps.content_text[start_offset:end_offset] if ps.content_text else ''

            # Determine snippet language and parsing_options
            snippet_lang = UnifiedAnnotation.detect_snippet_language(snippet_text).lower()

            # Analyze snippet immediately to populate parsing_options
            parsing_options = None
            try:
                from core.services.morpheus_service import MorpheusService
                morpheus_service = MorpheusService()

                # Use appropriate analysis method based on language
                if snippet_lang == 'greek':
                    form_result = morpheus_service.analyze_greek_form(snippet_text)
                else:
                    # Try Latin analysis first, fallback to Greek
                    form_result = morpheus_service.analyze_latin_lemma(snippet_text)
                    if not form_result['success']:
                        form_result = morpheus_service.analyze_greek_form(snippet_text)

                if form_result['success'] and form_result.get('formatted_morphology'):
                    parsing_options = form_result['formatted_morphology']
            except Exception as e:
                # Silently fail - parsing_options can remain None
                pass

            # Retry logic for database locks
            max_retries = 5  # Increased from 3 to 5
            retry_delay = 0.2  # Start with 200ms instead of 100ms

            for attempt in range(max_retries):
                try:
                    with transaction.atomic():
                        annotation, created = UnifiedAnnotation.objects.get_or_create(
                            source_type='ps',
                            source_id=ps.id,
                            start_offset=start_offset,
                            end_offset=end_offset,
                            target_type='tag',
                            target_id=tag.id,
                            defaults={
                                'source_name': ps.name,
                                'target_name': tag.name,
                                'snippet': snippet_text,
                                'snippet_lang': snippet_lang,
                                'parsing_options': parsing_options,
                                'annotation_type': 'Manual',
                                'created_by': user
                            }
                        )
                    break  # Success, exit retry loop

                except IntegrityError:
                    # Unique constraint caught a concurrent duplicate; fetch existing
                    annotation = UnifiedAnnotation.objects.filter(
                        source_type='ps', source_id=ps.id,
                        start_offset=start_offset, end_offset=end_offset,
                        target_type='tag', target_id=tag.id
                    ).first()
                    created = False
                    break  # Success, exit retry loop

                except Exception as e:
                    error_str = str(e).lower()
                    if ('database is locked' in error_str or
                        'database locked' in error_str or
                        'sqlite' in error_str and 'locked' in error_str) and attempt < max_retries - 1:
                        import time
                        time.sleep(retry_delay)
                        retry_delay = min(retry_delay * 2, 2.0)  # Exponential backoff, max 2 seconds
                        continue
                    else:
                        raise e  # Re-raise if not a lock error or max retries reached

            return {'success': True, 'annotation_id': annotation.id, 'created': created}
        except (PS.DoesNotExist, Tag.DoesNotExist) as e:
            return {'success': False, 'error': str(e)}
    
    def remove_annotation(self, annotation_id, user):
        """Remove an annotation"""
        max_retries = 3
        retry_delay = 0.1

        for attempt in range(max_retries):
            try:
                annotation = UnifiedAnnotation.objects.get(id=annotation_id)
                annotation.delete()
                return {'success': True}
            except UnifiedAnnotation.DoesNotExist:
                return {'success': False, 'error': 'Annotation not found'}
            except Exception as e:
                error_str = str(e).lower()
                if ('database is locked' in error_str or
                    'database locked' in error_str or
                    'sqlite' in error_str and 'locked' in error_str) and attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay)
                    retry_delay *= 2
                    continue
                else:
                    return {'success': False, 'error': f'Database error: {str(e)}'}
    
    def get_annotated_text_html(self, ps_id):
        """Get the annotated text as HTML with spans for annotations"""
        try:
            ps = PS.objects.get(id=ps_id)
            if not ps.content_text:
                return ps.content_text or ""
            
            # Get all annotations ordered by start offset
            annotations = UnifiedAnnotation.objects.filter(source_type='ps', source_id=ps.id).order_by('start_offset')
            
            if not annotations:
                return ps.content_text
            
            # Group annotations by position to handle overlapping annotations
            position_groups = {}
            for annotation in annotations:
                key = (annotation.start_offset, annotation.end_offset)
                if key not in position_groups:
                    position_groups[key] = []
                position_groups[key].append(annotation)
            
            # Build HTML with annotation spans
            html_parts = []
            last_end = 0
            
            for (start_offset, end_offset), annotation_list in position_groups.items():
                # Add text before this annotation
                if start_offset > last_end:
                    html_parts.append(ps.content_text[last_end:start_offset])
                
                # Add annotated text with span containing all tags for this position
                annotated_text = ps.content_text[start_offset:end_offset]
                
                # Create data attributes for all tags at this position
                tag_ids = [str(ann.target_id) for ann in annotation_list if ann.target_id]
                tag_names = [ann.target_name for ann in annotation_list]
                annotation_ids = [str(ann.id) for ann in annotation_list]
                
                # Create a single span with multiple tag attributes
                span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-ids="{",".join(tag_ids)}" data-tag-names="{",".join(tag_names)}">{annotated_text}</span>'
                html_parts.append(span_html)
                
                last_end = end_offset
            
            # Add remaining text
            if last_end < len(ps.content_text):
                html_parts.append(ps.content_text[last_end:])
            
            return ''.join(html_parts)
        except PS.DoesNotExist:
            return ""
    
    def add_annotation(self, ps_id, tag_id, snippet, user):
        """Add annotation for a specific snippet in a PS record"""
        # Check annotation permission
        from core.models import UserProfile
        if not UserProfile.can_user_annotate(user):
            return {
                'success': False,
                'error': 'You do not have permission to create annotations.'
            }
        
        try:
            ps = PS.objects.get(id=ps_id)
            tag = Tag.objects.get(id=tag_id)
            
            # Find all positions of the snippet in the text
            positions = self.annotation_service.find_snippet_positions(ps.content_text, snippet)
            
            annotations_created = 0
            annotations_skipped = 0
            
            for start_offset, end_offset in positions:
                # Check if annotation already exists for this position and tag
                existing = UnifiedAnnotation.objects.filter(
                    source_type='ps',
                    source_id=ps.id,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    target_type='tag',
                    target_id=tag.id
                ).first()
                
                if existing:
                    annotations_skipped += 1
                    continue
                
                # Create new annotation
                UnifiedAnnotation.objects.create(
                    source_type='ps',
                    source_id=ps.id,
                    source_name=ps.name,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    target_type='tag',
                    target_id=tag.id,
                    target_name=tag.name,
                    snippet=snippet,
                    snippet_lang=ps.lang if ps.lang else None,
                    created_by=user
                )
                annotations_created += 1
            
            return {
                'success': True,
                'annotations_created': annotations_created,
                'annotations_skipped': annotations_skipped,
                'start_pos': positions[0][0] if positions else None,
                'end_pos': positions[0][1] if positions else None
            }
            
        except (PS.DoesNotExist, Tag.DoesNotExist) as e:
            return {'success': False, 'error': str(e)}
        except Exception as e:
            return {'success': False, 'error': f'Error adding annotation: {str(e)}'}
    
    def batch_add_annotations(self, ps_ids, tag_ids, snippets, user):
        """Add annotations to multiple PS records"""
        results = []
        
        for ps_id in ps_ids:
            try:
                ps = PS.objects.get(id=ps_id)
                ps_results = []
                
                for snippet in snippets:
                    # Find snippet positions in content_text
                    positions = self.annotation_service.find_snippet_positions(ps.content_text, snippet)
                    
                    for start_offset, end_offset in positions:
                        for tag_id in tag_ids:
                            try:
                                tag = Tag.objects.get(id=tag_id)
                                
                                # Check if annotation already exists
                                existing = UnifiedAnnotation.objects.filter(
                                    source_ps=ps,
                                    start_offset=start_offset,
                                    end_offset=end_offset,
                                    tag=tag
                                ).first()
                                
                                if not existing:
                                    annotation = UnifiedAnnotation.objects.create(
                                        source_ps=ps,
                                        start_offset=start_offset,
                                        end_offset=end_offset,
                                        tag=tag,
                                        created_by=user
                                    )
                                    ps_results.append({
                                        'success': True,
                                        'annotation_id': annotation.id,
                                        'snippet': snippet,
                                        'tag': tag.name
                                    })
                                else:
                                    ps_results.append({
                                        'success': False,
                                        'error': 'Annotation already exists',
                                        'snippet': snippet,
                                        'tag': tag.name
                                    })
                            except Tag.DoesNotExist:
                                ps_results.append({
                                    'success': False,
                                    'error': f'Tag {tag_id} not found',
                                    'snippet': snippet,
                                    'tag_id': tag_id
                                })
                
                results.append({
                    'ps_id': ps_id,
                    'ps_name': ps.name,
                    'results': ps_results
                })
                
            except PS.DoesNotExist:
                results.append({
                    'ps_id': ps_id,
                    'error': 'PS record not found'
                })
        
        return results
    
    def batch_remove_annotations(self, ps_ids, tag_ids, snippets, user):
        """Remove annotations from multiple PS records"""
        results = []
        
        for ps_id in ps_ids:
            try:
                ps = PS.objects.get(id=ps_id)
                ps_results = []
                
                for snippet in snippets:
                    # Find snippet positions in content_text
                    positions = self.annotation_service.find_snippet_positions(ps.content_text, snippet)
                    
                    for start_offset, end_offset in positions:
                        for tag_id in tag_ids:
                            try:
                                tag = Tag.objects.get(id=tag_id)
                                
                                # Find and remove annotations
                                annotations = UnifiedAnnotation.objects.filter(
                                    source_type='ps',
                                    source_id=ps.id,
                                    start_offset=start_offset,
                                    end_offset=end_offset,
                                    target_type='tag',
                                    target_id=tag.id
                                )
                                
                                deleted_count = annotations.count()
                                # Delete annotations individually to ensure signals are fired
                                deleted_annotations = list(annotations)
                                for annotation in deleted_annotations:
                                    annotation.delete()
                                
                                ps_results.append({
                                    'success': True,
                                    'deleted_count': deleted_count,
                                    'snippet': snippet,
                                    'tag': tag.name
                                })
                                
                            except Tag.DoesNotExist:
                                ps_results.append({
                                    'success': False,
                                    'error': f'Tag {tag_id} not found',
                                    'snippet': snippet,
                                    'tag_id': tag_id
                                })
                
                results.append({
                    'ps_id': ps_id,
                    'ps_name': ps.name,
                    'results': ps_results
                })
                
            except PS.DoesNotExist:
                results.append({
                    'ps_id': ps_id,
                    'error': 'PS record not found'
                })
        
        return results


# AJAX Views for frontend operations
@csrf_exempt
@require_http_methods(["POST"])
@login_required
def create_annotation_view(request):
    """AJAX view to create a new annotation"""
    # Check annotation permission
    from core.models import UserProfile
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False, 
            'error': 'You do not have permission to create annotations. Please contact an administrator.'
        })
    
    try:
        data = json.loads(request.body)
        ps_id = data.get('ps_id')
        start_offset = data.get('start_offset')
        end_offset = data.get('end_offset')
        tag_id = data.get('tag_id')
        
        service = FrontendAnnotationService()
        result = service.create_annotation_from_selection(ps_id, start_offset, end_offset, tag_id, request.user)
        
        return JsonResponse(result)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def remove_annotation_view(request):
    """AJAX view to remove an annotation"""
    # Check annotation permission
    from core.models import UserProfile
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to remove annotations. Please contact an administrator.'
        })

    try:
        data = json.loads(request.body)
        annotation_id = data.get('annotation_id')
        
        service = FrontendAnnotationService()
        result = service.remove_annotation(annotation_id, request.user)
        
        return JsonResponse(result)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@require_http_methods(["GET"])
@login_required
def get_annotated_text_view(request):
    """AJAX view to get annotated text as HTML"""
    try:
        ps_id = request.GET.get('ps_id')

        service = FrontendAnnotationService()
        html = service.get_annotated_text_html(ps_id)

        response = JsonResponse({'success': True, 'html': html})
        # Prevent caching of annotation data
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response
    except Exception as e:
        response = JsonResponse({'success': False, 'error': str(e)})
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def batch_add_annotations_view(request):
    """AJAX view to batch add annotations"""
    # Check annotation permission
    from core.models import UserProfile
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to add annotations. Please contact an administrator.'
        })

    try:
        data = json.loads(request.body)
        ps_ids = data.get('ps_ids', [])
        tag_ids = data.get('tag_ids', [])
        snippets = data.get('snippets', [])
        
        service = FrontendAnnotationService()
        results = service.batch_add_annotations(ps_ids, tag_ids, snippets, request.user)
        
        return JsonResponse({'success': True, 'results': results})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def remove_annotations_view(request):
    """AJAX view to remove multiple annotations by ID"""
    # Check annotation permission
    from core.models import UserProfile
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to remove annotations. Please contact an administrator.'
        })

    try:
        data = json.loads(request.body)
        annotation_ids = data.get('annotation_ids', [])
        
        if not annotation_ids:
            return JsonResponse({'success': False, 'error': 'No annotation IDs provided'})
        
        service = FrontendAnnotationService()
        removed_count = 0
        errors = []
        
        for annotation_id in annotation_ids:
            try:
                result = service.remove_annotation(annotation_id, request.user)
                if result['success']:
                    removed_count += 1
                else:
                    errors.append(f"Annotation {annotation_id}: {result['error']}")
            except Exception as e:
                errors.append(f"Annotation {annotation_id}: {str(e)}")
        
        if errors:
            return JsonResponse({
                'success': False, 
                'error': f"Removed {removed_count} annotations. Errors: {'; '.join(errors)}"
            })
        
        return JsonResponse({
            'success': True,
            'removed_count': removed_count
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@csrf_exempt
@require_http_methods(["POST"])
@login_required
def batch_remove_annotations_view(request):
    """AJAX view to batch remove annotations"""
    # Check annotation permission
    from core.models import UserProfile
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to remove annotations. Please contact an administrator.'
        })

    try:
        data = json.loads(request.body)
        ps_ids = data.get('ps_ids', [])
        tag_ids = data.get('tag_ids', [])
        snippets = data.get('snippets', [])
        
        service = FrontendAnnotationService()
        results = service.batch_remove_annotations(ps_ids, tag_ids, snippets, request.user)
        
        return JsonResponse({'success': True, 'results': results})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})
