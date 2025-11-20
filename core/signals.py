"""
Django signals for the core app
"""
import logging
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver, Signal
from core.models import PS, UnifiedAnnotation, PS2, UserFavorite
from core.services.stats_service import StatsService

# Custom signals for batch operations
invalidate_cache_signal = Signal()
rebuild_search_indexes_signal = Signal()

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

        # 3. Invalidate snippets view cache and tag RGB cache if this affects tag annotations
        if instance.target_type == 'tag':
            cache.delete('snippets_view_data')
            # Clear tag RGB cache used in changelist
            cache.delete('changelist_tag_rgb_cache')

            # 4. For tag annotations, immediately rebuild the tag_ps_relationships cache
            # to ensure consistency after manual changes (not batch operations)
            if instance.source_type == 'ps':
                try:
                    from core.admin.ps.optimized_filter import OptimizedTagFilter
                    filter_instance = OptimizedTagFilter()
                    tag_ps_cache = filter_instance.build_tag_ps_cache()
                    logger.info(f"Rebuilt tag_ps_relationships cache after manual annotation change: {len(tag_ps_cache)} tags cached")
                except Exception as rebuild_error:
                    logger.warning(f"Failed to rebuild tag_ps_relationships cache: {rebuild_error}")
                    # Still clear the cache as fallback
                    cache.delete('tag_ps_relationships')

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


@receiver(invalidate_cache_signal)
def handle_invalidate_cache_signal(sender, **kwargs):
    """
    Handle cache invalidation signal sent at the end of batch operations
    """
    try:
        logger.info("Handling cache invalidation signal from batch operation")

        # Invalidate only tag-related caches instead of clearing everything
        from django.core.cache import cache
        # Import tag hierarchy cache keys to ensure consistency
        from core.tag_signals import (
            TAG_HIERARCHY_CACHE_KEY,
            UA_HIERARCHY_ADJ_KEY,
            UA_NAME_TO_IDS_KEY,
            TAG_DESCENDANT_COUNTS_KEY
        )

        # Clear tag-specific caches - use explicit keys for tag hierarchy
        tag_related_keys = [
            'tag_ps_relationships',
            TAG_HIERARCHY_CACHE_KEY,  # Use constant instead of hardcoded string
            UA_HIERARCHY_ADJ_KEY,
            UA_NAME_TO_IDS_KEY,
            TAG_DESCENDANT_COUNTS_KEY,
            'tag_list',
            'tag_options',
            'snippets_view_data',  # Add snippets view cache
            'changelist_tag_rgb_cache',  # Tag RGB cache used in changelist
        ]

        # Clear specific known keys first (most reliable)
        for key in tag_related_keys:
            try:
                cache.delete(key)
            except Exception as e:
                logger.warning(f"Failed to delete cache key {key}: {str(e)}")

        # Clear specific keys that contain 'tag' in their name/key (best-effort)
        try:
            # This is a best-effort approach - if the cache backend doesn't support pattern deletion, skip it
            cache.delete_pattern('*tag*')
            cache.delete_pattern('*snippets*')  # Also clear snippets caches
        except (AttributeError, NotImplementedError):
            # Pattern deletion not supported - we already cleared specific keys above
            pass

        # Clear any keys with 'unified' in them (for annotations)
        try:
            cache.delete_pattern('*unified*')
            cache.delete_pattern('ps_*')  # Clear PS-related caches (hxfilter, etc.)
            cache.delete_pattern('*ps*')  # Also clear any keys containing 'ps'
        except (AttributeError, NotImplementedError):
            pass

        # Invalidate stats cache
        StatsService.invalidate_cache()

        logger.info("Cache invalidation completed (selective clearing)")
    except Exception as e:
        logger.error(f"Error handling cache invalidation signal: {str(e)}")
        # Fallback: try to clear at least the stats cache
        try:
            StatsService.invalidate_cache()
        except Exception:
            pass


@receiver(rebuild_search_indexes_signal)
def handle_rebuild_search_indexes_signal(sender, **kwargs):
    """
    Handle search index rebuild signal sent at the end of batch operations
    """
    try:
        logger.info("Handling search index rebuild signal from batch operation")

        # For batch tag operations, we only need to rebuild relationships for tags that actually have annotations
        # This is much more efficient than rebuilding for all tags
        from django.core.cache import cache
        from django.db import connection

        # Clear the main tag_ps_relationships cache to force lazy rebuilding
        cache.delete('tag_ps_relationships')

        # Also clear any per-request union caches
        try:
            cache.delete_pattern('tag_ps_relationships_*')
        except (AttributeError, NotImplementedError):
            pass

        # Note: Individual tag relationships will be rebuilt lazily when accessed
        # This avoids the expensive operation of rebuilding all tag relationships at once

        logger.info("Search index rebuild completed (lazy invalidation)")
    except Exception as e:
        logger.error(f"Error handling search index rebuild signal: {str(e)}")