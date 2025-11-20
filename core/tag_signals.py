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
TAG_DESCENDANT_COUNTS_KEY = 'tag_descendant_counts_v1'


def _invalidate_tag_hierarchy_cache(source: str) -> None:
    try:
        # Only clear the tag hierarchy cache
        cache.delete(TAG_HIERARCHY_CACHE_KEY)
        # Also clear UA-based hierarchy caches
        cache.delete(UA_HIERARCHY_ADJ_KEY)
        cache.delete(UA_NAME_TO_IDS_KEY)
        # Clear descendant counts cache
        cache.delete(TAG_DESCENDANT_COUNTS_KEY)
        logger.info(f"Invalidated tag hierarchy cache due to {source}")
    except Exception as e:
        logger.error(f"Failed to invalidate tag caches: {e}")


@receiver(post_save, sender=Tag)
def invalidate_cache_on_tag_save(sender, instance, created, **kwargs):
    _invalidate_tag_hierarchy_cache('Tag save')


@receiver(post_save, sender=Tag)
def sync_tag_hierarchy_annotations(sender, instance, created, **kwargs):
    """Synchronize UnifiedAnnotation records for tag hierarchy whenever a tag is saved"""
    try:
        # Import here to avoid circular imports
        from core.services.tag_service import TagService

        tag_service = TagService()
        tag_service._create_tag_hierarchy_annotations(instance)
    except Exception as e:
        logger.error(f"Error syncing tag hierarchy annotations for tag {instance.name}: {str(e)}")
        # Don't raise the exception - we don't want to break tag saves


@receiver(post_delete, sender=Tag)
def invalidate_cache_on_tag_delete(sender, instance, **kwargs):
    _invalidate_tag_hierarchy_cache('Tag delete')


@receiver(post_delete, sender=Tag)
def cascade_delete_unified_annotations_on_tag_delete(sender, instance, **kwargs):
    """
    When a Tag is deleted, cascade delete all UnifiedAnnotations that reference it.
    This prevents orphaned annotation records.
    """
    try:
        # Delete annotations where this tag was the source
        source_annotations = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=instance.id
        )
        source_count = source_annotations.count()
        source_annotations.delete()

        # Delete annotations where this tag was the target
        target_annotations = UnifiedAnnotation.objects.filter(
            target_type='tag',
            target_id=instance.id
        )
        target_count = target_annotations.count()
        target_annotations.delete()

        total_deleted = source_count + target_count
        if total_deleted > 0:
            logger.info(f"Cascade deleted {total_deleted} UnifiedAnnotations for deleted Tag '{instance.name}' (ID: {instance.id}): {source_count} source, {target_count} target")

    except Exception as e:
        logger.error(f"Error during cascade delete of UnifiedAnnotations for Tag '{instance.name}' (ID: {instance.id}): {str(e)}")
        # Don't raise the exception - we don't want to prevent the tag deletion
        # The annotations will become orphaned, but that's better than blocking the deletion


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


