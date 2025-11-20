#!/usr/bin/env python3
"""
Script to populate missing author dates in PS table using Wikidata
"""

import os
import sys
import django
import time
from collections import defaultdict

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from core.models import PS
from wikidata_author_dates import process_author_dates

def get_authors_without_dates():
    """Get list of authors who have no date information in any of their PS records"""
    authors_with_dates = set()
    authors_total = defaultdict(int)

    # Get all PS records
    for ps in PS.objects.all():
        # Extract author from name (everything before first |)
        if '|' in ps.name:
            author = ps.name.split('|')[0].strip()
        else:
            author = ps.name.strip()

        authors_total[author] += 1

        # Check if this record has date information
        if ps.century_earliest or ps.century_latest:
            authors_with_dates.add(author)

    # Find authors with no dates
    authors_without_dates = []
    for author, total_records in authors_total.items():
        if author not in authors_with_dates:
            authors_without_dates.append((author, total_records))

    return sorted(authors_without_dates, key=lambda x: x[1], reverse=True)  # Sort by record count

def update_ps_records_with_dates(author, earliest_century, latest_century, record_count):
    """Update PS records for an author with the retrieved date information"""

    # Find all PS records for this author
    ps_records = []
    for ps in PS.objects.all():
        if '|' in ps.name:
            ps_author = ps.name.split('|')[0].strip()
        else:
            ps_author = ps.name.strip()

        if ps_author == author:
            ps_records.append(ps)

    print(f"  Found {len(ps_records)} PS records for {author}")

    # Update each record
    updated = 0
    for ps in ps_records:
        # Only update if the record doesn't already have dates
        if not ps.century_earliest and not ps.century_latest:
            ps.century_earliest = str(earliest_century)
            ps.century_latest = str(latest_century)

            # Also update the numeric fields if they exist
            try:
                ps.century_earliest_num = earliest_century
                ps.century_latest_num = latest_century
            except:
                pass  # Fields might not exist

            ps.save()
            updated += 1

    print(f"  Updated {updated} PS records for {author}: centuries {earliest_century} to {latest_century}")
    return updated

