# Greek Accent Normalization Fix

**Date:** October 25, 2025  
**Issue:** Grave-accented Greek forms (θεοὶ, θεοὺς) were missing from batch tag operations  
**Status:** ✅ FIXED

## Problem Summary

When using the Greek Tokenizer to populate the textarea for batch tag operations with forms of θεός, the system was only returning forms with **acute accents** (θεοί, θεούς) but not their **grave accent** equivalents (θεοὶ, θεοὺς).

### Root Cause

The LemmatizedAncientGreekXML `uniqueTokens` corpus has **separate entries** for forms with acute and grave accents:

- **Forms with acute accents** have lemma information:
  - `θεοί` → has `<e>θεός</e>` lemma tag ✅
  - `θεούς` → has `<e>θεός</e>` lemma tag ✅

- **Forms with grave accents** are orphaned (no lemma tags):
  - `θεοὶ` → NO lemma tag ❌
  - `θεοὺς` → NO lemma tag ❌

When the mining script processed the XML, it only associated acute-accented forms with lemmas. Grave-accented forms were ignored because they had no lemma associations.

### Impact

This caused batch tag operations to miss thousands of valid occurrences:
- The October 13, 2025 batch operation for θεός only included 16 forms (all acute accents)
- It missed all grave-accented forms like θεοὶ and θεοὺς
- In Ancient Greek texts, grave accents appear frequently (5,499 occurrences of θεοὺς alone)

## Solution Implemented

### 1. Accent Normalization Utility (`greek_accent_normalization.py`)

Created a new utility module that provides:

```python
from greek_accent_normalization import (
    normalize_grave_to_acute,  # θεοὶ → θεοί
    normalize_acute_to_grave,  # θεοί → θεοὶ
    generate_accent_variants,  # θεοί → ['θεοί', 'θεοὶ']
    get_accent_info            # Detailed accent analysis
)
```

**Key mappings:**
- `ὰ` (U+1F70) ↔ `ά` (U+03AC) - alpha
- `ὲ` (U+1F72) ↔ `έ` (U+03AD) - epsilon  
- `ὴ` (U+1F74) ↔ `ή` (U+03AE) - eta
- `ὶ` (U+1F76) ↔ `ί` (U+03AF) - iota
- `ὸ` (U+1F78) ↔ `ό` (U+03CC) - omicron
- `ὺ` (U+1F7A) ↔ `ύ` (U+03CD) - upsilon
- `ὼ` (U+1F7C) ↔ `ώ` (U+03CE) - omega

### 2. Greek Forms Mining (`mine_greek_forms_unique_tokens.py`)

Updated the mining script to automatically generate and include accent variants when processing forms with lemmas:

```python
# If the form has lemmas, add it normally
if form and lemmas:
    for lemma in lemmas:
        attested_forms[lemma].add(form)
        # Also generate and add accent variants
        variants = generate_accent_variants(form)
        for variant in variants:
            if variant != form:
                attested_forms[lemma].add(variant)
```

**Results:**
- Before: 252,503 total forms, θεός had 19 forms
- After: 439,987 total forms (+74%), θεός has 30 forms

### 3. Morpheus Service (`core/services/morpheus_service.py`)

Updated `_generate_greek_paradigm()` to ensure accent variants are included when returning forms:

```python
if lemma in greek_forms_data:
    forms = greek_forms_data[lemma]
    # Ensure we have both acute and grave accent variants
    all_forms = set(forms)
    for form in forms:
        variants = generate_accent_variants(form)
        all_forms.update(variants)
    return sorted(list(all_forms))
```

### 4. Batch Tag Views (`core/admin/views/batch_tag_views.py`)

Added FTS prefiltering expansion to search for both acute and grave variants:

```python
def _expand_snippets_with_accent_variants(snippets):
    """Expand Greek snippets to include both acute and grave accent variants."""
    expanded = set()
    for snippet in snippets:
        if snippet and snippet.strip():
            expanded.add(snippet.strip())
            variants = generate_accent_variants(snippet.strip())
            expanded.update(variants)
    return sorted(list(expanded))
```

Applied to all FTS prefiltering paths:
- `batch_tag_preview_view` (line 330-340)
- `batch_tag_add_view` (line 632-640)
- `batch_tag_add_view` (line 695-706) 
- `_execute_multiple_batch_operation` (line 1498-1506)

## Verification

```python
# Test with θεός
θεός forms before fix: 19
θεός forms after fix: 30

# Specifically checking the problematic forms:
'θεοί' (acute) in forms: ✅ True
'θεοὶ' (grave) in forms: ✅ True  # NOW INCLUDED!
'θεούς' (acute) in forms: ✅ True
'θεοὺς' (grave) in forms: ✅ True  # NOW INCLUDED!
```

## Files Modified

1. **NEW:** `greek_forms_project/greek_accent_normalization.py` - Core accent normalization utilities
2. **UPDATED:** `greek_forms_project/mine_greek_forms_unique_tokens.py` - Mining with accent variants
3. **UPDATED:** `greek_forms_project/greek_forms_unique_tokens_utils.py` - Same fix for utility version
4. **UPDATED:** `core/services/morpheus_service.py` - Paradigm generation with accent variants
5. **UPDATED:** `core/admin/views/batch_tag_views.py` - FTS prefiltering with accent variants
6. **REGENERATED:** `greek_forms_project/attested_forms_unique_tokens.json` - Database with 439,987 forms

## Usage Going Forward

### For Users

1. **Greek Tokenizer:** When you enter a lemma like θεός, the textarea will now automatically include BOTH acute and grave accent variants.

2. **Batch Tag Operations:** The FTS search will automatically find both variants, so you don't need to manually enter both θεοί and θεοὶ.

3. **Search Results:** All matching forms will be found regardless of whether the text contains acute or grave accents.

### For Developers

1. **Regenerating the database:**
   ```bash
   cd greek_forms_project
   source ../venv/bin/activate
   python mine_greek_forms_unique_tokens.py
   ```

2. **Using accent normalization in code:**
   ```python
   from greek_accent_normalization import generate_accent_variants
   
   # Get all variants
   variants = generate_accent_variants('θεοί')
   # Returns: ['θεοί', 'θεοὶ']
   
   # Use in searches
   for variant in variants:
       results = PS.objects.filter(content_text__contains=variant)
   ```

3. **Testing accent normalization:**
   ```bash
   cd greek_forms_project
   python greek_accent_normalization.py
   ```

## Historical Context

- **October 13, 2025 15:33:16:** Batch operation for θεός added 114,616 annotations using 16 forms
- **October 13, 2025 (later):** User had to run a separate operation for θεοὶ because it was missed
- **October 25, 2025:** Fix implemented and verified

## Technical Notes

### Why This Matters

In Ancient Greek, the grave accent (`) is used instead of the acute accent (´) in certain prosodic contexts (typically on the final syllable of a word when it's not followed by a pause). Both forms represent the **same morphological form** but appear differently in texts depending on context.

### Performance Impact

- Database size increased by 74% (from 252K to 440K forms)
- Minimal performance impact on searches due to FTS optimization
- The extra variants improve recall significantly (no more missed forms)

### Backward Compatibility

- Existing annotations are not affected
- Previous batch operations can be re-run to catch missed forms
- The fix is transparent to users (automatic expansion)

## Related Issues

- See `BATCH_OPERATION_FIX.md` for the multiple-batch PS tracking fix
- Both fixes ensure comprehensive annotation coverage

---

**Conclusion:** This fix ensures that the Greek Tokenizer and batch tag operations handle Ancient Greek accentuation properly, finding all morphological variants regardless of whether they use acute or grave accents.










