from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from core.models import UnifiedAnnotation, UserProfile
import json


def can_access_disambiguator(user):
    """Check if user can access the Disambiguator tool"""
    if not user or not user.is_authenticated:
        return False
    
    # Superusers always have access
    if user.is_superuser:
        return True
    
    try:
        profile = UserProfile.objects.get(user=user)
        return profile.can_access_disambiguator
    except UserProfile.DoesNotExist:
        return False


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters first
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page_number = int(request.GET.get('page', 1))
    
    # Build optimized query - defer heavy fields for pages > 1
    # For page 1: Full data for initial view
    # For pages > 1: Defer morphology fields that aren't displayed
    if page_number == 1:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    else:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').defer(
            'morphological_analysis', 'disambiguated_morphology',
            'ambi_dependency', 'disambiguated_dependency',
            'ambi_semantics', 'disambiguated_semantics'
        ).filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries and pages > 1
    if search or page_number > 1:
        total_annotations = None
    else:
        total_annotations = annotations.count()
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    context = {
        'annotations': page_obj,
        'total_annotations': total_annotations,
        'search': search,
        'annotation_type': annotation_type,
        'source_type': source_type,
        'target_type': target_type,
        'language_filter': language_filter,
        'user_filter': user_filter,
        'allowed_languages': allowed_languages,
        'users': users,
        'annotation_types': ['Manual', 'Semi-Auto', 'Auto'],
        'source_types': ['ps', 'qu', 'tag'],
        'target_types': ['tag', 'ps', 'qu', 'tag_relationship'],
        'has_permission': True,  # Required for usertools block
        'user': request.user,  # Required for usertools block
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
        source_type='ps',
        target_type='tag'
    )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Paginate efficiently - for search queries, use a more efficient approach
    if search:
        # For search queries, use offset/limit instead of Paginator to avoid COUNT
        offset = (page - 1) * per_page
        limit = per_page
        
        # Get the results directly with limit
        annotations_list = list(annotations[offset:offset + limit])
        
        # Create a mock page object
        class MockPage:
            def __init__(self, object_list, page, per_page):
                self.object_list = object_list
                self.number = page
                self.per_page = per_page
                self.has_next = len(object_list) == per_page
                self.has_previous = page > 1
                self.count = None  # We don't know the total count for search queries
            
            def __iter__(self):
                return iter(self.object_list)
        
        page_obj = MockPage(annotations_list, page, per_page)
    else:
        # For non-search queries, use normal pagination
        paginator = Paginator(annotations, per_page)
        page_obj = paginator.get_page(page)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        annotations_data.append({
            'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.get_source_name(),
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.get_target_name(),
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'ambi_lemma': annotation.ambi_lemma,
            'disambiguated_lemma': annotation.disambiguated_lemma,
            'morphological_analysis': annotation.morphological_analysis,
            'disambiguated_morphology': annotation.disambiguated_morphology,
            'ambi_dependency': annotation.ambi_dependency,
            'disambiguated_dependency': annotation.disambiguated_dependency,
            'ambi_semantics': annotation.ambi_semantics,
            'disambiguated_semantics': annotation.disambiguated_semantics,
            'language': annotation.language,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if search:
        # For search queries, we don't have total count
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
        })
    else:
        # For non-search queries, use normal pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': paginator.count,
            'page': page,
            'per_page': per_page,
            'num_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        })


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def update_annotation(request, annotation_id):
    """Update a specific annotation"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    
    try:
        annotation = UnifiedAnnotation.objects.get(id=annotation_id)
        
        data = json.loads(request.body)
        
        # Update fields
        if 'disambiguated_lemma' in data:
            annotation.disambiguated_lemma = data['disambiguated_lemma']
        
        if 'morphological_analysis' in data:
            annotation.morphological_analysis = data['morphological_analysis']
        
        if 'disambiguated_dependency' in data:
            annotation.disambiguated_dependency = data['disambiguated_dependency']
        
        if 'disambiguated_semantics' in data:
            annotation.disambiguated_semantics = data['disambiguated_semantics']
        
        if 'language' in data:
            annotation.language = data['language']
        
        if 'confidence' in data:
            annotation.confidence = float(data['confidence'])
        
        # Update the updated_by field
        annotation.updated_by = request.user
        
        annotation.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Annotation updated successfully',
            'annotation': {
                'id': annotation.id,
                'disambiguated_lemma': annotation.disambiguated_lemma,
                'morphological_analysis': annotation.morphological_analysis,
                'disambiguated_dependency': annotation.disambiguated_dependency,
                'disambiguated_semantics': annotation.disambiguated_semantics,
                'language': annotation.language,
                'confidence': annotation.confidence,
                'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
                'updated_by': annotation.updated_by.username,
            }
        })
        
    except UnifiedAnnotation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Annotation not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def ps_preview_api(request, ps_id):
    """API endpoint to get PS content for preview"""
    try:
        from core.models import PS
        ps = PS.objects.get(id=ps_id)
        
        return JsonResponse({
            'id': ps.id,
            'title': ps.title,
            'content_text': ps.content_text,
            'author': ps.author,
            'lang': ps.lang,
        })
    except PS.DoesNotExist:
        return JsonResponse({'error': 'PS not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def tag_preview_api(request, tag_id):
    """API endpoint to get tag information for preview matching hxfilter-with-tags hyperlink preview"""
    try:
        from core.models import Tag, UnifiedAnnotation
        from django.urls import reverse
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        
        current_tag = Tag.objects.get(id=tag_id)
        
        # Get fileable-under content (tags that this tag is fileable under)
        fileable_under_annotations = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=current_tag.id,
            target_type='tag'
        ).order_by('start_offset')
        
        # Get target tag IDs and fetch Tag objects in one query
        target_tag_ids = list(fileable_under_annotations.values_list('target_id', flat=True))
        target_tags_map = {}
        if target_tag_ids:
            target_tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=target_tag_ids)}
        
        # Build colored hyperlinks from annotations
        fileable_under_links = []
        for annotation in fileable_under_annotations:
            target_obj = target_tags_map.get(annotation.target_id)
            if target_obj:
                color = target_obj.rgb if target_obj.rgb else '#666666'
                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_obj.id}'
                link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{target_obj.name}</a>'
                fileable_under_links.append(link_html)
        
        fileable_under_content = ' '.join(fileable_under_links) if fileable_under_links else ""
        
        # Get fileable-above tags (tags that are fileable under this tag)
        fileable_above_annotations = UnifiedAnnotation.objects.filter(
            target_type='tag',
            target_id=current_tag.id,
            source_type='tag'
        )
        
        source_tag_ids = list(fileable_above_annotations.values_list('source_id', flat=True))
        fileable_above_tags = []
        if source_tag_ids:
            fileable_above_tags = Tag.objects.filter(id__in=source_tag_ids)
        
        # Create context for preview (excluding QU results as requested)
        context = {
            'current_tag': current_tag,
            'fileable_under_content': fileable_under_content,
            'fileable_above_tags': fileable_above_tags,
            'qu_results': [],  # Exclude QU results as requested
            'qu_count': 0,
        }
        
        # Render the preview template
        html = render_to_string('admin/core/hyperlink_preview.html', context, request=request)
        return HttpResponse(html)
        
    except Tag.DoesNotExist:
        return HttpResponse('<div class="preview-error">Tag not found</div>', status=404)
    except Exception as e:
        return HttpResponse(f'<div class="preview-error">Error: {str(e)}</div>', status=500)

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from core.models import UnifiedAnnotation, UserProfile
import json


def can_access_disambiguator(user):
    """Check if user can access the Disambiguator tool"""
    if not user or not user.is_authenticated:
        return False
    
    # Superusers always have access
    if user.is_superuser:
        return True
    
    try:
        profile = UserProfile.objects.get(user=user)
        return profile.can_access_disambiguator
    except UserProfile.DoesNotExist:
        return False


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters first
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page_number = int(request.GET.get('page', 1))
    
    # Build optimized query - defer heavy fields for pages > 1
    # For page 1: Full data for initial view
    # For pages > 1: Defer morphology fields that aren't displayed
    if page_number == 1:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    else:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').defer(
            'morphological_analysis', 'disambiguated_morphology',
            'ambi_dependency', 'disambiguated_dependency',
            'ambi_semantics', 'disambiguated_semantics'
        ).filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries and pages > 1
    if search or page_number > 1:
        total_annotations = None
    else:
        total_annotations = annotations.count()
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    context = {
        'annotations': page_obj,
        'total_annotations': total_annotations,
        'search': search,
        'annotation_type': annotation_type,
        'source_type': source_type,
        'target_type': target_type,
        'language_filter': language_filter,
        'user_filter': user_filter,
        'allowed_languages': allowed_languages,
        'users': users,
        'annotation_types': ['Manual', 'Semi-Auto', 'Auto'],
        'source_types': ['ps', 'qu', 'tag'],
        'target_types': ['tag', 'ps', 'qu', 'tag_relationship'],
        'has_permission': True,  # Required for usertools block
        'user': request.user,  # Required for usertools block
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
        source_type='ps',
        target_type='tag'
    )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Paginate efficiently - for search queries, use a more efficient approach
    if search:
        # For search queries, use offset/limit instead of Paginator to avoid COUNT
        offset = (page - 1) * per_page
        limit = per_page
        
        # Get the results directly with limit
        annotations_list = list(annotations[offset:offset + limit])
        
        # Create a mock page object
        class MockPage:
            def __init__(self, object_list, page, per_page):
                self.object_list = object_list
                self.number = page
                self.per_page = per_page
                self.has_next = len(object_list) == per_page
                self.has_previous = page > 1
                self.count = None  # We don't know the total count for search queries
            
            def __iter__(self):
                return iter(self.object_list)
        
        page_obj = MockPage(annotations_list, page, per_page)
    else:
        # For non-search queries, use normal pagination
        paginator = Paginator(annotations, per_page)
        page_obj = paginator.get_page(page)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        annotations_data.append({
            'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.get_source_name(),
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.get_target_name(),
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'ambi_lemma': annotation.ambi_lemma,
            'disambiguated_lemma': annotation.disambiguated_lemma,
            'morphological_analysis': annotation.morphological_analysis,
            'disambiguated_morphology': annotation.disambiguated_morphology,
            'ambi_dependency': annotation.ambi_dependency,
            'disambiguated_dependency': annotation.disambiguated_dependency,
            'ambi_semantics': annotation.ambi_semantics,
            'disambiguated_semantics': annotation.disambiguated_semantics,
            'language': annotation.language,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if search:
        # For search queries, we don't have total count
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
        })
    else:
        # For non-search queries, use normal pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': paginator.count,
            'page': page,
            'per_page': per_page,
            'num_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        })


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def update_annotation(request, annotation_id):
    """Update a specific annotation"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    
    try:
        annotation = UnifiedAnnotation.objects.get(id=annotation_id)
        
        data = json.loads(request.body)
        
        # Update fields
        if 'disambiguated_lemma' in data:
            annotation.disambiguated_lemma = data['disambiguated_lemma']
        
        if 'morphological_analysis' in data:
            annotation.morphological_analysis = data['morphological_analysis']
        
        if 'disambiguated_dependency' in data:
            annotation.disambiguated_dependency = data['disambiguated_dependency']
        
        if 'disambiguated_semantics' in data:
            annotation.disambiguated_semantics = data['disambiguated_semantics']
        
        if 'language' in data:
            annotation.language = data['language']
        
        if 'confidence' in data:
            annotation.confidence = float(data['confidence'])
        
        # Update the updated_by field
        annotation.updated_by = request.user
        
        annotation.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Annotation updated successfully',
            'annotation': {
                'id': annotation.id,
                'disambiguated_lemma': annotation.disambiguated_lemma,
                'morphological_analysis': annotation.morphological_analysis,
                'disambiguated_dependency': annotation.disambiguated_dependency,
                'disambiguated_semantics': annotation.disambiguated_semantics,
                'language': annotation.language,
                'confidence': annotation.confidence,
                'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
                'updated_by': annotation.updated_by.username,
            }
        })
        
    except UnifiedAnnotation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Annotation not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def ps_preview_api(request, ps_id):
    """API endpoint to get PS content for preview"""
    try:
        from core.models import PS
        ps = PS.objects.get(id=ps_id)
        
        return JsonResponse({
            'id': ps.id,
            'title': ps.title,
            'content_text': ps.content_text,
            'author': ps.author,
            'lang': ps.lang,
        })
    except PS.DoesNotExist:
        return JsonResponse({'error': 'PS not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def tag_preview_api(request, tag_id):
    """API endpoint to get tag information for preview matching hxfilter-with-tags hyperlink preview"""
    try:
        from core.models import Tag, UnifiedAnnotation
        from django.urls import reverse
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        
        current_tag = Tag.objects.get(id=tag_id)
        
        # Get fileable-under content (tags that this tag is fileable under)
        fileable_under_annotations = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=current_tag.id,
            target_type='tag'
        ).order_by('start_offset')
        
        # Get target tag IDs and fetch Tag objects in one query
        target_tag_ids = list(fileable_under_annotations.values_list('target_id', flat=True))
        target_tags_map = {}
        if target_tag_ids:
            target_tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=target_tag_ids)}
        
        # Build colored hyperlinks from annotations
        fileable_under_links = []
        for annotation in fileable_under_annotations:
            target_obj = target_tags_map.get(annotation.target_id)
            if target_obj:
                color = target_obj.rgb if target_obj.rgb else '#666666'
                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_obj.id}'
                link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{target_obj.name}</a>'
                fileable_under_links.append(link_html)
        
        fileable_under_content = ' '.join(fileable_under_links) if fileable_under_links else ""
        
        # Get fileable-above tags (tags that are fileable under this tag)
        fileable_above_annotations = UnifiedAnnotation.objects.filter(
            target_type='tag',
            target_id=current_tag.id,
            source_type='tag'
        )
        
        source_tag_ids = list(fileable_above_annotations.values_list('source_id', flat=True))
        fileable_above_tags = []
        if source_tag_ids:
            fileable_above_tags = Tag.objects.filter(id__in=source_tag_ids)
        
        # Create context for preview (excluding QU results as requested)
        context = {
            'current_tag': current_tag,
            'fileable_under_content': fileable_under_content,
            'fileable_above_tags': fileable_above_tags,
            'qu_results': [],  # Exclude QU results as requested
            'qu_count': 0,
        }
        
        # Render the preview template
        html = render_to_string('admin/core/hyperlink_preview.html', context, request=request)
        return HttpResponse(html)
        
    except Tag.DoesNotExist:
        return HttpResponse('<div class="preview-error">Tag not found</div>', status=404)
    except Exception as e:
        return HttpResponse(f'<div class="preview-error">Error: {str(e)}</div>', status=500)

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from core.models import UnifiedAnnotation, UserProfile
import json


