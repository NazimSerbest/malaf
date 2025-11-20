from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from core.services.tag_service import TagService
import json


@staff_member_required
def tag_options_view(request):
    """Tag options and search view"""
    tag_service = TagService()
    
    query = request.GET.get('q', '')
    
    # If it's an AJAX request, return JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json':
        # Return all tags for AJAX requests (no limit for search functionality)
        tags = tag_service.search_tags(query, limit=1000)  # High limit to get all tags
        
        tag_data = []
        for tag in tags:
            tag_data.append({
                'id': tag.id,
                'code': tag.code,
                'name': tag.name,
                'fileable_under': tag.fileable_under,
                'rgb': tag.rgb,
                'url': tag.url
            })
        
        return JsonResponse({
            'success': True,
            'tags': tag_data,
            'total': len(tag_data)
        })
    
    # For regular requests, return HTML template
    tags = tag_service.search_tags(query, limit=50)
    
    context = {
        'tags': tags,
        'query': query,
        'title': 'Tag Options'
    }
    
    return render(request, 'admin/tag_options.html', context)


@staff_member_required
def create_tag_view(request):
    """Create a new tag"""
    tag_service = TagService()
    
    if request.method == 'POST':
        # Handle JSON requests (AJAX)
        if request.content_type == 'application/json':
            try:
                data = json.loads(request.body)
                name = data.get('name')
                code = data.get('code')
                fileable_under = data.get('fileable_under')
                rgb = data.get('rgb')
                url = data.get('url')
                
                if not name:
                    return JsonResponse({
                        'success': False,
                        'error': 'Tag name is required'
                    })
                
                result = tag_service.create_tag(
                    name=name,
                    code=code,
                    fileable_under=fileable_under,
                    rgb=rgb,
                    url=url
                )
                
                return JsonResponse(result)
                
            except json.JSONDecodeError:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid JSON data'
                })
        
        # Handle regular POST requests
        name = request.POST.get('name')
        code = request.POST.get('code')
        fileable_under = request.POST.get('fileable_under')
        rgb = request.POST.get('rgb')
        url = request.POST.get('url')
        
        if not name:
            messages.error(request, 'Tag name is required')
            return redirect('admin:create_tag')
        
        result = tag_service.create_tag(
            name=name,
            code=code,
            fileable_under=fileable_under,
            rgb=rgb,
            url=url
        )
        
        if result['success']:
            messages.success(request, result['message'])
            return redirect('admin:tag_options')
        else:
            messages.error(request, result['error'])
    
    # Get existing tags for fileable_under dropdown
    existing_tags = tag_service.search_tags('', limit=100)
    
    context = {
        'existing_tags': existing_tags,
        'title': 'Create Tag'
    }
    
    return render(request, 'admin/create_tag.html', context)


@staff_member_required
def tag_visualization_view(request):
    """Tag hierarchy visualization view"""
    tag_service = TagService()
    
    result = tag_service.get_tag_hierarchy()
    
    if result['success']:
        context = {
            'hierarchy': result['hierarchy'],
            'total_tags': result['total_tags'],
            'title': 'Tag Visualization'
        }
    else:
        messages.error(request, result['error'])
        context = {
            'hierarchy': [],
            'total_tags': 0,
            'title': 'Tag Visualization'
        }
    
    return render(request, 'admin/tag_visualization.html', context)


@staff_member_required
def get_tag_details_data(request):
    """API endpoint for tag details data - returns only connections for a specific tag"""
    from core.services.visualization_service import VisualizationService

    visualization_service = VisualizationService()

    # Get parameters
    tag_id = request.GET.get('tag_id')

    if not tag_id:
        return JsonResponse({
            'success': False,
            'error': 'tag_id parameter is required'
        })

    # Validate tag exists
    try:
        from core.models import Tag
        Tag.objects.get(id=int(tag_id))
    except (Tag.DoesNotExist, ValueError):
        return JsonResponse({
            'success': False,
            'error': f'Tag with ID {tag_id} not found'
        })

    # Get connections only for this specific tag
    result = visualization_service.get_tag_details_data(tag_id=int(tag_id))

    if result['success']:
        return JsonResponse({
            'success': True,
            'connections': result.get('connections', []),
            'tag': result.get('tag', {})
        })
    else:
        return JsonResponse({
            'success': False,
            'error': result['error']
        })


@staff_member_required
def get_tag_visualization_data(request):
    """API endpoint for tag visualization data"""
    from core.services.visualization_service import VisualizationService
    
    visualization_service = VisualizationService()
    
    # Get parameters
    mode = request.GET.get('mode', 'hierarchical')
    tag_id = request.GET.get('tag_id')
    search_term = request.GET.get('search') or request.GET.get('search_term')

    # Validate tag_id if provided
    if tag_id:
        try:
            from core.models import Tag
            Tag.objects.get(id=tag_id)
        except Tag.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': f'Tag with ID {tag_id} not found'
            })

    result = visualization_service.get_tag_visualization_data(
        mode=mode,
        tag_id=tag_id,
        search_term=search_term
    )
    
    if result['success']:
        return JsonResponse({
            'success': True,
            'tags': result.get('tags', []),
            'connections': result.get('connections', []),
            'total_tags': result.get('total_tags', 0)
        })
    else:
        return JsonResponse({
            'success': False,
            'error': result['error']
        })


@staff_member_required
def cleanup_duplicate_tags_view(request):
    """Clean up duplicate tags"""
    import json
    
    tag_service = TagService()
    
    if request.method == 'POST':
        # Check if this is a JSON request (preview)
        if request.content_type == 'application/json':
            try:
                data = json.loads(request.body)
                action = data.get('action')
                
                if action == 'preview':
                    # Generate preview of cleanup
                    preview_result = tag_service.preview_cleanup_duplicate_tags()
                    
                    if preview_result['success']:
                        return JsonResponse({
                            'success': True,
                            'preview': preview_result['preview']
                        })
                    else:
                        return JsonResponse({
                            'success': False,
                            'error': preview_result['error']
                        })
                else:
                    return JsonResponse({
                        'success': False,
                        'error': 'Invalid action'
                    })
            except json.JSONDecodeError:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid JSON data'
                })
        else:
            # Regular form POST (actual cleanup)
            result = tag_service.cleanup_duplicate_tags()
            
            if result['success']:
                messages.success(request, result['message'])
            else:
                messages.error(request, result['error'])
    
    # Get tag statistics
    stats_result = tag_service.get_tag_statistics()
    
    if stats_result['success']:
        context = {
            'statistics': stats_result['statistics'],
            'title': 'Cleanup Duplicate Tags'
        }
    else:
        messages.error(request, stats_result['error'])
        context = {
            'statistics': {},
            'title': 'Cleanup Duplicate Tags'
        }
    
    return render(request, 'admin/cleanup_duplicate_tags.html', context)
