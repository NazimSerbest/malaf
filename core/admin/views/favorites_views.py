"""
User-specific favorites management for author-title pairs.
"""

from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.cache import cache
import json
import logging

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["GET"])
def get_user_favorites(request):
    """Get user's saved author-title pair favorites."""
    try:
        user_id = request.user.id
        cache_key = f'user_favorites_{user_id}'
        
        # Get favorites from cache
        favorites = cache.get(cache_key, [])
        
        logger.info(f"Retrieved {len(favorites)} favorites for user {user_id}")
        
        return JsonResponse({
            'success': True,
            'favorites': favorites
        })
        
    except Exception as e:
        logger.error(f"Error getting user favorites: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def save_user_favorites(request):
    """Save user's author-title pair favorites."""
    try:
        user_id = request.user.id
        cache_key = f'user_favorites_{user_id}'
        
        # Parse request data
        data = json.loads(request.body)
        favorites = data.get('favorites', [])
        
        # Validate favorites format
        if not isinstance(favorites, list):
            return JsonResponse({
                'success': False,
                'error': 'Favorites must be a list'
            }, status=400)
        
        # Validate each favorite
        for favorite in favorites:
            if not isinstance(favorite, dict) or 'author' not in favorite or 'title' not in favorite:
                return JsonResponse({
                    'success': False,
                    'error': 'Each favorite must have author and title'
                }, status=400)
        
        # Save to cache (24 hour timeout)
        cache.set(cache_key, favorites, 86400)
        
        logger.info(f"Saved {len(favorites)} favorites for user {user_id}")
        
        return JsonResponse({
            'success': True,
            'message': f'Saved {len(favorites)} favorites'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error saving user favorites: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def add_user_favorite(request):
    """Add a single author-title pair to user's favorites."""
    try:
        user_id = request.user.id
        cache_key = f'user_favorites_{user_id}'
        
        # Parse request data
        data = json.loads(request.body)
        author = data.get('author', '').strip()
        title = data.get('title', '').strip()
        
        if not author or not title:
            return JsonResponse({
                'success': False,
                'error': 'Author and title are required'
            }, status=400)
        
        # Get existing favorites
        favorites = cache.get(cache_key, [])
        
        # Check if already exists
        favorite = {
            'author': author,
            'title': title,
            'display': f'{author} - {title}'
        }
        
        # Check if already exists
        exists = any(f['author'] == author and f['title'] == title for f in favorites)
        if exists:
            return JsonResponse({
                'success': False,
                'error': 'Favorite already exists'
            }, status=400)
        
        # Add to favorites
        favorites.append(favorite)
        
        # Save to cache
        cache.set(cache_key, favorites, 86400)
        
        logger.info(f"Added favorite '{author} - {title}' for user {user_id}")
        
        return JsonResponse({
            'success': True,
            'message': 'Favorite added successfully',
            'favorite': favorite
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error adding user favorite: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def remove_user_favorite(request):
    """Remove a single author-title pair from user's favorites."""
    try:
        user_id = request.user.id
        cache_key = f'user_favorites_{user_id}'
        
        # Parse request data
        data = json.loads(request.body)
        author = data.get('author', '').strip()
        title = data.get('title', '').strip()
        
        if not author or not title:
            return JsonResponse({
                'success': False,
                'error': 'Author and title are required'
            }, status=400)
        
        # Get existing favorites
        favorites = cache.get(cache_key, [])
        
        # Remove the favorite
        original_count = len(favorites)
        favorites = [f for f in favorites if not (f['author'] == author and f['title'] == title)]
        
        if len(favorites) == original_count:
            return JsonResponse({
                'success': False,
                'error': 'Favorite not found'
            }, status=404)
        
        # Save to cache
        cache.set(cache_key, favorites, 86400)
        
        logger.info(f"Removed favorite '{author} - {title}' for user {user_id}")
        
        return JsonResponse({
            'success': True,
            'message': 'Favorite removed successfully'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error removing user favorite: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