def can_access_disambiguator(user):
    """Check if user can access the Disambiguator tool"""
    if not user or not user.is_authenticated:
        return False
    
    # Superusers always have access
    if user.is_superuser:
        return True
    
    try:
        profile = UserProfile.objects.get(user=user)
        return profile.can_access_disambiguator
    except UserProfile.DoesNotExist:
        return False


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters first
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page_number = int(request.GET.get('page', 1))
    
    # Build optimized query - defer heavy fields for pages > 1
    # For page 1: Full data for initial view
    # For pages > 1: Defer morphology fields that aren't displayed
    if page_number == 1:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    else:
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').defer(
            'morphological_analysis', 'disambiguated_morphology',
            'ambi_dependency', 'disambiguated_dependency',
            'ambi_semantics', 'disambiguated_semantics'
        ).filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries and pages > 1
    if search or page_number > 1:
        total_annotations = None
    else:
        total_annotations = annotations.count()
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    context = {
        'annotations': page_obj,
        'total_annotations': total_annotations,
        'search': search,
        'annotation_type': annotation_type,
        'source_type': source_type,
        'target_type': target_type,
        'language_filter': language_filter,
        'user_filter': user_filter,
        'allowed_languages': allowed_languages,
        'users': users,
        'annotation_types': ['Manual', 'Semi-Auto', 'Auto'],
        'source_types': ['ps', 'qu', 'tag'],
        'target_types': ['tag', 'ps', 'qu', 'tag_relationship'],
        'has_permission': True,  # Required for usertools block
        'user': request.user,  # Required for usertools block
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # Get user's allowed languages
    # Superusers can see all languages (no filtering)
    if request.user.is_superuser:
        allowed_languages = None  # None means no language restriction
    else:
        try:
            profile = UserProfile.objects.get(user=request.user)
            allowed_languages = profile.disambiguator_languages or []
            # Normalize to match database values
            allowed_languages = [lang if lang else None for lang in allowed_languages]
        except UserProfile.DoesNotExist:
            allowed_languages = []
    
    # Get filter parameters
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
        source_type='ps',
        target_type='tag'
    )
    
    # Filter by user's allowed languages first (most selective)
    if allowed_languages is not None:  # None means superuser - no filter
        if allowed_languages:  # List with languages
            annotations = annotations.filter(language__in=allowed_languages)
        else:  # Empty list - user has no permissions
            annotations = UnifiedAnnotation.objects.none()
    
    # Apply additional filters with optimized search
    if search:
        # Use more efficient search by limiting to most relevant fields first
        search_conditions = Q()
        
        # Search in lemma fields first (most selective)
        if search.strip():
            search_conditions |= Q(ambi_lemma__icontains=search)
            search_conditions |= Q(disambiguated_lemma__icontains=search)
            
            # Only search in text fields if search term is not too long
            if len(search) <= 50:  # Limit search to reasonable length
                search_conditions |= Q(snippet__icontains=search)
                search_conditions |= Q(source_name__icontains=search)
                search_conditions |= Q(target_name__icontains=search)
        
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(language=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Paginate efficiently - for search queries, use a more efficient approach
    if search:
        # For search queries, use offset/limit instead of Paginator to avoid COUNT
        offset = (page - 1) * per_page
        limit = per_page
        
        # Get the results directly with limit
        annotations_list = list(annotations[offset:offset + limit])
        
        # Create a mock page object
        class MockPage:
            def __init__(self, object_list, page, per_page):
                self.object_list = object_list
                self.number = page
                self.per_page = per_page
                self.has_next = len(object_list) == per_page
                self.has_previous = page > 1
                self.count = None  # We don't know the total count for search queries
            
            def __iter__(self):
                return iter(self.object_list)
        
        page_obj = MockPage(annotations_list, page, per_page)
    else:
        # For non-search queries, use normal pagination
        paginator = Paginator(annotations, per_page)
        page_obj = paginator.get_page(page)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        annotations_data.append({
            'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.get_source_name(),
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.get_target_name(),
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'ambi_lemma': annotation.ambi_lemma,
            'disambiguated_lemma': annotation.disambiguated_lemma,
            'morphological_analysis': annotation.morphological_analysis,
            'disambiguated_morphology': annotation.disambiguated_morphology,
            'ambi_dependency': annotation.ambi_dependency,
            'disambiguated_dependency': annotation.disambiguated_dependency,
            'ambi_semantics': annotation.ambi_semantics,
            'disambiguated_semantics': annotation.disambiguated_semantics,
            'language': annotation.language,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if search:
        # For search queries, we don't have total count
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
        })
    else:
        # For non-search queries, use normal pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': paginator.count,
            'page': page,
            'per_page': per_page,
            'num_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        })


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def update_annotation(request, annotation_id):
    """Update a specific annotation"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    
    try:
        annotation = UnifiedAnnotation.objects.get(id=annotation_id)
        
        data = json.loads(request.body)
        
        # Update fields
        if 'disambiguated_lemma' in data:
            annotation.disambiguated_lemma = data['disambiguated_lemma']
        
        if 'morphological_analysis' in data:
            annotation.morphological_analysis = data['morphological_analysis']
        
        if 'disambiguated_dependency' in data:
            annotation.disambiguated_dependency = data['disambiguated_dependency']
        
        if 'disambiguated_semantics' in data:
            annotation.disambiguated_semantics = data['disambiguated_semantics']
        
        if 'language' in data:
            annotation.language = data['language']
        
        if 'confidence' in data:
            annotation.confidence = float(data['confidence'])
        
        # Update the updated_by field
        annotation.updated_by = request.user
        
        annotation.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Annotation updated successfully',
            'annotation': {
                'id': annotation.id,
                'disambiguated_lemma': annotation.disambiguated_lemma,
                'morphological_analysis': annotation.morphological_analysis,
                'disambiguated_dependency': annotation.disambiguated_dependency,
                'disambiguated_semantics': annotation.disambiguated_semantics,
                'language': annotation.language,
                'confidence': annotation.confidence,
                'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
                'updated_by': annotation.updated_by.username,
            }
        })
        
    except UnifiedAnnotation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Annotation not found'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def ps_preview_api(request, ps_id):
    """API endpoint to get PS content for preview"""
    try:
        from core.models import PS
        ps = PS.objects.get(id=ps_id)
        
        return JsonResponse({
            'id': ps.id,
            'title': ps.title,
            'content_text': ps.content_text,
            'author': ps.author,
            'lang': ps.lang,
        })
    except PS.DoesNotExist:
        return JsonResponse({'error': 'PS not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def tag_preview_api(request, tag_id):
    """API endpoint to get tag information for preview matching hxfilter-with-tags hyperlink preview"""
    try:
        from core.models import Tag, UnifiedAnnotation
        from django.urls import reverse
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        
        current_tag = Tag.objects.get(id=tag_id)
        
        # Get fileable-under content (tags that this tag is fileable under)
        fileable_under_annotations = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=current_tag.id,
            target_type='tag'
        ).order_by('start_offset')
        
        # Get target tag IDs and fetch Tag objects in one query
        target_tag_ids = list(fileable_under_annotations.values_list('target_id', flat=True))
        target_tags_map = {}
        if target_tag_ids:
            target_tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=target_tag_ids)}
        
        # Build colored hyperlinks from annotations
        fileable_under_links = []
        for annotation in fileable_under_annotations:
            target_obj = target_tags_map.get(annotation.target_id)
            if target_obj:
                color = target_obj.rgb if target_obj.rgb else '#666666'
                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_obj.id}'
                link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{target_obj.name}</a>'
                fileable_under_links.append(link_html)
        
        fileable_under_content = ' '.join(fileable_under_links) if fileable_under_links else ""
        
        # Get fileable-above tags (tags that are fileable under this tag)
        fileable_above_annotations = UnifiedAnnotation.objects.filter(
            target_type='tag',
            target_id=current_tag.id,
            source_type='tag'
        )
        
        source_tag_ids = list(fileable_above_annotations.values_list('source_id', flat=True))
        fileable_above_tags = []
        if source_tag_ids:
            fileable_above_tags = Tag.objects.filter(id__in=source_tag_ids)
        
        # Create context for preview (excluding QU results as requested)
        context = {
            'current_tag': current_tag,
            'fileable_under_content': fileable_under_content,
            'fileable_above_tags': fileable_above_tags,
            'qu_results': [],  # Exclude QU results as requested
            'qu_count': 0,
        }
        
        # Render the preview template
        html = render_to_string('admin/core/hyperlink_preview.html', context, request=request)
        return HttpResponse(html)
        
    except Tag.DoesNotExist:
        return HttpResponse('<div class="preview-error">Tag not found</div>', status=404)
    except Exception as e:
        return HttpResponse(f'<div class="preview-error">Error: {str(e)}</div>', status=500)
