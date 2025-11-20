from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.contrib.auth import get_user_model
from core.models import UnifiedAnnotation
from django.http import JsonResponse
import json

User = get_user_model()


@login_required
def user_profile_view(request):
    """User profile page showing user info and their annotations - ULTRA-OPTIMIZED VERSION"""
    print("🚀 ULTRA-OPTIMIZED USER PROFILE VIEW CALLED!")
    import time
    start_time = time.time()
    
    user = request.user
    
    # ULTRA-OPTIMIZED: Check Redis cache first
    from django.core.cache import cache
    cache_key = f'user_profile_{user.id}'
    cached_data = cache.get(cache_key)
    
    if cached_data:
        print("✅ CACHE HIT - Using cached data!")
        context = cached_data.copy()
        context['user'] = user  # Add user object back
        context['execution_time'] = f'Ultra-Fast Mode (Cached) - {(time.time() - start_time) * 1000:.2f}ms'
        return render(request, 'admin/user_profile.html', context)
    
    print("❌ CACHE MISS - Building fresh data...")
    
    # ULTRA-OPTIMIZED: Use select_related and only() to minimize database queries
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
        Q(created_by=user) | Q(updated_by=user)
    )
    
    # ULTRA-OPTIMIZED: Use only() to fetch only necessary fields
    annotations = annotations.only(
        'id', 'snippet', 'source_name', 'target_name', 'annotation_type', 
        'created_at', 'updated_at', 'created_by_id', 'updated_by_id'
    ).order_by('-created_at')
    
    # ULTRA-OPTIMIZED: Use efficient counting with database-level aggregation
    annotation_counts = annotations.aggregate(
        total=Count('id'),
        created=Count('id', filter=Q(created_by=user)),
        updated=Count('id', filter=Q(updated_by=user))
    )
    
    total_annotations = annotation_counts['total']
    created_annotations = annotation_counts['created']
    updated_annotations = annotation_counts['updated']
    
    # ULTRA-OPTIMIZED: Paginate annotations with efficient slicing
    page_number = int(request.GET.get('page', 1))
    per_page = 25
    start_index = (page_number - 1) * per_page
    end_index = start_index + per_page
    
    # Get only the annotations for this page
    page_annotations = list(annotations[start_index:end_index])
    
    # Calculate pagination info
    total_pages = (total_annotations + per_page - 1) // per_page
    has_next = page_number < total_pages
    has_previous = page_number > 1
    
    # Create a mock page object for template compatibility
    class MockPage:
        def __init__(self, objects, number, has_next, has_previous, total_pages):
            self.object_list = objects
            self.number = number
            self.has_next = has_next
            self.has_previous = has_previous
            self.paginator = type('MockPaginator', (), {'num_pages': total_pages})()
    
    page_obj = MockPage(page_annotations, page_number, has_next, has_previous, total_pages)
    
    context = {
        'user': user,
        'annotations': page_obj,
        'total_annotations': total_annotations,
        'created_annotations': created_annotations,
        'updated_annotations': updated_annotations,
        'execution_time': f'Ultra-Fast Mode - {(time.time() - start_time) * 1000:.2f}ms',
    }
    
    # ULTRA-OPTIMIZED: Cache only the basic counts for 5 minutes
    cacheable_data = {
        'total_annotations': total_annotations,
        'created_annotations': created_annotations,
        'updated_annotations': updated_annotations,
    }
    cache.set(cache_key, cacheable_data, 300)
    print(f"✅ Data cached for 5 minutes. Execution time: {(time.time() - start_time) * 1000:.2f}ms")
    
    return render(request, 'admin/user_profile.html', context)


