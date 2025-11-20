from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.core.cache import cache
from core.models import UnifiedAnnotation, UserProfile, Tag, DisambiguationTask
import json


def can_access_disambiguator(user):
    """Check if user can access the Disambiguator tool"""
    if not user or not user.is_authenticated:
        return False

    # Superusers always have access
    if user.is_superuser:
        return True

    # Staff users can access the Disambiguator page (but will be in read-only mode)
    if user.is_staff:
        return True

    # Check can_disambiguate permission instead of can_access_disambiguator
    return UserProfile.can_user_disambiguate(user)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters first
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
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
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries, pages > 1, and large unfiltered datasets
    has_search = snippet_search or source_search or lemma_search or tag_search
    has_filters = has_search or annotation_type or source_type or target_type or language_filter or user_filter

    if has_filters or page_number > 1:
        total_annotations = None
    else:
        # For unfiltered queries, check if dataset is potentially large (>1000 records)
        # Use a fast approximate count first
        try:
            # Quick estimate using LIMIT/OFFSET for large datasets
            approx_count = annotations[:1001].count()
            if approx_count >= 1000:
                total_annotations = "1000+"  # Indicate large dataset without expensive count
            else:
                total_annotations = approx_count
        except Exception:
            # Fallback to None if count fails
            total_annotations = None
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    # Get tags for the dropdown
    tags = Tag.objects.all().values('id', 'name').order_by('name')[:2000]  # Increased limit for more tag options

    # Determine if user is in read-only mode
    # Staff users (non-superusers) can view but not edit
    is_read_only = request.user.is_staff and not request.user.is_superuser

    context = {
        'annotations': page_obj,
        'tags': tags,
        'total_annotations': total_annotations,
        'snippet_search': snippet_search,
        'source_search': source_search,
        'lemma_search': lemma_search,
        'tag_search': tag_search,  # Keep for backward compatibility
        'tag_id': tag_id,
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
        'is_read_only': is_read_only,  # Add read-only flag for staff users
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').only(
        'id', 'snippet', 'source_type', 'source_id', 'source_name', 'target_type',
        'target_id', 'target_name', 'annotation_type', 'start_offset', 'end_offset',
        'parsing_options', 'overriding_parse', 'snippet_lang', 'confidence',
        'created_at', 'updated_at', 'created_by__username', 'updated_by__username'
    ).filter(
        source_type='ps',
        target_type='tag'
    )  # LIMIT: Prevent processing too many records for performance
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    # Apply limit after ordering to prevent "Cannot reorder a query once a slice has been taken" error
    annotations = annotations[:5000]

    # Paginate efficiently - for search queries, use cursor-based pagination
    has_search = snippet_search or source_search or lemma_search or tag_search
    if has_search:
        # For search queries, use cursor-based pagination to avoid slow offset/limit
        # Use a cache key based on filters and page to cache results
        cache_key = f"disambiguator_search_{hash(str(search_conditions))}_{page}_{per_page}"
        cached_result = cache.get(cache_key)


        if cached_result:

            # Reconstruct MockPage from cached dictionary

            if isinstance(cached_result, dict) and cached_result.get('is_mock_page'):

                class MockPage:

                    def __init__(self, data):

                        self.object_list = data['object_list']

                        self.number = data['number']

                        self.per_page = data['per_page']

                        self.has_next = data['has_next']

                        self.has_previous = data['has_previous']

                        self.count = data['count']

                        self.next_cursor = data['next_cursor']

        

                    def __iter__(self):

                        return iter(self.object_list)

                

                page_obj = MockPage(cached_result)

            else:

                page_obj = cached_result
        else:
            # Use cursor-based pagination with id field for better performance
            cursor_id = request.GET.get('cursor')

            if page > 1 and cursor_id:
                # For subsequent pages, use cursor (last id from previous page)
                try:
                    cursor_id = int(cursor_id)
                    annotations = annotations.filter(id__gt=cursor_id)
                except (ValueError, TypeError):
                    pass  # Invalid cursor, fallback to first page

            # Get one extra item to determine if there are more results
            annotations_list = list(annotations[:per_page + 1])
            has_more = len(annotations_list) > per_page
            if has_more:
                annotations_list = annotations_list[:-1]  # Remove the extra item

            # Store the cursor (last id) for next page
            next_cursor = annotations_list[-1].id if annotations_list else None

            # Create a mock page object
            class MockPage:
                def __init__(self, object_list, page, per_page, has_more, next_cursor=None):
                    self.object_list = object_list
                    self.number = page
                    self.per_page = per_page
                    self.has_next = has_more
                    self.has_previous = page > 1
                    self.count = None  # We don't know the total count for search queries
                    self.next_cursor = next_cursor

                def __iter__(self):
                    return iter(self.object_list)

            page_obj = MockPage(annotations_list, page, per_page, has_more, next_cursor)

            # Cache the result for 5 minutes
            # Cache a serializable dictionary representation

            # Convert annotation objects to dictionaries for JSON serialization

            serialized_annotations = []

            for annotation in annotations_list:

                serialized_annotations.append({

                    'id': annotation.id,

                    'snippet': annotation.snippet,

                    'source_type': annotation.source_type,

                    'source_id': annotation.source_id,

                    'source_name': annotation.source_name,

                    'target_type': annotation.target_type,

                    'target_id': annotation.target_id,

                    'target_name': annotation.target_name,

                    'annotation_type': annotation.annotation_type,

                    'start_offset': annotation.start_offset,

                    'end_offset': annotation.end_offset,

                    'parsing_options': annotation.parsing_options,

                    'overriding_parse': annotation.overriding_parse,

                    'snippet_lang': annotation.snippet_lang,

                    'confidence': annotation.confidence,

                    'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',

                    'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',

                })

            

            cache_data = {

                'object_list': serialized_annotations,

                'number': page,

                'per_page': per_page,

                'has_next': has_more,

                'has_previous': page > 1,

                'count': None,

                'next_cursor': next_cursor,

                'is_mock_page': True

            }

            cache.set(cache_key, cache_data, 300)
    else:
        # For non-search queries, use simplified pagination to avoid expensive count operations
        # Assume large dataset and provide basic pagination
        total_annotations = "1000+"
        num_pages = 1000  # Conservative estimate

        # Simple offset-based pagination for large datasets
        start_index = (page - 1) * per_page
        end_index = start_index + per_page

        # Get the page data directly
        annotations_list = list(annotations[start_index:end_index])
        has_next = len(annotations_list) == per_page  # If we got a full page, there might be more
        has_previous = page > 1

        # Create a simple page object
        class SimplePage:
            def __init__(self, object_list, page, has_next, has_previous):
                self.object_list = object_list
                self.number = page
                self.has_next = has_next
                self.has_previous = has_previous

            def __iter__(self):
                return iter(self.object_list)

        page_obj = SimplePage(annotations_list, page, has_next, has_previous)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        # Handle both model objects (from database) and dictionaries (from cache)
        if isinstance(annotation, dict):
            # Already serialized from cache
            annotations_data.append(annotation)
        else:
            # Serialize model object
            annotations_data.append({
                'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.source_name,
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.target_name,
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'parsing_options': annotation.parsing_options,
            'overriding_parse': annotation.overriding_parse,
            'snippet_lang': annotation.snippet_lang,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if has_search:
        # For search queries, we don't have total count but use cursor pagination
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
            'next_cursor': page_obj.next_cursor,
        })
    else:
        # For non-search queries, use simplified pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': total_annotations,
            'page': page,
            'per_page': per_page,
            'num_pages': num_pages,
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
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
        if 'overriding_parse' in data:
            annotation.overriding_parse = data['overriding_parse']
            # When overriding_parse is updated via drag-drop, mark as manually disambiguated
            annotation.annotation_type = 'Disambiguated'

        if 'target_id' in data:
            try:
                target_id = int(data['target_id'])
                # Verify the tag exists
                from core.models import Tag
                tag = Tag.objects.get(id=target_id)
                annotation.target_id = target_id
                annotation.target_name = tag.name  # Update target_name as well
                annotation.annotation_type = 'Disambiguated'  # Mark as manually disambiguated
            except (ValueError, Tag.DoesNotExist):
                return JsonResponse({'success': False, 'error': 'Invalid target tag ID'})

        if 'snippet_lang' in data:
            annotation.snippet_lang = data['snippet_lang']
        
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
                'overriding_parse': annotation.overriding_parse,
                'target_id': annotation.target_id,
                'target_name': annotation.target_name,
                'annotation_type': annotation.annotation_type,
                'snippet_lang': annotation.snippet_lang,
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

    # Staff users can access the Disambiguator page (but will be in read-only mode)
    if user.is_staff:
        return True

    # Check can_disambiguate permission instead of can_access_disambiguator
    return UserProfile.can_user_disambiguate(user)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters first
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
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
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries, pages > 1, and large unfiltered datasets
    has_search = snippet_search or source_search or lemma_search or tag_search
    has_filters = has_search or annotation_type or source_type or target_type or language_filter or user_filter

    if has_filters or page_number > 1:
        total_annotations = None
    else:
        # For unfiltered queries, check if dataset is potentially large (>1000 records)
        # Use a fast approximate count first
        try:
            # Quick estimate using LIMIT/OFFSET for large datasets
            approx_count = annotations[:1001].count()
            if approx_count >= 1000:
                total_annotations = "1000+"  # Indicate large dataset without expensive count
            else:
                total_annotations = approx_count
        except Exception:
            # Fallback to None if count fails
            total_annotations = None
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    # Get tags for the dropdown
    tags = Tag.objects.all().values('id', 'name').order_by('name')[:2000]  # Increased limit for more tag options

    # Determine if user is in read-only mode
    # Staff users (non-superusers) can view but not edit
    is_read_only = request.user.is_staff and not request.user.is_superuser

    context = {
        'annotations': page_obj,
        'tags': tags,
        'total_annotations': total_annotations,
        'snippet_search': snippet_search,
        'source_search': source_search,
        'lemma_search': lemma_search,
        'tag_search': tag_search,  # Keep for backward compatibility
        'tag_id': tag_id,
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
        'is_read_only': is_read_only,  # Add read-only flag for staff users
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').only(
        'id', 'snippet', 'source_type', 'source_id', 'source_name', 'target_type',
        'target_id', 'target_name', 'annotation_type', 'start_offset', 'end_offset',
        'parsing_options', 'overriding_parse', 'snippet_lang', 'confidence',
        'created_at', 'updated_at', 'created_by__username', 'updated_by__username'
    ).filter(
        source_type='ps',
        target_type='tag'
    )  # LIMIT: Prevent processing too many records for performance
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')

    # Paginate efficiently - for search queries, use cursor-based pagination
    has_search = snippet_search or source_search or lemma_search or tag_search
    if has_search:
        # For search queries, use cursor-based pagination to avoid slow offset/limit
        # Use a cache key based on filters and page to cache results
        cache_key = f"disambiguator_search_{hash(str(search_conditions))}_{page}_{per_page}"
        cached_result = cache.get(cache_key)


        if cached_result:

            # Reconstruct MockPage from cached dictionary

            if isinstance(cached_result, dict) and cached_result.get('is_mock_page'):

                class MockPage:

                    def __init__(self, data):

                        self.object_list = data['object_list']

                        self.number = data['number']

                        self.per_page = data['per_page']

                        self.has_next = data['has_next']

                        self.has_previous = data['has_previous']

                        self.count = data['count']

                        self.next_cursor = data['next_cursor']

        

                    def __iter__(self):

                        return iter(self.object_list)

                

                page_obj = MockPage(cached_result)

            else:

                page_obj = cached_result
        else:
            # Use cursor-based pagination with id field for better performance
            cursor_id = request.GET.get('cursor')

            if page > 1 and cursor_id:
                # For subsequent pages, use cursor (last id from previous page)
                try:
                    cursor_id = int(cursor_id)
                    annotations = annotations.filter(id__gt=cursor_id)
                except (ValueError, TypeError):
                    pass  # Invalid cursor, fallback to first page

            # Get one extra item to determine if there are more results
            annotations_list = list(annotations[:per_page + 1])
            has_more = len(annotations_list) > per_page
            if has_more:
                annotations_list = annotations_list[:-1]  # Remove the extra item

            # Store the cursor (last id) for next page
            next_cursor = annotations_list[-1].id if annotations_list else None

            # Create a mock page object
            class MockPage:
                def __init__(self, object_list, page, per_page, has_more, next_cursor=None):
                    self.object_list = object_list
                    self.number = page
                    self.per_page = per_page
                    self.has_next = has_more
                    self.has_previous = page > 1
                    self.count = None  # We don't know the total count for search queries
                    self.next_cursor = next_cursor

                def __iter__(self):
                    return iter(self.object_list)

            page_obj = MockPage(annotations_list, page, per_page, has_more, next_cursor)

            # Cache the result for 5 minutes
            # Cache a serializable dictionary representation

            # Convert annotation objects to dictionaries for JSON serialization

            serialized_annotations = []

            for annotation in annotations_list:

                serialized_annotations.append({

                    'id': annotation.id,

                    'snippet': annotation.snippet,

                    'source_type': annotation.source_type,

                    'source_id': annotation.source_id,

                    'source_name': annotation.source_name,

                    'target_type': annotation.target_type,

                    'target_id': annotation.target_id,

                    'target_name': annotation.target_name,

                    'annotation_type': annotation.annotation_type,

                    'start_offset': annotation.start_offset,

                    'end_offset': annotation.end_offset,

                    'parsing_options': annotation.parsing_options,

                    'overriding_parse': annotation.overriding_parse,

                    'snippet_lang': annotation.snippet_lang,

                    'confidence': annotation.confidence,

                    'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',

                    'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',

                })

            

            cache_data = {

                'object_list': serialized_annotations,

                'number': page,

                'per_page': per_page,

                'has_next': has_more,

                'has_previous': page > 1,

                'count': None,

                'next_cursor': next_cursor,

                'is_mock_page': True

            }

            cache.set(cache_key, cache_data, 300)
    else:
        # For non-search queries, use simplified pagination to avoid expensive count operations
        # Assume large dataset and provide basic pagination
        total_annotations = "1000+"
        num_pages = 1000  # Conservative estimate

        # Simple offset-based pagination for large datasets
        start_index = (page - 1) * per_page
        end_index = start_index + per_page

        # Get the page data directly
        annotations_list = list(annotations[start_index:end_index])
        has_next = len(annotations_list) == per_page  # If we got a full page, there might be more
        has_previous = page > 1

        # Create a simple page object
        class SimplePage:
            def __init__(self, object_list, page, has_next, has_previous):
                self.object_list = object_list
                self.number = page
                self.has_next = has_next
                self.has_previous = has_previous

            def __iter__(self):
                return iter(self.object_list)

        page_obj = SimplePage(annotations_list, page, has_next, has_previous)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        # Handle both model objects (from database) and dictionaries (from cache)
        if isinstance(annotation, dict):
            # Already serialized from cache
            annotations_data.append(annotation)
        else:
            # Serialize model object
            annotations_data.append({
                'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.source_name,
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.target_name,
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'parsing_options': annotation.parsing_options,
            'overriding_parse': annotation.overriding_parse,
            'snippet_lang': annotation.snippet_lang,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if has_search:
        # For search queries, we don't have total count but use cursor pagination
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
            'next_cursor': page_obj.next_cursor,
        })
    else:
        # For non-search queries, use simplified pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': total_annotations,
            'page': page,
            'per_page': per_page,
            'num_pages': num_pages,
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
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
        if 'overriding_parse' in data:
            annotation.overriding_parse = data['overriding_parse']
            # When overriding_parse is updated via drag-drop, mark as manually disambiguated
            annotation.annotation_type = 'Disambiguated'

        if 'target_id' in data:
            try:
                target_id = int(data['target_id'])
                # Verify the tag exists
                from core.models import Tag
                tag = Tag.objects.get(id=target_id)
                annotation.target_id = target_id
                annotation.target_name = tag.name  # Update target_name as well
                annotation.annotation_type = 'Disambiguated'  # Mark as manually disambiguated
            except (ValueError, Tag.DoesNotExist):
                return JsonResponse({'success': False, 'error': 'Invalid target tag ID'})

        if 'snippet_lang' in data:
            annotation.snippet_lang = data['snippet_lang']
        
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
                'overriding_parse': annotation.overriding_parse,
                'target_id': annotation.target_id,
                'target_name': annotation.target_name,
                'annotation_type': annotation.annotation_type,
                'snippet_lang': annotation.snippet_lang,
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

    # Staff users can access the Disambiguator page (but will be in read-only mode)
    if user.is_staff:
        return True

    # Check can_disambiguate permission instead of can_access_disambiguator
    return UserProfile.can_user_disambiguate(user)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_view(request):
    """Main Disambiguator interface showing paginated UnifiedAnnotation table"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters first
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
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
        annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
            source_type='ps',
            target_type='tag'
        )
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')
    
    # Get total count efficiently (only if needed)
    # Skip expensive COUNT for search queries, pages > 1, and large unfiltered datasets
    has_search = snippet_search or source_search or lemma_search or tag_search
    has_filters = has_search or annotation_type or source_type or target_type or language_filter or user_filter

    if has_filters or page_number > 1:
        total_annotations = None
    else:
        # For unfiltered queries, check if dataset is potentially large (>1000 records)
        # Use a fast approximate count first
        try:
            # Quick estimate using LIMIT/OFFSET for large datasets
            approx_count = annotations[:1001].count()
            if approx_count >= 1000:
                total_annotations = "1000+"  # Indicate large dataset without expensive count
            else:
                total_annotations = approx_count
        except Exception:
            # Fallback to None if count fails
            total_annotations = None
    
    # Paginate annotations
    paginator = Paginator(annotations, 25)  # 25 annotations per page
    page_obj = paginator.get_page(page_number)
    
    
    # Get users for the filter dropdown
    from django.contrib.auth.models import User
    users = User.objects.all().order_by('username')
    
    # Get tags for the dropdown
    tags = Tag.objects.all().values('id', 'name').order_by('name')[:2000]  # Increased limit for more tag options

    # Determine if user is in read-only mode
    # Staff users (non-superusers) can view but not edit
    is_read_only = request.user.is_staff and not request.user.is_superuser

    context = {
        'annotations': page_obj,
        'tags': tags,
        'total_annotations': total_annotations,
        'snippet_search': snippet_search,
        'source_search': source_search,
        'lemma_search': lemma_search,
        'tag_search': tag_search,  # Keep for backward compatibility
        'tag_id': tag_id,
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
        'is_read_only': is_read_only,  # Add read-only flag for staff users
    }
    
    return render(request, 'admin/disambiguator.html', context)


@login_required(login_url='/admin/login/')
@user_passes_test(can_access_disambiguator, login_url='/admin/login/')
def disambiguator_api(request):
    """API endpoint for Disambiguator with filtering and pagination"""
    # All users can now see all languages - language filtering removed
    allowed_languages = None  # None means no language restriction
    
    # Get filter parameters
    snippet_search = request.GET.get('snippet', '')
    source_search = request.GET.get('source', '')
    lemma_search = request.GET.get('lemma', '')
    tag_search = request.GET.get('tag', '')  # Keep for backward compatibility
    tag_id = request.GET.get('tag_id', '')  # New parameter for dropdown
    annotation_type = request.GET.get('type', '')
    source_type = request.GET.get('source_type', '')
    target_type = request.GET.get('target_type', '')
    language_filter = request.GET.get('language', '')
    user_filter = request.GET.get('user', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # Build optimized query with proper filtering order and select_related to avoid N+1 queries
    # Always filter for PS source and Tag target types
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').only(
        'id', 'snippet', 'source_type', 'source_id', 'source_name', 'target_type',
        'target_id', 'target_name', 'annotation_type', 'start_offset', 'end_offset',
        'parsing_options', 'overriding_parse', 'snippet_lang', 'confidence',
        'created_at', 'updated_at', 'created_by__username', 'updated_by__username'
    ).filter(
        source_type='ps',
        target_type='tag'
    )  # LIMIT: Prevent processing too many records for performance
    
    # Language filtering removed - all users can now see all languages
    # Permission to disambiguate is checked via can_access_disambiguator decorator
    
    # Apply additional filters with optimized search
    search_conditions = Q()

    # Apply individual search filters
    if snippet_search and snippet_search.strip():
        search_conditions &= Q(snippet__icontains=snippet_search)

    if source_search and source_search.strip():
        search_conditions &= Q(source_name__icontains=source_search)

    if lemma_search and lemma_search.strip():
        # Search in both lemma fields
        lemma_conditions = Q(parsing_options__icontains=lemma_search) | Q(overriding_parse__icontains=lemma_search)
        search_conditions &= lemma_conditions

    # Tag filtering - prefer tag_id for performance, fall back to tag_search for backward compatibility
    if tag_id and tag_id.strip():
        try:
            tag_id_int = int(tag_id)
            search_conditions &= Q(target_id=tag_id_int)
        except ValueError:
            pass  # Invalid tag_id, skip filter
    elif tag_search and tag_search.strip():
        search_conditions &= Q(target_name__icontains=tag_search)

    if search_conditions:
        annotations = annotations.filter(search_conditions)
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    if source_type:
        annotations = annotations.filter(source_type=source_type)
    
    if target_type:
        annotations = annotations.filter(target_type=target_type)
    
    if language_filter:
        annotations = annotations.filter(snippet_lang=language_filter)
    
    if user_filter:
        annotations = annotations.filter(created_by_id=user_filter)
    
    # Order by creation date (use index)
    annotations = annotations.order_by('-created_at')

    # Paginate efficiently - for search queries, use cursor-based pagination
    has_search = snippet_search or source_search or lemma_search or tag_search
    if has_search:
        # For search queries, use cursor-based pagination to avoid slow offset/limit
        # Use a cache key based on filters and page to cache results
        cache_key = f"disambiguator_search_{hash(str(search_conditions))}_{page}_{per_page}"
        cached_result = cache.get(cache_key)


        if cached_result:

            # Reconstruct MockPage from cached dictionary

            if isinstance(cached_result, dict) and cached_result.get('is_mock_page'):

                class MockPage:

                    def __init__(self, data):

                        self.object_list = data['object_list']

                        self.number = data['number']

                        self.per_page = data['per_page']

                        self.has_next = data['has_next']

                        self.has_previous = data['has_previous']

                        self.count = data['count']

                        self.next_cursor = data['next_cursor']

        

                    def __iter__(self):

                        return iter(self.object_list)

                

                page_obj = MockPage(cached_result)

            else:

                page_obj = cached_result
        else:
            # Use cursor-based pagination with id field for better performance
            cursor_id = request.GET.get('cursor')

            if page > 1 and cursor_id:
                # For subsequent pages, use cursor (last id from previous page)
                try:
                    cursor_id = int(cursor_id)
                    annotations = annotations.filter(id__gt=cursor_id)
                except (ValueError, TypeError):
                    pass  # Invalid cursor, fallback to first page

            # Get one extra item to determine if there are more results
            annotations_list = list(annotations[:per_page + 1])
            has_more = len(annotations_list) > per_page
            if has_more:
                annotations_list = annotations_list[:-1]  # Remove the extra item

            # Store the cursor (last id) for next page
            next_cursor = annotations_list[-1].id if annotations_list else None

            # Create a mock page object
            class MockPage:
                def __init__(self, object_list, page, per_page, has_more, next_cursor=None):
                    self.object_list = object_list
                    self.number = page
                    self.per_page = per_page
                    self.has_next = has_more
                    self.has_previous = page > 1
                    self.count = None  # We don't know the total count for search queries
                    self.next_cursor = next_cursor

                def __iter__(self):
                    return iter(self.object_list)

            page_obj = MockPage(annotations_list, page, per_page, has_more, next_cursor)

            # Cache the result for 5 minutes
            # Cache a serializable dictionary representation

            # Convert annotation objects to dictionaries for JSON serialization

            serialized_annotations = []

            for annotation in annotations_list:

                serialized_annotations.append({

                    'id': annotation.id,

                    'snippet': annotation.snippet,

                    'source_type': annotation.source_type,

                    'source_id': annotation.source_id,

                    'source_name': annotation.source_name,

                    'target_type': annotation.target_type,

                    'target_id': annotation.target_id,

                    'target_name': annotation.target_name,

                    'annotation_type': annotation.annotation_type,

                    'start_offset': annotation.start_offset,

                    'end_offset': annotation.end_offset,

                    'parsing_options': annotation.parsing_options,

                    'overriding_parse': annotation.overriding_parse,

                    'snippet_lang': annotation.snippet_lang,

                    'confidence': annotation.confidence,

                    'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),

                    'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',

                    'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',

                })

            

            cache_data = {

                'object_list': serialized_annotations,

                'number': page,

                'per_page': per_page,

                'has_next': has_more,

                'has_previous': page > 1,

                'count': None,

                'next_cursor': next_cursor,

                'is_mock_page': True

            }

            cache.set(cache_key, cache_data, 300)
    else:
        # For non-search queries, use simplified pagination to avoid expensive count operations
        # Assume large dataset and provide basic pagination
        total_annotations = "1000+"
        num_pages = 1000  # Conservative estimate

        # Simple offset-based pagination for large datasets
        start_index = (page - 1) * per_page
        end_index = start_index + per_page

        # Get the page data directly
        annotations_list = list(annotations[start_index:end_index])
        has_next = len(annotations_list) == per_page  # If we got a full page, there might be more
        has_previous = page > 1

        # Create a simple page object
        class SimplePage:
            def __init__(self, object_list, page, has_next, has_previous):
                self.object_list = object_list
                self.number = page
                self.has_next = has_next
                self.has_previous = has_previous

            def __iter__(self):
                return iter(self.object_list)

        page_obj = SimplePage(annotations_list, page, has_next, has_previous)
    
    # Prepare response data efficiently
    annotations_data = []
    for annotation in page_obj:
        # Handle both model objects (from database) and dictionaries (from cache)
        if isinstance(annotation, dict):
            # Already serialized from cache
            annotations_data.append(annotation)
        else:
            # Serialize model object
            annotations_data.append({
                'id': annotation.id,
            'snippet': annotation.snippet,
            'source_type': annotation.source_type,
            'source_id': annotation.source_id,
            'source_name': annotation.source_name,
            'target_type': annotation.target_type,
            'target_id': annotation.target_id,
            'target_name': annotation.target_name,
            'annotation_type': annotation.annotation_type,
            'start_offset': annotation.start_offset,
            'end_offset': annotation.end_offset,
            'parsing_options': annotation.parsing_options,
            'overriding_parse': annotation.overriding_parse,
            'snippet_lang': annotation.snippet_lang,
            'confidence': annotation.confidence,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    # Prepare response data
    if has_search:
        # For search queries, we don't have total count but use cursor pagination
        return JsonResponse({
            'annotations': annotations_data,
            'total': None,  # Unknown for search queries
            'page': page,
            'per_page': per_page,
            'num_pages': None,  # Unknown for search queries
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
            'next_cursor': page_obj.next_cursor,
        })
    else:
        # For non-search queries, use simplified pagination data
        return JsonResponse({
            'annotations': annotations_data,
            'total': total_annotations,
            'page': page,
            'per_page': per_page,
            'num_pages': num_pages,
            'has_next': page_obj.has_next,
            'has_previous': page_obj.has_previous,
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
        if 'overriding_parse' in data:
            annotation.overriding_parse = data['overriding_parse']
            # When overriding_parse is updated via drag-drop, mark as manually disambiguated
            annotation.annotation_type = 'Disambiguated'

        if 'target_id' in data:
            try:
                target_id = int(data['target_id'])
                # Verify the tag exists
                from core.models import Tag
                tag = Tag.objects.get(id=target_id)
                annotation.target_id = target_id
                annotation.target_name = tag.name  # Update target_name as well
                annotation.annotation_type = 'Disambiguated'  # Mark as manually disambiguated
            except (ValueError, Tag.DoesNotExist):
                return JsonResponse({'success': False, 'error': 'Invalid target tag ID'})

        if 'snippet_lang' in data:
            annotation.snippet_lang = data['snippet_lang']
        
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
                'overriding_parse': annotation.overriding_parse,
                'target_id': annotation.target_id,
                'target_name': annotation.target_name,
                'annotation_type': annotation.annotation_type,
                'snippet_lang': annotation.snippet_lang,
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



@login_required(login_url="/admin/login/")
@user_passes_test(can_access_disambiguator, login_url="/admin/login/")
def disambiguation_tasks_api(request):
    """API endpoint for disambiguation tasks"""
    if request.method == "GET":
        # Return list of tasks
        tasks = DisambiguationTask.objects.select_related("created_by", "updated_by").order_by("-created_at")
        
        tasks_data = []
        for task in tasks:
            tasks_data.append({
                "id": task.id,
                "task": task.task,
                "done": task.done,
                "created_at": task.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": task.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
                "creator": task.created_by.username if task.created_by else "Unknown",
                "updater": task.updated_by.username if task.updated_by else "Unknown",
            })
        
        return JsonResponse({"tasks": tasks_data})
    
    elif request.method == "POST":
        # Create new task
        try:
            data = json.loads(request.body)
            task = DisambiguationTask.objects.create(
                task=data["task"],
                created_by=request.user
            )
            
            return JsonResponse({
                "success": True,
                "task": {
                    "id": task.id,
                    "task": task.task,
                    "done": task.done,
                    "created_at": task.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "updated_at": task.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "creator": task.created_by.username,
                    "updater": task.updated_by.username if task.updated_by else None,
                }
            })
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=400)
    
    return JsonResponse({"error": "Method not allowed"}, status=405)


@login_required(login_url="/admin/login/")
@user_passes_test(can_access_disambiguator, login_url="/admin/login/")
def disambiguation_task_detail_api(request, task_id):
    """API endpoint for individual task operations"""
    try:
        task = DisambiguationTask.objects.get(id=task_id)
    except DisambiguationTask.DoesNotExist:
        return JsonResponse({"error": "Task not found"}, status=404)
    
    if request.method == "PATCH":
        # Update task
        try:
            data = json.loads(request.body)
            
            if "task" in data:
                task.task = data["task"]
            if "done" in data:
                task.done = data["done"]
            
            task.updated_by = request.user
            task.save()
            
            return JsonResponse({
                "success": True,
                "task": {
                    "id": task.id,
                    "task": task.task,
                    "done": task.done,
                    "created_at": task.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "updated_at": task.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "creator": task.created_by.username if task.created_by else "Unknown",
                    "updater": task.updated_by.username if task.updated_by else "Unknown",
                }
            })
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=400)
    
    elif request.method == "DELETE":
        # Delete task
        task.delete()
        return JsonResponse({"success": True})
    
    return JsonResponse({"error": "Method not allowed"}, status=405)
