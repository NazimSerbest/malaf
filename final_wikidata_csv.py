#!/usr/bin/env python3
"""
Final version: Generate Wikidata CSV for top authors by record count
"""

import os
import sys
import csv
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from core.models import PS
from collections import defaultdict
from wikidata_author_dates import process_author_dates

def main():
    print("🎯 FINAL WIKIDATA CSV GENERATION")
    print("Processing top authors by record count...")

    # Get authors without dates, but limit to top 100 by record count
    print("Scanning PS records...")
    authors_with_dates = set()
    authors_total = defaultdict(int)

    # Use a reasonable sample to avoid performance issues
    sample_size = 50000  # Check first 50k records
    print(f"Sampling first {sample_size} PS records...")

    for ps in PS.objects.all()[:sample_size]:
        if '|' in ps.name:
            author = ps.name.split('|')[0].strip()
        else:
            author = ps.name.strip()

        authors_total[author] += 1
        if ps.century_earliest or ps.century_latest:
            authors_with_dates.add(author)

    authors_without_dates = [(author, count) for author, count in authors_total.items()
                            if author not in authors_with_dates]

    # Sort by record count and take top 100
    authors_without_dates.sort(key=lambda x: x[1], reverse=True)
    top_authors = authors_without_dates[:100]  # Top 100 by record count

    print(f"Found {len(authors_without_dates)} authors without dates in sample")
    print(f"Processing top {len(top_authors)} authors by record count")

    # Show top 10
    print("\n🏆 TOP 10 AUTHORS TO PROCESS:")
    for i, (author, count) in enumerate(top_authors[:10]):
        print(f"  {i+1:2d}. {author}: {count:,} records")

    # Generate CSV
    csv_filename = 'final_wikidata_dates.csv'
    print(f"\n📄 Generating CSV: {csv_filename}")

    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['author', 'record_count', 'earliest_century', 'latest_century',
                     'wikidata_qid', 'wikidata_label', 'birth_date', 'death_date']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        successful_queries = 0
        total_processed = 0

        for i, (author, record_count) in enumerate(top_authors):
            print(f"\n[{i+1:2d}/100] {author} ({record_count:,} records)")

            try:
                import time
                start_time = time.time()
                result = process_author_dates(author)
                query_time = time.time() - start_time

                if result and result.get('earliest_century'):
                    successful_queries += 1
                    status = "✅"
                    print(f"  {status} Found dates: {result['earliest_century']} to {result['latest_century']} ({query_time:.1f}s)")
                else:
                    status = "❌"
                    print(f"  {status} No dates found ({query_time:.1f}s)")

            except Exception as e:
                print(f"  ❌ Error: {str(e)[:100]}...")
                result = None

            row = {
                'author': author,
                'record_count': record_count,
                'earliest_century': result.get('earliest_century') if result else None,
                'latest_century': result.get('latest_century') if result else None,
                'wikidata_qid': result.get('qid') if result else None,
                'wikidata_label': result.get('wikidata_label') if result else None,
                'birth_date': result.get('birth_date') if result else None,
                'death_date': result.get('death_date') if result else None,
            }

            writer.writerow(row)
            csvfile.flush()  # Flush after each write

            total_processed += 1

            # Progress update every 10 authors
            if (i + 1) % 10 == 0:
                success_rate = (successful_queries / (i + 1)) * 100
                print(f"  📊 Progress: {i+1}/100 authors processed, {successful_queries} successful ({success_rate:.1f}% success rate)")

            # Rate limiting
            import time
            time.sleep(1)

    # Final summary
    success_rate = (successful_queries / len(top_authors)) * 100
    print("\n🎉 CSV GENERATION COMPLETE!")
    print("=" * 50)
    print(f"  Authors processed: {len(top_authors)}")
    print(f"  Successful queries: {successful_queries}")
    print(f"  Success rate: {success_rate:.1f}%")
    print(f"  CSV file: {csv_filename}")

    # Show successful results
    print("\n✅ AUTHORS WITH DATES FOUND:")
    successful_authors = []
    with open(csv_filename, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if row['earliest_century']:
                successful_authors.append(row)

    successful_authors.sort(key=lambda x: int(x['record_count']), reverse=True)

    for i, author in enumerate(successful_authors[:15]):  # Top 15
        print(f"  {i+1:2d}. {author['author']}: {author['record_count']} records → {author['earliest_century']} to {author['latest_century']}")

    if len(successful_authors) > 15:
        print(f"  ... and {len(successful_authors) - 15} more authors")

    print("\n💡 NEXT STEPS:")
    print(f"  1. Review the CSV file: {csv_filename}")
    print("  2. Run: python csv_to_database.py to update the database")
    print("  3. Check the final report for updated statistics")

if __name__ == '__main__':
    main()
