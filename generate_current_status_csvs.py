#!/usr/bin/env python3
"""
Generate current status CSVs by querying the database directly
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
from django.db.models import Count

def generate_current_status_csvs():
    """Generate CSVs based on current database state"""

    print("📄 GENERATING CURRENT STATUS CSVS FROM DATABASE")
    print("=" * 50)

    # Query unique authors and their date status
    authors_data = []
    total_authors = 0

    # Get all unique authors with their record counts
    authors_query = PS.objects.values('author').annotate(
        record_count=Count('id')
    ).order_by('author')

    for author_info in authors_query:
        author = author_info['author']
        record_count = author_info['record_count']

        # Check if this author has any dates in the database
        has_dates = PS.objects.filter(author=author, date_earliest_iso__isnull=False).exists()

        total_authors += 1

        authors_data.append({
            'author': author,
            'record_count': record_count,
            'has_dates': has_dates,
            'status': 'found_dates' if has_dates else 'no_dates'
        })

    print(f"✅ Queried {total_authors} unique authors from database")

    # Split into two lists
    authors_with_dates = [a for a in authors_data if a['has_dates']]
    authors_without_dates = [a for a in authors_data if not a['has_dates']]

    # Get actual date ranges for authors with dates
    authors_with_dates_detailed = []
    for author_info in authors_with_dates:
        author = author_info['author']

        # Get the actual date ranges from database
        ps_records = PS.objects.filter(author=author).exclude(date_earliest_iso__isnull=True)

        if ps_records.exists():
            # Use the first record's dates (they should all be the same for an author)
            record = ps_records.first()
            earliest_year = None
            latest_year = None

            if record.date_earliest_iso:
                try:
                    # Extract year from ISO format
                    year_str = record.date_earliest_iso[:4]
                    year_val = int(year_str)
                    if year_val < 0:  # BC dates
                        earliest_year = f"{abs(year_val)} BC"
                    else:
                        earliest_year = f"{year_val} AD"
                except:
                    earliest_year = "Unknown"

            if record.date_latest_iso:
                try:
                    year_str = record.date_latest_iso[:4]
                    year_val = int(year_str)
                    if year_val < 0:  # BC dates
                        latest_year = f"{abs(year_val)} BC"
                    else:
                        latest_year = f"{year_val} AD"
                except:
                    latest_year = "Unknown"

            authors_with_dates_detailed.append({
                'Author': author,
                'Earliest_Year': earliest_year or '',
                'Latest_Year': latest_year or '',
                'Source': 'database',
                'Record_Count': author_info['record_count']
            })

    print(f"\n📊 CURRENT DATABASE STATUS:")
    print(f"Total unique authors: {total_authors}")
    print(f"Authors with dates: {len(authors_with_dates_detailed)}")
    print(f"Authors without dates: {len(authors_without_dates)}")
    coverage_pct = (len(authors_with_dates_detailed) / total_authors) * 100
    print(f"Coverage: {coverage_pct:.1f}%")
    # CSV 1: Updated unique author dates
    with open('updated_unique_author_dates_current.csv', 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['Author', 'Earliest_Year', 'Latest_Year', 'Source', 'Record_Count']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(authors_with_dates_detailed)

    # CSV 2: Still-undated unique authors
    with open('still_undated_unique_authors_current.csv', 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['Author', 'Record_Count']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for author_info in authors_without_dates:
            writer.writerow({
                'Author': author_info['author'],
                'Record_Count': author_info['record_count']
            })

    print("\n📁 FILES GENERATED:")
    print("• updated_unique_author_dates_current.csv - Current authors with dates")
    print("• still_undated_unique_authors_current.csv - Current authors still needing dates")

    print("\n🎯 SAMPLE UPDATED AUTHORS:")
    print(f"{'Author':<35} {'Earliest':<10} {'Latest':<10} {'Records':<8}")
    print("-" * 70)
    for author in authors_with_dates_detailed[:10]:
        print(f"{author['Author']:<35} {author['Earliest_Year']:<10} {author['Latest_Year']:<10} {author['Record_Count']:<8}")

    print("\n🎯 SAMPLE UNDATED AUTHORS:")
    print(f"{'Author':<35} {'Records':<8}")
    print("-" * 45)
    for author in authors_without_dates[:10]:
        print(f"{author['author']:<35} {author['record_count']:<8}")

    print("\n✅ CURRENT STATUS CSVS GENERATED!")
    print("These files reflect the actual current database state.")
if __name__ == '__main__':
    generate_current_status_csvs()