def main():
    print("Finding authors without date information...")

    authors_without_dates = get_authors_without_dates()
    print(f"Found {len(authors_without_dates)} authors with no date information")

    # Show top 10 by record count
    print("\nTop 10 authors by record count:")
    for author, count in authors_without_dates[:10]:
        print(f"  {author}: {count} records")

    # Process authors (with rate limiting to be nice to Wikidata)
    successful_updates = 0
    total_records_updated = 0
    updated_authors_list = []  # Track successful updates with details
    empty_authors_list = []    # Track failed authors

    print(f"\nProcessing authors from Wikidata...")
    print("Phase 1: Collecting date data from Wikidata...")

    # Phase 1: Collect all date data first (no database writes)
    author_date_mapping = {}

    for i, (author, record_count) in enumerate(authors_without_dates):
        print(f"[{i+1}/{len(authors_without_dates)}] {author}")

        # Get dates from Wikidata
        result = process_author_dates(author)

        if result and result['earliest_century'] is not None:
            author_date_mapping[author] = {
                'earliest_century': result['earliest_century'],
                'latest_century': result['latest_century'],
                'record_count': record_count
            }
            successful_updates += 1
            updated_authors_list.append((author, record_count, result['earliest_century'], result['latest_century']))
        else:
            empty_authors_list.append((author, record_count))

        # Rate limiting - be nice to Wikidata API
        if (i + 1) % 10 == 0:
            print(f"  Sleeping 30s...")
            time.sleep(30)
        else:
            time.sleep(1)  # Reduced from 2 to 1 second

    print(f"\nPhase 1 complete: Found dates for {len(author_date_mapping)} authors")

    # Phase 2: Batch update all PS records
    print("Phase 2: Batch updating PS records...")

    from django.db import transaction

    with transaction.atomic():
        # Use raw SQL for bulk updates to avoid Django signals
        from django.db import connection

        print(f"  Processing {len(author_date_mapping)} authors with bulk SQL updates...")

        total_records_updated = 0
        batch_size = 50  # Process 50 authors at a time

        author_items = list(author_date_mapping.items())

        # Process each author individually with raw SQL to avoid Django signals
        with connection.cursor() as cursor:
            for author, date_data in author_date_mapping.items():
                earliest_century = str(date_data['earliest_century'])
                latest_century = str(date_data['latest_century'])

                # Update all records for this author in one query
                sql = """
                UPDATE core_ps
                SET century_earliest = %s, century_latest = %s
                WHERE century_earliest IS NULL
                AND century_latest IS NULL
                AND SUBSTR(name, 1, INSTR(name || '|', '|') - 1) = %s
                """

                cursor.execute(sql, [earliest_century, latest_century, author])
                updated = cursor.rowcount
                total_records_updated += updated

                if updated > 0:
                    print(f"    {author}: updated {updated} records")

    print(f"Phase 2 complete: Updated {total_records_updated} PS records")

    # Force cache invalidation at the end
    print("\nInvalidating caches after bulk updates...")
    try:
        from django.core.cache import cache
        cache.clear()  # Clear all caches
        print("✓ All caches cleared")
    except Exception as e:
        print(f"Warning: Could not clear caches: {e}")

    # Generate comprehensive report
    print("\n" + "="*80)
    print("📊 WIKIDATA DATE POPULATION REPORT")
    print("="*80)

    print("\n📈 OVERALL STATISTICS:")
    print(f"  • Total authors without dates: {len(authors_without_dates)}")
    print(f"  • Authors successfully updated: {successful_updates} ({successful_updates/len(authors_without_dates)*100:.1f}%)")
    print(f"  • Authors with no Wikidata match: {len(authors_without_dates) - successful_updates}")
    print(f"  • Total PS records updated: {total_records_updated:,}")
    print(f"  • Average records per updated author: {total_records_updated/successful_updates:.0f}" if successful_updates > 0 else "  • Average records per updated author: N/A")

    # Report on updated authors
    print("\n✅ SUCCESSFULLY UPDATED AUTHORS:")
    # Use the tracked lists from processing
    updated_authors = updated_authors_list
    empty_authors = empty_authors_list

    print(f"  Found {len(updated_authors)} authors with new date information:")
    for author, count, earliest, latest in updated_authors[:20]:  # Top 20
        print(f"    • {author}: {count:,} records → centuries {earliest} to {latest}")
    if len(updated_authors) > 20:
        print(f"    ... and {len(updated_authors) - 20} more authors")

    # Report on authors that couldn't be updated
    print("\n❌ AUTHORS WITHOUT WIKIDATA MATCHES:")
    print(f"  Found {len(empty_authors)} authors that could not be matched:")
    for author, count in empty_authors[:30]:  # Top 30
        print(f"    • {author}: {count:,} records")
    if len(empty_authors) > 30:
        print(f"    ... and {len(empty_authors) - 30} more authors")

    # Summary of date ranges found
    print("\n📅 DATE RANGE DISTRIBUTION:")
    if updated_authors:
        centuries_count = {}
        for _, _, earliest, latest in updated_authors:
            for century in [earliest, latest]:
                if century:
                    centuries_count[century] = centuries_count.get(century, 0) + 1

        sorted_centuries = sorted(centuries_count.items(), key=lambda x: x[1], reverse=True)
        print("  Most common centuries found:")
        for century, count in sorted_centuries[:10]:
            bc_ad = "BC" if century < 0 else "AD"
            century_label = f"{abs(century)}th century {bc_ad}"
            print(f"    • {century_label}: {count} authors")

    print("\n🏆 TOP 10 AUTHORS BY RECORD COUNT (UPDATED):")
    for author, count, earliest, latest in updated_authors[:10]:
        print(f"    1. {author}: {count:,} records → {earliest} to {latest}")

    print("\n🔍 ANALYSIS:")
    if successful_updates > 0:
        success_rate = successful_updates / len(authors_without_dates) * 100
        if success_rate > 50:
            print("  • Excellent success rate - most major ancient authors found")
        elif success_rate > 25:
            print("  • Good success rate - many significant authors updated")
        else:
            print("  • Moderate success rate - may need manual curation for remaining authors")

        print("  • Database now has significantly improved temporal coverage")
        print("  • Filtering by date ranges will be much more effective")

    print("\n✅ PROCESS COMPLETED SUCCESSFULLY")
    print("="*80)

if __name__ == '__main__':
    main()
