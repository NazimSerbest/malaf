#!/usr/bin/env python3
"""
Update PS database with dates from Wikidata CSV using raw SQL
"""

import os
import sys
import csv
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from django.db import connection

def main():
    print("🗄️ UPDATING DATABASE FROM WIKIDATA CSV")

    csv_filename = 'final_wikidata_dates.csv'

    if not os.path.exists(csv_filename):
        print(f"❌ CSV file not found: {csv_filename}")
        return

    # Read the CSV
    authors_with_dates = []
    with open(csv_filename, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if row['earliest_century'] and row['latest_century']:
                authors_with_dates.append({
                    'author': row['author'],
                    'record_count': int(row['record_count']),
                    'earliest_century': row['earliest_century'],
                    'latest_century': row['latest_century']
                })

    print(f"Found {len(authors_with_dates)} authors with date data in CSV")

    # Update database with raw SQL to avoid Django signals
    total_records_updated = 0

    with connection.cursor() as cursor:
        for author_data in authors_with_dates:
            author = author_data['author']
            earliest_century = author_data['earliest_century']
            latest_century = author_data['latest_century']

            print(f"Updating {author}: {author_data['record_count']} records → {earliest_century} to {latest_century}")

            # DEPRECATED: Legacy century fields - will be removed in future version
            import warnings
            warnings.warn(
                "Populating legacy century fields in csv_to_database.py. "
                "These will be removed in a future version.",
                DeprecationWarning,
                stacklevel=2
            )

            # Calculate new date fields from centuries
            from core.utils.date_utils import get_ps_date_range_info, parse_century_string, century_to_earliest_date, century_to_latest_date

            # Create a mock PS record to get the date conversion
            class MockPS:
                def __init__(self, century_earliest, century_latest):
                    self.century_earliest = century_earliest
                    self.century_latest = century_latest

            mock_record = MockPS(earliest_century, latest_century)
            earliest_iso, earliest_num, latest_iso, latest_num, _ = get_ps_date_range_info(mock_record)

            # Update all records for this author - PRIORITY: new fields, LEGACY: old fields for compatibility
            sql = """
            UPDATE core_ps
            SET date_earliest_iso = %s, date_earliest_num = %s,
                date_latest_iso = %s, date_latest_num = %s,
                century_earliest = %s, century_latest = %s
            WHERE date_earliest_iso IS NULL
            AND date_latest_iso IS NULL
            AND SUBSTR(name, 1, INSTR(name || '|', '|') - 1) = %s
            """

            cursor.execute(sql, [
                earliest_iso, earliest_num, latest_iso, latest_num,
                earliest_century, latest_century, author
            ])
            updated = cursor.rowcount
            total_records_updated += updated

            print(f"  ✓ Updated {updated} records")

    # Clear caches once at the end
    print("\n🧹 Clearing caches...")
    try:
        from django.core.cache import cache
        cache.clear()
        print("✓ All caches cleared")
    except Exception as e:
        print(f"Warning: Could not clear caches: {e}")

    print("\n📊 UPDATE COMPLETE:")
    print(f"  Authors processed: {len(authors_with_dates)}")
    print(f"  Total PS records updated: {total_records_updated}")
    print(f"  Average records per author: {total_records_updated/len(authors_with_dates):.1f}" if authors_with_dates else "  Average records per author: N/A")

if __name__ == '__main__':
    main()