@login_required
def update_user_profile(request):
    """Update user profile information"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user = request.user
            
            # Update user fields
            if 'first_name' in data:
                user.first_name = data['first_name']
            if 'last_name' in data:
                user.last_name = data['last_name']
            if 'email' in data:
                user.email = data['email']
            
            # Handle password change
            if 'new_password' in data and data['new_password']:
                current_password = data.get('current_password', '')
                if user.check_password(current_password):
                    user.set_password(data['new_password'])
                    messages.success(request, 'Password updated successfully')
                else:
                    return JsonResponse({'success': False, 'error': 'Current password is incorrect'})
            
            user.save()
            
            return JsonResponse({
                'success': True, 
                'message': 'Profile updated successfully',
                'user': {
                    'username': user.username,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'email': user.email,
                }
            })
            
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})


@login_required
def user_annotations_api(request):
    """API endpoint to get user's annotations with filtering and pagination - ULTRA-OPTIMIZED"""
    print("🚀 ULTRA-OPTIMIZED USER ANNOTATIONS API CALLED!")
    import time
    start_time = time.time()
    
    user = request.user
    
    # Get filter parameters
    search = request.GET.get('search', '')
    annotation_type = request.GET.get('type', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 25))
    
    # ULTRA-OPTIMIZED: Check cache first
    from django.core.cache import cache
    cache_key = f'user_annotations_api_{user.id}_{search}_{annotation_type}_{page}_{per_page}'
    cached_data = cache.get(cache_key)
    
    if cached_data:
        print("✅ API CACHE HIT - Using cached data!")
        cached_data['execution_time'] = f'Ultra-Fast API (Cached) - {(time.time() - start_time) * 1000:.2f}ms'
        return JsonResponse(cached_data)
    
    print("❌ API CACHE MISS - Building fresh data...")
    
    # Build optimized query with select_related to avoid N+1 queries
    annotations = UnifiedAnnotation.objects.select_related('created_by', 'updated_by').filter(
        Q(created_by=user) | Q(updated_by=user)
    )
    
    # Apply filters
    if search:
        annotations = annotations.filter(
            Q(snippet__icontains=search) |
            Q(source_name__icontains=search) |
            Q(target_name__icontains=search)
        )
    
    if annotation_type:
        annotations = annotations.filter(annotation_type=annotation_type)
    
    # Order by creation date
    annotations = annotations.order_by('-created_at')
    
    # ULTRA-OPTIMIZED: Use efficient slicing instead of Paginator
    start_index = (page - 1) * per_page
    end_index = start_index + per_page
    
    # Get total count efficiently
    total_count = annotations.count()
    
    # Get only the annotations for this page
    page_annotations = list(annotations[start_index:end_index])
    
    # Calculate pagination info
    total_pages = (total_count + per_page - 1) // per_page
    has_next = page < total_pages
    has_previous = page > 1
    
    # Prepare response data with optimized field access
    annotations_data = []
    for annotation in page_annotations:
        # Use direct field access instead of expensive method calls
        source_name = annotation.source_name or 'Unknown'
        target_name = annotation.target_name or 'Unknown'
        
        annotations_data.append({
            'id': annotation.id,
            'snippet': annotation.snippet,
            'source_name': source_name,
            'target_name': target_name,
            'annotation_type': annotation.annotation_type,
            'created_at': annotation.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': annotation.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
            'created_by': annotation.created_by.username if annotation.created_by else 'Unknown',
            'updated_by': annotation.updated_by.username if annotation.updated_by else 'Unknown',
        })
    
    response_data = {
        'annotations': annotations_data,
        'total': len(annotations_data),
        'page': page,
        'per_page': per_page,
        'num_pages': total_pages,
        'has_next': has_next,
        'has_previous': has_previous,
        'execution_time': f'Ultra-Fast API - {(time.time() - start_time) * 1000:.2f}ms',
    }
    
    # ULTRA-OPTIMIZED: Cache the response for 2 minutes
    cache.set(cache_key, response_data, 120)
    print(f"✅ API Data cached for 2 minutes. Execution time: {(time.time() - start_time) * 1000:.2f}ms")
    
    return JsonResponse(response_data)


@login_required
def invalidate_user_cache(request):
    """Manual cache invalidation endpoint for testing"""
    from core.utils.cache_utils import invalidate_user_profile_cache, invalidate_user_annotations_api_cache
    
    user = request.user
    
    # Invalidate user's caches
    invalidate_user_profile_cache(user.id)
    invalidate_user_annotations_api_cache(user.id)
    
    return JsonResponse({
        'success': True,
        'message': f'Cache invalidated for user {user.username}',
        'user_id': user.id
    })

