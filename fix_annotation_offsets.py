#!/usr/bin/env python3
"""
Script to check and fix start_offset and end_offset values for UnifiedAnnotation records.

For each annotation ID, this script:
1. Gets the current snippet from content_text using the stored offsets
2. Compares it with the stored snippet in the annotation
3. If they don't match, finds the correct position in content_text that matches the stored snippet
4. Updates the offset values accordingly
"""

import os
import sys
import django
from django.db import transaction

# Add the project directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')

# Setup Django
django.setup()

from core.models import UnifiedAnnotation, PS

# List of annotation IDs to check and fix
ANNOTATION_IDS = [
    401, 404, 405, 406, 410, 417, 422, 834, 835, 851, 861, 890, 891, 895, 899, 930, 961, 969, 980, 983, 990, 1001, 1013, 1015, 1030, 1035, 1122, 1152, 1163, 1171, 1188, 1191, 1192, 1195, 1200, 1203, 1206, 1225, 1231, 1241, 1244, 1259, 1262, 1268, 1277, 1279, 1298, 1304, 1309, 1319, 1320, 1338, 1354, 1359, 1360, 1367, 1369, 1371, 1373, 1374, 1375, 1379, 1391, 1393, 1394, 1398, 1399, 1400, 1401, 1406, 1410, 1412, 1414, 1416, 1422, 1423, 1425, 1428, 1430, 1436, 1437, 1441, 1442, 1443, 1444, 1445, 1446, 1447, 1451, 1457, 1470, 1471, 1473, 1476, 1479, 1482, 1483, 1485, 1490, 1496, 1502, 1510, 1521, 1522, 1526, 1533, 1534, 1535, 1536, 1537, 1540, 1542, 1543, 1545, 1550, 1551, 1552, 1553, 1558, 1571, 1580, 1585, 1586, 1587, 1589, 1594, 1595, 1599, 1602, 1607, 1612, 1621, 1626, 1631, 1632, 1638, 1640, 1641, 1653, 1657, 1659, 1666, 1667, 1671, 1672, 1675, 1676, 1684, 1686, 1690, 1698, 1699, 1700, 1701, 1704, 1714, 1716, 1721, 1724, 1726, 1731, 1736, 1738, 1739, 1740, 1745, 1746, 1748, 1749, 1751, 1755, 1756, 1757, 1760, 1761, 1763, 1768, 1769, 1771, 1783, 1786, 1789, 1794, 1795, 1796, 1800, 1801, 1802, 1805, 1806, 1807, 1808, 1810, 1811, 1812, 1819, 1820, 1821, 1828, 1829, 1831, 1833, 1838, 1839, 1849, 1856, 1857, 1862, 1867, 1882, 1885, 1889, 1890, 1895, 1896, 1897, 1901, 1904, 1913, 1917, 1921, 1922, 1923, 1926, 1928, 1929, 1931, 1932, 1939, 1947, 1949, 1966, 1967, 1969, 1971, 1972, 1973, 1974, 1977, 1978, 1980, 1981, 1986, 1991, 1998, 2000, 2002, 2004, 2006, 2014, 2018, 2019, 2026, 2027, 2028, 2031, 2038, 2039, 2040, 2050, 2051, 2054, 2058, 2059, 2066, 2073, 2075, 2077, 2080, 2081, 2082, 2083, 2085, 2086, 2093, 2094, 2095, 2096, 2097, 2098, 2099, 2102, 2103, 2106, 2107, 2108, 2109, 2111, 2113, 2115, 2116, 2119, 2120, 2123, 2128, 2129, 2130, 2131, 2132, 2141, 2142, 2144, 2145, 2147, 2148, 2150, 2152, 2153, 2154, 2155, 2156, 2161, 2162, 2163, 2164, 2167, 2168, 2175, 2176, 2178, 2179, 2180, 2181, 2183, 2184, 2186, 2187, 2188, 2189, 2190, 2191, 2197, 2198, 2200, 2201, 2202, 2204, 2205, 2208, 2209, 2217, 2220, 2221, 2222, 2223, 2224, 2225, 2226, 2227, 2228, 2229, 2232, 2233, 2245, 2246, 2247, 2253, 2258, 2266, 2270, 2272, 2273, 2275, 2283, 2285, 2288, 2290, 2291, 2293, 2299, 2300, 2301, 2302, 2303, 2315, 2319, 2320, 2321, 2322, 2324, 2327, 2328, 2331, 2332, 2333, 2334, 2336, 2338, 2339, 2340, 2343, 2344, 2345
]

