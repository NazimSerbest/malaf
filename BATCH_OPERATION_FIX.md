# Multiple-Batch Operation Fix

## Problem Summary

The multiple-batch operation (`_execute_multiple_batch_operation`) was skipping PS records that had already been processed by earlier actions in the same batch, causing valid annotations to be missed.

### Specific Issue
- **What happened**: PS 316750 (Herodotus Historiae 1.1) contains "Περσέων" at position 0
- **Expected**: Annotation should be created for "Περσέων" at position 0
- **Actual**: Annotation was missed because PS 316750 was marked as "processed" by an earlier action
- **Root cause**: Global `processed_ps_ids` set tracked PS records across all actions

### Why This Was Wrong

A single PS record can contain **multiple different snippets** from **different actions**:
- Action 1 might tag "θάλασσης" in PS 316750
- Action 13 might tag "Περσέων" in PS 316750

With the old code:
1. Action 1 processes PS 316750, creates annotations, adds 316750 to `processed_ps_ids`
2. Action 13 tries to process PS 316750, sees it in `processed_ps_ids`, **skips it entirely**
3. "Περσέων" annotation never gets created

## Fix Applied

### Changes Made to `core/admin/views/batch_tag_views.py`

1. **Removed global `processed_ps_ids` tracking** (lines 1543-1544)
   - Deleted: `processed_ps_ids = set()`
   - Deleted: `processed_snippets_total = 0` (unused variable)

2. **Removed PS skip checks in first pass** (lines 1643-1644)
   - Deleted: Check if `ps.id in processed_ps_ids`
   - Now processes all PS records for snippet collection

3. **Removed PS skip checks in second pass** (lines 1683-1685)
   - Deleted: Check if `ps.id in processed_ps_ids`
   - Deleted: `processed_ps_ids.add(ps.id)`
   - Now processes all PS records for annotation creation

4. **Added explanatory comment** (lines 1543-1546)
   - Documents why we don't track processed_ps_ids globally
   - Explains that existing_map provides sufficient duplicate prevention

## Why This Fix Is Safe

### No Duplicate Annotations
The `existing_map` (built per chunk, lines 1607-1620) prevents duplicates at the **correct granularity**:
- Key: `(ps.id, tag.id)`
- Value: Set of `(start_offset, end_offset)` tuples
- Check: Line 1705 skips if annotation already exists at exact position

### No N+1 Queries
The code remains optimized with bulk operations:
1. **Bulk fetch existing annotations** (1 query per chunk):
   ```python
   existing_qs = UnifiedAnnotation.objects.filter(
       source_type='ps',
       target_type='tag',
       target_id__in=tag_id_list,
       source_id__in=ps_id_list
   ).values('source_id', 'target_id', 'start_offset', 'end_offset')
   ```

2. **Bulk create new annotations** (1 query per chunk):
   ```python
   annotation_model.objects.bulk_create(new_annotations, batch_size=5000)
   ```

### Cache Invalidations at End
All cache invalidations happen after all actions complete (lines 1836-1866):
- `cache.delete('tag_hierarchy_v1')`
- `cache.delete('tag_ps_relationships')`
- `cache.delete_pattern('tag_ps_relationships_*')`
- `batch_tag_service.rebuild_tag_ps_relationships_for(affected_tag_ids)`

## Performance Impact

### Before Fix
- Some PS records skipped unnecessarily
- Slight memory/time savings from skipping (but incorrect results)

### After Fix
- All PS records processed correctly for each action
- Minimal performance impact because:
  - FTS prefiltering still reduces candidate set
  - Bulk operations remain unchanged
  - existing_map prevents actual duplicate work
  - Same PS might be checked multiple times, but only new annotations created

### Expected Overhead
- If a PS appears in N actions, it's now processed N times (correct behavior)
- Each processing checks existing_map (O(1) lookup per position)
- Only new, non-duplicate annotations are created

## How to Verify the Fix

### 1. Check Previous Batch Operations
```python
from core.models import BatchTagCommandLog
from django.utils import timezone

# Find multiple-batch operations
logs = BatchTagCommandLog.objects.filter(
    details__contains='Multiple-batch operation'
).order_by('-timestamp')[:10]

for log in logs:
    print(f"{log.timestamp}: {log.details}")
    print(f"  Snippets: {len(log.snippets)}, PS: {log.total_ps_processed}, Added: {log.total_tags_added}")
```

### 2. Test with New Multiple-Batch Operation
1. Create a multiple-batch operation with overlapping PS records
2. Use different snippets in each action that appear in the same PS
3. Verify all snippets get annotated

### 3. Check PS 316750 Specifically
```python
from core.models import UnifiedAnnotation

# Check annotations at PS 316750
annotations = UnifiedAnnotation.objects.filter(
    source_type='ps',
    source_id=316750,
    target_type='tag'
).order_by('start_offset')

for ann in annotations:
    print(f"Position {ann.start_offset}-{ann.end_offset}: '{ann.snippet}' -> {ann.target_name}")
```

## Comparison to Single-Batch Operation

### Single-Batch Operation (batch_tag_add_view)
- Processes one action at a time
- Iterates through PS records once
- Never had the `processed_ps_ids` issue

### Multiple-Batch Operation (NOW FIXED)
- Processes multiple actions in sequence
- Each action independently processes its PS candidates
- No longer skips PS records across actions
- **Now behaves the same as running N single-batch operations**

## Date of Fix
- **Applied**: 2025-10-24
- **File**: `core/admin/views/batch_tag_views.py`
- **Lines Changed**: 1543-1544, 1643-1644, 1683-1685
- **Backward Compatible**: Yes (only affects future operations)

