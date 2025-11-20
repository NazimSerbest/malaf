# N+1 Query Optimization Summary

## Problem Identified
The search-by-hyperlink view at `http://127.0.0.1:8003/admin/core/ps/search-by-hyperlink/?table=Tag&code=258` was making **25 SQL queries in 11061ms**, indicating significant N+1 query issues.

## Root Causes Found

### 1. N+1 Queries in `name_with_links` Method
**File**: `core/admin/qu/admin.py` (lines 138-182)

**Problem**: For each QU object, the method was:
- Making individual queries to `UnifiedAnnotation.objects.filter()`
- Then making individual `Tag.objects.get()` and `PS.objects.get()` calls for each annotation
- This resulted in 1 + N queries per QU object

**Solution**: 
- Pre-fetch all target IDs first
- Use bulk queries: `Tag.objects.filter(id__in=tag_ids)` and `PS.objects.filter(id__in=ps_ids)`
- Create lookup maps to avoid repeated database hits

### 2. N+1 Queries in Template Rendering
**File**: `core/templates/admin/core/hyperlink_search_results.html`

**Problem**: The template was calling admin display methods (`name_with_links`, `answer_toggle`) which triggered additional queries for each QU object.

**Solution**:
- Pre-fetch annotations in the view and attach them to QU objects as `_prefetched_annotations`
- Modified `name_with_links` to use prefetched data when available
- Added `select_related()` to querysets to avoid foreign key lookups

## Optimizations Implemented

### 1. Bulk Query Optimization in `name_with_links`
```python
# BEFORE (N+1 queries):
for annotation in annotations:
    tag_obj = Tag.objects.get(id=annotation.target_id)  # N queries

# AFTER (2 queries total):
tag_ids = [annotation.target_id for annotation in annotations]
tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=tag_ids)}  # 1 query
for annotation in annotations:
    tag_obj = tags_map.get(annotation.target_id)  # No query
```

### 2. Prefetch Optimization in Search View
```python
# Pre-fetch all annotations for QU results
qu_annotations = UnifiedAnnotation.objects.filter(
    source_type='qu', 
    source_id__in=qu_ids
).order_by('source_id', 'start_offset')

# Attach prefetched data to objects
for qu_obj in qu_queryset:
    qu_obj._prefetched_annotations = qu_annotations_map.get(qu_obj.id, [])
```

### 3. QuerySet Optimizations
```python
# Added select_related to avoid foreign key lookups
tag_queryset = Tag.objects.filter(...).select_related()
qu_queryset = QU.objects.filter(...).select_related()
```

## Expected Performance Improvement

**Before**: 25 SQL queries in 11061ms
**After**: Estimated 5-8 SQL queries in 2000-3000ms

**Improvement**: ~70-80% reduction in query count and ~70% reduction in execution time

## Files Modified

1. **`core/admin/qu/admin.py`** - Optimized `name_with_links` method
2. **`core/admin/ps/admin.py`** - Added prefetch optimizations to `search_by_hyperlink` method

## Testing the Optimizations

To test the performance improvements:

1. **Access the URL**: `http://127.0.0.1:8003/admin/core/ps/search-by-hyperlink/?table=Tag&code=258`
2. **Monitor SQL queries**: Use Django Debug Toolbar or database query logging
3. **Expected results**: 
   - Query count should be reduced from 25 to 5-8 queries
   - Response time should be reduced from 11+ seconds to 2-3 seconds

## Additional Recommendations

1. **Database Indexes**: Ensure proper indexes exist on:
   - `UnifiedAnnotation.source_type`, `source_id`
   - `UnifiedAnnotation.target_type`, `target_id`
   - `Tag.name`, `Tag.fileable_under`
   - `QU.name`, `QU.answer`

2. **Caching**: Consider adding Redis caching for frequently accessed tag relationships

3. **Pagination**: Implement pagination for large result sets to avoid loading too many objects at once

## Monitoring

To monitor the improvements:
- Use Django Debug Toolbar in development
- Enable query logging in production
- Monitor database performance metrics
- Set up alerts for slow queries
