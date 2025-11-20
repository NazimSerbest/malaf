#!/usr/bin/env python
"""
Test script to verify the ordering fix for Herodotus records.
"""
import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from core.models import PS
from core.admin.ps.optimized_filter import OptimizedTagFilter

def test_herodotus_ordering():
    """Test that Herodotus records are properly ordered."""

    # Create filter parameters for Herodotus+Hist.|||Historiae (using correct field values)
    author_title_pairs = ['Herodotus Hist.|||Historiae']

    # Get the optimized queryset
    optimized_filter = OptimizedTagFilter()
    queryset, cache_key, was_capped, original_count = optimized_filter.get_optimized_queryset(
        name_filters=[],
        title_filters=[],
        tag_filters=[],
        author_title_pairs=author_title_pairs,
        author_filters=[],
        date_from='',
        date_to='',
        user=None,
        show_all=False
    )

    # Apply the same ordering as the hxfilter view
    ordered_queryset = queryset.order_by('date_earliest_num', 'author', 'title',
                                       'passage_level1_number', 'passage_level2_number',
                                       'passage_level3_number', 'id')

    # Get first 100 results to find the specific records
    results = list(ordered_queryset[:100])

    print("First 20 Herodotus records in order:")
    for i, record in enumerate(results[:20], 1):
        print(f"{i:2d}. {record.name}")

    # Check if 1.p comes before 4.124
    names = [r.name for r in results]

    # Look for the specific records mentioned by the user
    herodotus_1p = next((name for name in names if 'Herodotus Hist.|Historiae|1.p' in name), None)
    herodotus_4_124 = next((name for name in names if 'Herodotus Hist.|Historiae|4.124' in name), None)

    print(f"\nLooking for specific records:")
    print(f"Herodotus Hist.|Historiae|1.p found: {herodotus_1p is not None}")
    print(f"Herodotus Hist.|Historiae|4.124 found: {herodotus_4_124 is not None}")

    if herodotus_1p:
        idx_1p = names.index(herodotus_1p)
        print(f"Herodotus Hist.|Historiae|1.p at position: {idx_1p + 1}")

    if herodotus_4_124:
        idx_4_124 = names.index(herodotus_4_124)
        print(f"Herodotus Hist.|Historiae|4.124 at position: {idx_4_124 + 1}")

    if herodotus_1p and herodotus_4_124:
        idx_1p = names.index(herodotus_1p)
        idx_4_124 = names.index(herodotus_4_124)
        if idx_1p < idx_4_124:
            print("✓ SUCCESS: Herodotus Hist.|Historiae|1.p appears before Herodotus Hist.|Historiae|4.124")
            return True
        else:
            print("✗ FAILURE: Herodotus Hist.|Historiae|4.124 appears before Herodotus Hist.|Historiae|1.p")
            return False
    else:
        print("Could not find both expected records in first 10 results")
        print(f"Found: {[n for n in names if 'Herodotus Hist.|Historiae|' in n]}")
        return False

# Test admin methods with and without prefetched data (fixed)
import time
from django.db import connection
from core.models import PS, UnifiedAnnotation, Tag, PS2

print('\\n=== TESTING ADMIN METHOD N+1 FIXES ===')

# Get a sample PS record with annotations
ps_records = list(PS.objects.filter(author='Herodotus Hist.', title='Historiae')[:3])
ps_record = ps_records[0]
print(f'Testing with PS record: {ps_record.name} (ID: {ps_record.id})')

# Get annotations for this record
annotations = list(UnifiedAnnotation.objects.filter(source_type='ps', source_id=ps_record.id, target_type='tag'))
print(f'Record has {len(annotations)} annotations')

# Get tag IDs and prefetch tags
tag_ids = list(set(ann.target_id for ann in annotations))
prefetched_tags = {tag.id: tag for tag in Tag.objects.filter(id__in=tag_ids).only('id', 'name', 'rgb')}
print(f'Prefetched {len(prefetched_tags)} unique tags')

# Test name_display WITHOUT prefetched data (old way - should make N+1 queries)
print('\\n--- TESTING name_display WITHOUT prefetched data ---')
connection.queries_log.clear()

from core.admin.ps.admin import PSAdmin
admin = PSAdmin(PS, None)

start_time = time.time()
result1 = admin.name_display(ps_record, prefetched_annotations={ps_record.id: annotations})
time1 = time.time() - start_time
queries1 = len(connection.queries)

print(f'WITHOUT prefetch: {queries1} queries in {time1:.3f}s')

# Test name_display WITH prefetched data (new way - should not make extra queries)
print('\\n--- TESTING name_display WITH prefetched data ---')
connection.queries_log.clear()

start_time = time.time()
result2 = admin.name_display(ps_record, prefetched_annotations={ps_record.id: annotations}, prefetched_tags=prefetched_tags)
time2 = time.time() - start_time
queries2 = len(connection.queries)

print(f'WITH prefetch: {queries2} queries in {time2:.3f}s')

print(f'\\n=== RESULT ===')
print(f'name_display: {queries1} queries → {queries2} queries')

if queries2 == 0:
    print('✅ SUCCESS: name_display now uses prefetched data!')
elif queries2 < queries1:
    print('⚠️  PARTIAL: Some improvement, but still making queries')
else:
    print('❌ FAILURE: Still has N+1 issues')

# Test translations_toggle WITHOUT prefetched data (old way - should make N+1 queries)
print('\\n--- TESTING translations_toggle WITHOUT prefetched data ---')
connection.queries_log.clear()

start_time = time.time()
result3 = admin.translations_toggle(ps_record)
time3 = time.time() - start_time
queries3 = len(connection.queries)

print(f'WITHOUT prefetch: {queries3} queries in {time3:.3f}s')

# Test translations_toggle WITH prefetched data (new way - should not make extra queries)
print('\\n--- TESTING translations_toggle WITH prefetched data ---')

# Create ps2_map for this record BEFORE clearing queries log
ps2_obj = PS2.objects.filter(name=ps_record.name).first() if ps_record.name else None
ps2_map = {ps_record.name: ps2_obj} if ps_record.name and ps2_obj else {}

connection.queries_log.clear()
start_time = time.time()
result4 = admin.translations_toggle(ps_record, ps2_map)
time4 = time.time() - start_time
queries4 = len(connection.queries)

print(f'WITH prefetch: {queries4} queries in {time4:.3f}s')

print(f'\\n=== RESULT ===')
print(f'translations_toggle: {queries3} queries → {queries4} queries')

if queries4 == 0:
    print('✅ SUCCESS: translations_toggle now uses prefetched data!')
elif queries4 < queries3:
    print('⚠️  PARTIAL: Some improvement, but still making queries')
else:
    print('❌ FAILURE: Still has N+1 issues')

if __name__ == '__main__':
    success = test_herodotus_ordering()
    sys.exit(0 if success else 1)
