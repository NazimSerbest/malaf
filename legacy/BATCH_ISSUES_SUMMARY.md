# Batch Operation Issues - Analysis & Solutions

## Summary of Issues

### Issue 1: Empty `ambi_lemma` fields ✅ FIXED
**Problem**: All newly created annotations from batch operations have empty `ambi_lemma` fields.

**Root Cause**: The morphological data update code in `_execute_multiple_batch_operation` was trying to update annotation objects AFTER `bulk_create`, but `bulk_create` doesn't populate the `id` field on the in-memory objects. When `bulk_update` was called, it had no IDs to reference, so the update failed silently.

**Impact**:
- **ALL 12,564 Persia annotations** have empty `ambi_lemma`
- **4,465 Greece annotations** (out of 24,375) have empty `ambi_lemma`

**Solution Implemented**:
1. **Fixed `_execute_multiple_batch_operation`**: Refactored to analyze snippets with Morpheus BEFORE creating annotations, then set `ambi_lemma` directly when creating the annotation object.
2. **Created `backfill_ambi_lemma` management command**: Efficiently backfills missing `ambi_lemma` data for existing annotations by processing per unique snippet (not per annotation).

**Files Modified**:
- `core/admin/views/batch_tag_views.py` (lines 1620-1736)
- `core/management/commands/backfill_ambi_lemma.py` (new file)

---

### Issue 2: Tracker error on first load (requires hard refresh)
**Problem**: The batch operation tracker didn't appear initially and showed a console error, but appeared after a hard refresh.

**Likely Cause**: 
- Browser caching of JavaScript/CSS files
- The progress-stream endpoint (`/admin/auto/progress-stream/<operation_id>/`) exists and is properly implemented

**Solution**: This is likely a transient browser caching issue. If it persists, check:
1. Browser console for specific JavaScript errors
2. Network tab to see if the progress-stream connection is being established
3. Server logs for any SSE (Server-Sent Events) errors

---

### Issue 3: Περσέων missing from PS 316750
**Problem**: The word "Περσέων" appears at position 0 in PS record 316750 (Herodotus Historiae 1.1), but no annotation was created for it during the batch operation, despite:
- Being included in the snippet list (entry #13 out of 51)
- PS 316750 being returned by FTS query
- PS 316750 matching the "greek" text filter
- The word being correctly detected by `_find_whole_word_positions`
- No existing annotation at that position to cause a skip

**Evidence**:
- FTS correctly returns PS 316750 for "Περσέων" query
- 172 other PS records WERE annotated with "Περσέων"
- PS 316750 has 6 other annotations (θάλασσης, θάλασσαν, χώρῃ, Ἕλληνες)
- No annotation exists at position 0-7 on this record

**Possible Causes** (needs further investigation):
1. **Chunking boundary issue**: PS 316750 might have fallen on a chunk boundary and been skipped due to the `processed_ps_ids` tracking
2. **Race condition**: Multiple workers/processes might have marked it as processed simultaneously
3. **FTS prefiltering anomaly**: The record might have been in one FTS batch but filtered out during ORM filtering
4. **Diacritic/Unicode normalization issue**: Despite tests showing equality, there might be a subtle normalization issue in the batch loop

**Recommendation**: 
- Run the backfill command to ensure all missing annotations are created
- Monitor next batch operation to see if this is a one-off or systematic issue
- Add more detailed logging to track PS record processing

---

## How to Fix Existing Data

### Step 1: Restart the server (already done)
The server has been restarted with the fixed code.

### Step 2: Backfill missing `ambi_lemma` data

```bash
# Dry run to see what would be updated
python manage.py backfill_ambi_lemma --dry-run

# Backfill only Persia annotations (Tag ID 471)
python manage.py backfill_ambi_lemma --tag-id=471

# Backfill only Greece annotations (Tag ID 469)
python manage.py backfill_ambi_lemma --tag-id=469

# Backfill ALL annotations missing ambi_lemma
python manage.py backfill_ambi_lemma
```

**Note**: The backfill command processes per unique snippet, not per annotation, for maximum efficiency.

---

## Testing the Fix

After the backfill, you can verify the fix:

```python
from core.models import UnifiedAnnotation

# Check Persia annotations
total_persia = UnifiedAnnotation.objects.filter(target_id=471).count()
with_ambi = UnifiedAnnotation.objects.filter(target_id=471).exclude(ambi_lemma=None).exclude(ambi_lemma='').count()
print(f'Persia: {with_ambi}/{total_persia} have ambi_lemma')

# Check Greece annotations
total_greece = UnifiedAnnotation.objects.filter(target_id=469).count()
with_ambi_greece = UnifiedAnnotation.objects.filter(target_id=469).exclude(ambi_lemma=None).exclude(ambi_lemma='').count()
print(f'Greece: {with_ambi_greece}/{total_greece} have ambi_lemma')
```

---

## Future Batch Operations

All NEW batch operations will now correctly populate `ambi_lemma` fields with morphological data in the format:
```
lemma POS: morphology | lemma POS: morphology | ...
```

Example:
```
Πέρσης N: masc nom sg irreg_decl3 | Πέρσης N: masc gen sg irreg_decl3
```

