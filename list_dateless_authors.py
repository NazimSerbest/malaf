#!/usr/bin/env python3
"""
Generate a list of all authors without date information
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from core.models import PS
from collections import defaultdict

def main():
    print("📊 GENERATING LIST OF DATELESS AUTHORS")

    # Get all authors without dates
    authors_with_dates = set()
    authors_total = defaultdict(int)

    print("Scanning PS records...")
    for ps in PS.objects.all():
        if '|' in ps.name:
            author = ps.name.split('|')[0].strip()
        else:
            author = ps.name.strip()

        authors_total[author] += 1
        if ps.century_earliest or ps.century_latest:
            authors_with_dates.add(author)

    authors_without_dates = [(author, count) for author, count in authors_total.items()
                            if author not in authors_with_dates]

    # Sort by record count (highest first)
    authors_without_dates.sort(key=lambda x: x[1], reverse=True)

    print(f"Found {len(authors_without_dates)} authors without dates")

    # Write to text file
    output_file = 'dateless_authors.txt'

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("AUTHORS WITHOUT DATE INFORMATION\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Total dateless authors: {len(authors_without_dates)}\n")
        f.write(f"Total PS records affected: {sum(count for _, count in authors_without_dates)}\n\n")

        f.write("AUTHORS SORTED BY RECORD COUNT (highest first):\n")
        f.write("-" * 50 + "\n")

        for i, (author, count) in enumerate(authors_without_dates, 1):
            f.write("2d")
            f.write(f"{author}: {count:,} records\n")

    print(f"✅ List saved to: {output_file}")
    print(f"📊 Total dateless authors: {len(authors_without_dates)}")
    print(f"📄 Total records without dates: {sum(count for _, count in authors_without_dates):,}")

    # Show top 10 on console
    print("\n🏆 TOP 10 DATELESS AUTHORS BY RECORD COUNT:")
    for i, (author, count) in enumerate(authors_without_dates[:10], 1):
        print("2d")

if __name__ == '__main__':
    main()
