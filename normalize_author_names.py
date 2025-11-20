#!/usr/bin/env python3
"""
Normalize author names and copy dates from canonical forms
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
from django.db import connection

def normalize_author_name(author_name):
    """Normalize author names to canonical forms"""
    # Remove extra identifiers and variations
    name = author_name.strip()

    # Handle specific cases
    normalizations = {
        # Cicero variations
        'Marcus Tullius Cicero Cicero Tully': 'Marcus Tullius Cicero',
        'M. Tullius Cicero': 'Marcus Tullius Cicero',
        'Cicero': 'Marcus Tullius Cicero',

        # Livy variations
        'Titus Livius Livy': 'Titus Livius',

        # Pliny variations
        'Gaius Plinius Secundus Pliny': 'Gaius Plinius Secundus',
        'C. Plinius Caecilius Secundus Pliny': 'Gaius Plinius Caecilius Secundus',

        # Caesar variations
        'Gaius Iulius Caesar Caesar': 'Gaius Iulius Caesar',

        # Other common variations
        'Decimus Iunius Iuvenalis Juvenal': 'Decimus Iunius Iuvenalis',
        'Claudius Caesar Germanicus': 'Gaius Suetonius Tranquillus',
    }

    return normalizations.get(name, name)

def is_truly_dateless(author_name):
    """Check if an author is truly dateless (commentaries, anonymi, etc.)"""
    truly_dateless_keywords = [
        'scholia', 'scholiis', 'scholion', 'scholiast',
        'anonym', 'anonymous', 'anonymi',
        'antholog', 'florileg',
        'commentaria', 'commentarii', 'commentary',
        'excerpta', 'excerpts',
        'fragmenta', 'fragments',
        'lemmata', 'lemmatis',
        'paraphras', 'paraphrase',
        'glossae', 'glosses',
        'marginalia',
        'adnotatio', 'adnotationes',
        'notae', 'notes',
        'hypotheseis', 'hypothesis',
        'argumenta', 'arguments',
        'prolegomena',
        'testimonia',
        'indices', 'index',
        'catalogus', 'catalogue',
        'conspectus',
        'epitome', 'epitomes',
        'compendium',
        'breviarium',
        'pandecta', 'pandects',
        'florilegium',
        'analecta',
        'miscellanea',
        'vetera fragmenta',
        'spuria',
        'dubia',
        'incerta',
        'inedita',
        'selecta',
        'varia',
        'alia',
        'reliqua',
        'cetera'
    ]

    name_lower = author_name.lower()
    return any(keyword in name_lower for keyword in truly_dateless_keywords)

def main():
    print("🔄 NORMALIZING AUTHOR NAMES AND COPYING DATES")

    # Get all authors and their current date status
    authors_with_dates = {}  # canonical_name -> (earliest, latest)
    authors_without_dates = set()

    print("Scanning all authors...")
    total_records = PS.objects.count()
    processed = 0

    for ps in PS.objects.all():
        processed += 1
        if processed % 50000 == 0:
            print(f"  Processed {processed}/{total_records} records...")

        if '|' in ps.name:
            author = ps.name.split('|')[0].strip()
        else:
            author = ps.name.strip()

        # Skip truly dateless authors
        if is_truly_dateless(author):
            continue

        # Normalize the name
        canonical_name = normalize_author_name(author)

        # Track dates for canonical names
        if ps.century_earliest and ps.century_latest:
            if canonical_name not in authors_with_dates:
                authors_with_dates[canonical_name] = (ps.century_earliest, ps.century_latest)
        else:
            authors_without_dates.add(canonical_name)

    print("\n📊 ANALYSIS COMPLETE:")
    print(f"  Authors with dates (canonical): {len(authors_with_dates)}")
    print(f"  Authors without dates (after normalization): {len(authors_without_dates)}")

    # Find authors who can be dated via normalization
    datable_authors = []
    for canonical_name in authors_without_dates:
        # Check if this canonical name has dates
        if canonical_name in authors_with_dates:
            dates = authors_with_dates[canonical_name]
            datable_authors.append((canonical_name, dates))

    print(f"  Authors that can be dated via normalization: {len(datable_authors)}")

    if not datable_authors:
        print("No authors found that can be dated via normalization.")
        return

    # Update the database with raw SQL
    print("\n🗄️ UPDATING DATABASE...")
    total_records_updated = 0

    with connection.cursor() as cursor:
        for canonical_name, (earliest, latest) in datable_authors:
            print(f"Updating {canonical_name}: {earliest} to {latest}")

            # DEPRECATED: Legacy century fields - will be removed in future version
            import warnings
            warnings.warn(
                "Populating legacy century fields in normalize_author_names.py. "
                "These will be removed in a future version.",
                DeprecationWarning,
                stacklevel=2
            )

            # Calculate new date fields from centuries
            from core.utils.date_utils import get_ps_date_range_info

            # Create a mock PS record to get the date conversion
            class MockPS:
                def __init__(self, century_earliest, century_latest):
                    self.century_earliest = century_earliest
                    self.century_latest = century_latest

            mock_record = MockPS(earliest, latest)
            earliest_iso, earliest_num, latest_iso, latest_num, _ = get_ps_date_range_info(mock_record)

            # Update all records for this canonical author - PRIORITY: new fields, LEGACY: old fields for compatibility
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
                earliest, latest, canonical_name
            ])
            updated = cursor.rowcount
            total_records_updated += updated

            print(f"  ✓ Updated {updated} records")

    # Clear caches
    print("\n🧹 Clearing caches...")
    try:
        from django.core.cache import cache
        cache.clear()
        print("✓ Caches cleared")
    except Exception as e:
        print(f"Warning: Could not clear caches: {e}")

    print("\n📊 NORMALIZATION COMPLETE:")
    print(f"  Authors updated: {len(datable_authors)}")
    print(f"  Total PS records updated: {total_records_updated}")
    print(f"  Average records per author: {total_records_updated/len(datable_authors):.1f}" if datable_authors else "  Average records per author: N/A")

    # Show examples
    print("\n✅ UPDATED AUTHORS:")
    for canonical_name, (earliest, latest) in datable_authors[:10]:
        print(f"  • {canonical_name}: {earliest} to {latest}")

if __name__ == '__main__':
    main()
