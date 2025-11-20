"""
Batch cache invalidation utilities for bulk operations
"""
from django.core.cache import cache
from django.contrib.auth import get_user_model


def invalidate_batch_user_caches(user_ids):
    """Invalidate caches for multiple users in batch"""
    if not user_ids:
        return
    
    # Convert to set to remove duplicates
    user_ids = set(user_ids)
    
    print(f"🗑️ Batch invalidating caches for {len(user_ids)} users")
    
    # Invalidate user profile caches
    cache_keys_to_delete = []
    for user_id in user_ids:
        cache_keys_to_delete.extend([
            f'user_profile_{user_id}',
            f'user_annotations_api_{user_id}_',
            f'user_annotations_api_{user_id}_Manual_',
            f'user_annotations_api_{user_id}_Semi-Auto_',
            f'user_annotations_api_{user_id}_Auto_',
        ])
    
    # Delete all cache keys at once
    cache.delete_many(cache_keys_to_delete)
    print(f"✅ Batch cache invalidation completed for {len(user_ids)} users")


def invalidate_all_user_profile_caches():
    """Invalidate all user profile caches (use with caution)"""
    print("🗑️ Invalidating ALL user profile caches")
    
    # Get all user IDs
    User = get_user_model()
    user_ids = User.objects.values_list('id', flat=True)
    
    # Invalidate all user caches
    invalidate_batch_user_caches(user_ids)


def invalidate_caches_for_annotation_batch(annotations):
    """Invalidate caches for a batch of annotations"""
    if not annotations:
        return
    
    # Collect all unique user IDs from the annotations
    user_ids = set()
    
    for annotation in annotations:
        if hasattr(annotation, 'created_by_id') and annotation.created_by_id:
            user_ids.add(annotation.created_by_id)
        if hasattr(annotation, 'updated_by_id') and annotation.updated_by_id:
            user_ids.add(annotation.updated_by_id)
    
    # Invalidate caches for all affected users
    invalidate_batch_user_caches(user_ids)
