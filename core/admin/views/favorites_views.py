"""
User-specific favorites management for author-title pairs with hybrid cache+DB storage.
"""

from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.core.cache import cache
from core.models import UserFavorite
import json
import logging

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["GET"])
def get_user_favorites(request):
    """Get user's saved favorites (both texts and tags) using hybrid cache+DB approach."""
    try:
        user = request.user
        cache_key = f'user_favorites_{user.id}'
        
        # Try to get from cache first
        favorites = cache.get(cache_key)
        
        if favorites is None:
            # Cache miss - get from database and sync to cache
            logger.info(f"Cache miss for user {user.id}, syncing from database")
            favorites = UserFavorite.sync_to_cache(user)
        else:
            logger.info(f"Cache hit for user {user.id}, retrieved {len(favorites)} favorites")
        
        # Separate favorites by type
        text_favorites = [f for f in favorites if f.get('type') == 'text']
        tag_favorites = [f for f in favorites if f.get('type') == 'tag']
        
        return JsonResponse({
            'success': True,
            'favorites': favorites,
            'text_favorites': text_favorites,
            'tag_favorites': tag_favorites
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
    """Save user's author-title pair favorites using hybrid cache+DB approach."""
    try:
        user = request.user
        cache_key = f'user_favorites_{user.id}'
        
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
        
        # Clear existing favorites for this user
        UserFavorite.objects.filter(user=user).delete()
        
        # Save new favorites to database
        for fav_data in favorites:
            UserFavorite.objects.create(
                user=user,
                author=fav_data['author'],
                title=fav_data['title'],
                display_name=fav_data.get('display', f"{fav_data['author']} - {fav_data['title']}")
            )
        
        # Sync to cache
        UserFavorite.sync_to_cache(user)
        
        logger.info(f"Saved {len(favorites)} favorites for user {user.id}")
        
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
    """Add a single author-title pair to user's favorites using hybrid cache+DB approach."""
    try:
        user = request.user
        cache_key = f'user_favorites_{user.id}'
        
        # Parse request data
        data = json.loads(request.body)
        author = data.get('author', '').strip()
        title = data.get('title', '').strip()
        
        if not author or not title:
            return JsonResponse({
                'success': False,
                'error': 'Author and title are required'
            }, status=400)
        
        # Check if already exists in database
        if UserFavorite.objects.filter(user=user, author=author, title=title).exists():
            return JsonResponse({
                'success': False,
                'error': 'Favorite already exists'
            }, status=400)
        
        # Create new favorite in database
        favorite_obj = UserFavorite.objects.create(
            user=user,
            author=author,
            title=title,
            display_name=f'{author} - {title}'
        )
        
        # Sync to cache
        UserFavorite.sync_to_cache(user)
        
        favorite = {
            'author': author,
            'title': title,
            'display': f'{author} - {title}'
        }
        
        logger.info(f"Added favorite '{author} - {title}' for user {user.id}")
        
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
    """Remove a single author-title pair from user's favorites using hybrid cache+DB approach."""
    try:
        user = request.user
        cache_key = f'user_favorites_{user.id}'
        
        # Parse request data
        data = json.loads(request.body)
        author = data.get('author', '').strip()
        title = data.get('title', '').strip()
        
        if not author:
            return JsonResponse({
                'success': False,
                'error': 'Author is required'
            }, status=400)
        
        # Handle empty/null titles for author-only favorites
        if not title or title in ['null', 'None', '']:
            title = None
        
        # Remove from database
        deleted_count, _ = UserFavorite.objects.filter(
            user=user, 
            author=author, 
            title=title
        ).delete()
        
        if deleted_count == 0:
            return JsonResponse({
                'success': False,
                'error': 'Favorite not found'
            }, status=404)
        
        # Sync to cache
        UserFavorite.sync_to_cache(user)
        
        logger.info(f"Removed favorite '{author} - {title}' for user {user.id}")
        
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


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def add_tag_favorite(request):
    """Add a tag to user's tag favorites using hybrid cache+DB approach."""
    try:
        user = request.user
        
        # Parse request data
        data = json.loads(request.body)
        tag_name = data.get('tag_name', '').strip()
        tag_code = data.get('tag_code', '').strip()
        tag_hierarchy_path = data.get('tag_hierarchy_path', '').strip()
        
        if not tag_name and not tag_code:
            return JsonResponse({
                'success': False,
                'error': 'Tag name or tag code is required'
            }, status=400)
        
        # Check if already exists in database
        if UserFavorite.objects.filter(
            user=user, 
            favorite_type='tag',
            tag_code=tag_code
        ).exists():
            return JsonResponse({
                'success': False,
                'error': 'Tag favorite already exists'
            }, status=400)
        
        # Create new tag favorite in database
        favorite_obj = UserFavorite.objects.create(
            user=user,
            favorite_type='tag',
            tag_name=tag_name,
            tag_code=tag_code,
            tag_hierarchy_path=tag_hierarchy_path,
            display_name=tag_name or tag_code
        )
        
        # Sync to cache
        UserFavorite.sync_to_cache(user)
        
        favorite = {
            'type': 'tag',
            'tag_name': tag_name,
            'tag_code': tag_code,
            'tag_hierarchy_path': tag_hierarchy_path,
            'display': tag_name or tag_code
        }
        
        logger.info(f"Added tag favorite '{tag_name or tag_code}' for user {user.id}")
        
        return JsonResponse({
            'success': True,
            'message': 'Tag favorite added successfully',
            'favorite': favorite
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error adding tag favorite: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def remove_tag_favorite(request):
    """Remove a tag from user's tag favorites using hybrid cache+DB approach."""
    try:
        user = request.user
        
        # Parse request data
        data = json.loads(request.body)
        tag_code = data.get('tag_code', '').strip()
        
        if not tag_code:
            return JsonResponse({
                'success': False,
                'error': 'Tag code is required'
            }, status=400)
        
        # Remove from database
        deleted_count, _ = UserFavorite.objects.filter(
            user=user, 
            favorite_type='tag',
            tag_code=tag_code
        ).delete()
        
        if deleted_count == 0:
            return JsonResponse({
                'success': False,
                'error': 'Tag favorite not found'
            }, status=404)
        
        # Sync to cache
        UserFavorite.sync_to_cache(user)
        
        logger.info(f"Removed tag favorite '{tag_code}' for user {user.id}")
        
        return JsonResponse({
            'success': True,
            'message': 'Tag favorite removed successfully'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error removing tag favorite: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def search_authors(request):
    """Search for authors with autocomplete support"""
    try:
        from core.models import PS
        from django.db.models import Count, Q
        
        query = request.GET.get('q', '').strip()
        limit = min(int(request.GET.get('limit', 20)), 50)  # Cap at 50 results
        
        if not query or len(query) < 2:
            return JsonResponse({'results': []})
        
        # Search for authors containing the query
        authors = (
            PS.objects
            .filter(author__icontains=query)
            .exclude(author__isnull=True)
            .exclude(author='')
            .values('author')
            .annotate(count=Count('id'))
            .order_by('author')
        )[:limit]
        
        results = []
        for author in authors:
            results.append({
                'id': author['author'],
                'text': author['author'],
                'count': author['count']
            })
        
        return JsonResponse({'results': results})
        
    except Exception as e:
        logger.error(f"Error searching authors: {e}")
        return JsonResponse({'results': []}, status=500)


@staff_member_required
@require_http_methods(["GET"])
def search_titles(request):
    """Search for titles with autocomplete support"""
    try:
        from core.models import PS
        from django.db.models import Count, Q
        
        query = request.GET.get('q', '').strip()
        author = request.GET.get('author', '').strip()
        limit = min(int(request.GET.get('limit', 20)), 50)  # Cap at 50 results
        
        if not query or len(query) < 2:
            return JsonResponse({'results': []})
        
        # Build query
        q_objects = Q(title__icontains=query)
        if author:
            q_objects &= Q(author__iexact=author)
        
        # Search for titles containing the query
        titles = (
            PS.objects
            .filter(q_objects)
            .exclude(title__isnull=True)
            .exclude(title='')
            .values('title')
            .annotate(count=Count('id'))
            .order_by('title')
        )[:limit]
        
        results = []
        for title in titles:
            results.append({
                'id': title['title'],
                'text': title['title'],
                'count': title['count']
            })
        
        return JsonResponse({'results': results})
        
    except Exception as e:
        logger.error(f"Error searching titles: {e}")
        return JsonResponse({'results': []}, status=500)
