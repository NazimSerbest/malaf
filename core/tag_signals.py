"""
Signals to keep the tag hierarchy cache up to date.

Only changes to `Tag` should invalidate the tag hierarchy cache.
Other caches for other features retain their own rules elsewhere.
"""

import logging
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache

from core.models import Tag, UnifiedAnnotation

logger = logging.getLogger(__name__)


TAG_HIERARCHY_CACHE_KEY = 'tag_hierarchy_v1'
UA_HIERARCHY_ADJ_KEY = 'ua_tag_parent_children_v1'
UA_NAME_TO_IDS_KEY = 'ua_tag_name_to_ids_v1'


def _invalidate_tag_hierarchy_cache(source: str) -> None:
    try:
        # Only clear the tag hierarchy cache
        cache.delete(TAG_HIERARCHY_CACHE_KEY)
        # Also clear UA-based hierarchy caches
        cache.delete(UA_HIERARCHY_ADJ_KEY)
        cache.delete(UA_NAME_TO_IDS_KEY)
        logger.info(f"Invalidated tag hierarchy cache due to {source}")
    except Exception as e:
        logger.error(f"Failed to invalidate tag caches: {e}")


@receiver(post_save, sender=Tag)
def invalidate_cache_on_tag_save(sender, instance, created, **kwargs):
    _invalidate_tag_hierarchy_cache('Tag save')


@receiver(post_delete, sender=Tag)
def invalidate_cache_on_tag_delete(sender, instance, **kwargs):
    _invalidate_tag_hierarchy_cache('Tag delete')


@receiver(post_save, sender=UnifiedAnnotation)
def invalidate_cache_on_ua_save(sender, instance, created, **kwargs):
    # Only invalidate when the edge is tag -> tag
    if instance.source_type == 'tag' and instance.target_type == 'tag':
        _invalidate_tag_hierarchy_cache('UnifiedAnnotation save')


@receiver(post_delete, sender=UnifiedAnnotation)
def invalidate_cache_on_ua_delete(sender, instance, **kwargs):
    if instance.source_type == 'tag' and instance.target_type == 'tag':
        _invalidate_tag_hierarchy_cache('UnifiedAnnotation delete')


# Note: Other cache invalidations for other features (e.g., PS/QU relationships)
# are handled in their respective modules/signals.