def find_snippet_position(content_text, snippet):
    """
    Find the position of a snippet in the content text.
    Returns (start_offset, end_offset) or None if not found.
    """
    if not content_text or not snippet:
        return None

    # Try exact match first
    start_pos = content_text.find(snippet)
    if start_pos != -1:
        return start_pos, start_pos + len(snippet)

    # If exact match fails, try with some flexibility
    # Remove extra whitespace and try again
    normalized_content = ' '.join(content_text.split())
    normalized_snippet = ' '.join(snippet.split())

    start_pos = normalized_content.find(normalized_snippet)
    if start_pos != -1:
        # Need to map back to original positions
        # This is approximate - we'll use the normalized match as a guide
        return start_pos, start_pos + len(snippet)

    # Try case-insensitive match
    start_pos = content_text.lower().find(snippet.lower())
    if start_pos != -1:
        return start_pos, start_pos + len(snippet)

    return None

def process_annotation(annotation_id):
    """
    Process a single annotation to check and fix its offsets.
    Returns True if changes were made, False otherwise.
    """
    try:
        # Get the annotation
        annotation = UnifiedAnnotation.objects.get(id=annotation_id)

        # Skip if not a PS annotation
        if annotation.source_type != 'ps':
            print(f"Annotation {annotation_id}: Skipping non-PS annotation (type: {annotation.source_type})")
            return False

        # Get the PS record
        try:
            ps_record = PS.objects.get(id=annotation.source_id)
        except PS.DoesNotExist:
            print(f"Annotation {annotation_id}: PS record {annotation.source_id} not found")
            return False

        content_text = ps_record.content_text
        if not content_text:
            print(f"Annotation {annotation_id}: No content_text in PS record {annotation.source_id}")
            return False

        stored_snippet = annotation.snippet
        if not stored_snippet:
            print(f"Annotation {annotation_id}: No stored snippet")
            return False

        # Get current snippet from offsets
        current_start = annotation.start_offset
        current_end = annotation.end_offset

        if current_start < 0 or current_end > len(content_text) or current_start >= current_end:
            print(f"Annotation {annotation_id}: Invalid current offsets ({current_start}:{current_end})")
            current_snippet = ""
        else:
            current_snippet = content_text[current_start:current_end]

        # Compare snippets
        if current_snippet == stored_snippet:
            print(f"Annotation {annotation_id}: Snippets match - no changes needed")
            return False

        print(f"Annotation {annotation_id}: Snippets don't match!")
        print(f"  Stored snippet: '{stored_snippet}'")
        print(f"  Current snippet: '{current_snippet}'")

        # Find correct position
        correct_position = find_snippet_position(content_text, stored_snippet)
        if correct_position is None:
            print(f"Annotation {annotation_id}: Could not find snippet '{stored_snippet}' in content_text")
            return False

        new_start, new_end = correct_position
        print(f"Annotation {annotation_id}: Updating offsets from ({current_start}:{current_end}) to ({new_start}:{new_end})")

        # Verify the new position
        verified_snippet = content_text[new_start:new_end]
        if verified_snippet != stored_snippet:
            print(f"Annotation {annotation_id}: Verification failed - new snippet doesn't match stored snippet")
            print(f"  Expected: '{stored_snippet}'")
            print(f"  Got: '{verified_snippet}'")
            return False

        # Update the annotation
        annotation.start_offset = new_start
        annotation.end_offset = new_end
        annotation.save()

        print(f"Annotation {annotation_id}: Successfully updated offsets")
        return True

    except UnifiedAnnotation.DoesNotExist:
        print(f"Annotation {annotation_id}: Not found")
        return False
    except Exception as e:
        print(f"Annotation {annotation_id}: Error processing - {str(e)}")
        return False

def main():
    """Main function to process all annotations."""
    print(f"Processing {len(ANNOTATION_IDS)} annotations...")

    updated_count = 0
    error_count = 0

    with transaction.atomic():
        for annotation_id in ANNOTATION_IDS:
            if process_annotation(annotation_id):
                updated_count += 1
            else:
                error_count += 1

    print("\nSummary:")
    print(f"  Total annotations processed: {len(ANNOTATION_IDS)}")
    print(f"  Successfully updated: {updated_count}")
    print(f"  No changes needed or errors: {error_count}")

if __name__ == "__main__":
    main()
