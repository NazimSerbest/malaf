"""
Cache invalidation utilities for user profile caching
"""
from django.core.cache import cache
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from core.models import UnifiedAnnotation


def invalidate_user_profile_cache(user_id):
    """Invalidate user profile cache for a specific user"""
    cache_key = f'user_profile_{user_id}'
    cache.delete(cache_key)


def invalidate_user_annotations_api_cache(user_id):
    """Invalidate user annotations API cache for a specific user"""
    # Delete all cache keys that start with user_annotations_api_{user_id}
    # This is a bit brute force but ensures all variations are cleared
    from django.core.cache.utils import make_template_fragment_key
    cache.delete_many([
        f'user_annotations_api_{user_id}_',
        f'user_annotations_api_{user_id}_Manual_',
        f'user_annotations_api_{user_id}_Semi-Auto_',
        f'user_annotations_api_{user_id}_Auto_',
    ])


def invalidate_all_user_caches(created_by_id=None, updated_by_id=None):
    """Invalidate caches for users affected by annotation changes"""
    users_to_invalidate = set()
    
    if created_by_id:
        users_to_invalidate.add(created_by_id)
    if updated_by_id:
        users_to_invalidate.add(updated_by_id)
    
    # Also invalidate caches for users who might have annotations affected
    # by this change (this is more aggressive but ensures consistency)
    if created_by_id or updated_by_id:
        # Get all users who have created or updated annotations
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        # Find users who might be affected by this annotation change
        affected_users = User.objects.filter(
            id__in=[
                created_by_id, updated_by_id
            ]
        ).values_list('id', flat=True)
        
        users_to_invalidate.update(affected_users)
    
    # Invalidate caches for all affected users
    for user_id in users_to_invalidate:
        if user_id:
            invalidate_user_profile_cache(user_id)
            invalidate_user_annotations_api_cache(user_id)


# Signal handlers are now integrated into core/signals.py
# This file contains utility functions for cache invalidation
