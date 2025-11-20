"""
Comprehensive cache invalidation utilities for all cache types
"""
import logging
from django.core.cache import cache
from django.contrib.auth import get_user_model
from core.services.stats_service import StatsService

logger = logging.getLogger(__name__)


class CacheInvalidationService:
    """Centralized service for managing all cache invalidations"""
    
    @staticmethod
    def invalidate_user_profile_caches(user_ids):
        """Invalidate user profile caches for multiple users"""
        if not user_ids:
            return
        
        user_ids = set(user_ids)
        cache_keys_to_delete = []
        
        for user_id in user_ids:
            cache_keys_to_delete.extend([
                f'user_profile_{user_id}',
                f'user_annotations_api_{user_id}_',
                f'user_annotations_api_{user_id}_Manual_',
                f'user_annotations_api_{user_id}_Semi-Auto_',
                f'user_annotations_api_{user_id}_Auto_',
            ])
        
        cache.delete_many(cache_keys_to_delete)
        logger.info(f"Invalidated user profile caches for {len(user_ids)} users")
    
    @staticmethod
    def invalidate_stats_caches():
        """Invalidate homepage statistics caches"""
        try:
            StatsService.invalidate_cache()
            logger.info("Invalidated homepage stats cache")
        except Exception as e:
            logger.error(f"Error invalidating stats cache: {str(e)}")
    
    @staticmethod
    def invalidate_tag_hierarchy_caches():
        """Invalidate tag hierarchy caches"""
        try:
            from core.tag_signals import _invalidate_tag_hierarchy_cache
            _invalidate_tag_hierarchy_cache('Batch operation')
            logger.info("Invalidated tag hierarchy caches")
        except Exception as e:
            logger.error(f"Error invalidating tag hierarchy cache: {str(e)}")
    
    @staticmethod
    def invalidate_favorites_caches(user_ids):
        """Invalidate favorites caches for multiple users"""
        if not user_ids:
            return
        
        try:
            from core.models import UserFavorite
            for user_id in user_ids:
                User = get_user_model()
                user = User.objects.get(id=user_id)
                UserFavorite.sync_to_cache(user)
            logger.info(f"Invalidated favorites caches for {len(user_ids)} users")
        except Exception as e:
            logger.error(f"Error invalidating favorites caches: {str(e)}")
    
    @staticmethod
    def invalidate_all_caches(user_ids=None):
        """Invalidate all caches (use with caution)"""
        logger.info("Invalidating ALL caches")
        
        # Invalidate all cache types
        CacheInvalidationService.invalidate_stats_caches()
        CacheInvalidationService.invalidate_tag_hierarchy_caches()
        
        if user_ids:
            CacheInvalidationService.invalidate_user_profile_caches(user_ids)
            CacheInvalidationService.invalidate_favorites_caches(user_ids)
        else:
            # Get all user IDs if not provided
            User = get_user_model()
            all_user_ids = User.objects.values_list('id', flat=True)
            CacheInvalidationService.invalidate_user_profile_caches(all_user_ids)
            CacheInvalidationService.invalidate_favorites_caches(all_user_ids)
    
    @staticmethod
    def set_batch_operation_flag(operation_name):
        """Set a flag to indicate batch operation is in progress"""
        cache.set('batch_operation_in_progress', operation_name, 3600)  # 1 hour timeout
        logger.info(f"Set batch operation flag: {operation_name}")
    
    @staticmethod
    def clear_batch_operation_flag():
        """Clear the batch operation flag"""
        cache.delete('batch_operation_in_progress')
        logger.info("Cleared batch operation flag")
    
    @staticmethod
    def is_batch_operation_in_progress():
        """Check if a batch operation is in progress"""
        return cache.get('batch_operation_in_progress') is not None


def invalidate_caches_for_annotation_batch(annotations):
    """Invalidate all relevant caches for a batch of annotations"""
    if not annotations:
        return
    
    # Collect all unique user IDs from the annotations
    user_ids = set()
    
    for annotation in annotations:
        if hasattr(annotation, 'created_by_id') and annotation.created_by_id:
            user_ids.add(annotation.created_by_id)
        if hasattr(annotation, 'updated_by_id') and annotation.updated_by_id:
            user_ids.add(annotation.updated_by_id)
    
    # Invalidate all caches for affected users
    CacheInvalidationService.invalidate_user_profile_caches(user_ids)
    CacheInvalidationService.invalidate_stats_caches()
    CacheInvalidationService.invalidate_tag_hierarchy_caches()
    
    logger.info(f"Invalidated all caches for annotation batch affecting {len(user_ids)} users")
