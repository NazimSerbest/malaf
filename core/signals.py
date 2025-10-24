"""
Django signals for the core app
"""
import logging
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from core.models import PS, UnifiedAnnotation, PS2, UserFavorite
from core.services.stats_service import StatsService

logger = logging.getLogger(__name__)


@receiver([post_save, post_delete], sender=PS)
def invalidate_stats_on_ps_change(sender, instance, **kwargs):
    """
    Invalidate homepage stats cache when PS records are created, updated, or deleted
    """
    try:
        StatsService.invalidate_cache_on_ps_change()
    except Exception as e:
        logger.error(f"Error invalidating stats cache on PS change: {str(e)}")


@receiver([post_save, post_delete], sender=UnifiedAnnotation)
def invalidate_caches_on_annotation_change(sender, instance, **kwargs):
    """
    Invalidate all relevant caches when UnifiedAnnotation records are created, updated, or deleted
    """
    try:
        # Skip cache invalidation during batch operations and cleanup
        from django.core.cache import cache
        if cache.get('batch_operation_in_progress') or cache.get('cleanup_operation_in_progress'):
            return
            
        # 1. Invalidate homepage stats cache
        StatsService.invalidate_cache_on_annotation_change()
        
        # 2. Invalidate user profile caches for affected users
        from core.utils.cache_utils import invalidate_all_user_caches
        created_by_id = instance.created_by_id if instance.created_by_id else None
        updated_by_id = instance.updated_by_id if instance.updated_by_id else None
        invalidate_all_user_caches(created_by_id, updated_by_id)
        
        logger.info(f"Invalidated all caches for annotation {instance.id}")
    except Exception as e:
        logger.error(f"Error invalidating caches on annotation change: {str(e)}")


@receiver([post_save, post_delete], sender=UserFavorite)
def invalidate_favorites_cache_on_change(sender, instance, **kwargs):
    """
    Invalidate and rebuild favorites cache when UserFavorite records are created, updated, or deleted
    """
    try:
        # Skip cache invalidation during batch operations and cleanup
        from django.core.cache import cache
        if cache.get('batch_operation_in_progress') or cache.get('cleanup_operation_in_progress'):
            return
            
        # Sync cache for the user whose favorites changed
        UserFavorite.sync_to_cache(instance.user)
        logger.info(f"Favorites cache invalidated and rebuilt for user {instance.user.username}")
    except Exception as e:
        logger.error(f"Error invalidating favorites cache on change: {str(e)}")