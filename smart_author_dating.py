#!/usr/bin/env python3
"""
Smart author dating: normalize names and copy dates from variants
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
    name = author_name.strip()

    # Common name variations
    normalizations = {
        # Cicero
        'Marcus Tullius Cicero Cicero Tully': 'Marcus Tullius Cicero',
        'M. Tullius Cicero': 'Marcus Tullius Cicero',

        # Livy
        'Titus Livius Livy': 'Titus Livius',

        # Pliny the Elder
        'Gaius Plinius Secundus Pliny': 'Gaius Plinius Secundus',

        # Pliny the Younger
        'C. Plinius Caecilius Secundus Pliny': 'Gaius Plinius Caecilius Secundus',

        # Caesar
        'Gaius Iulius Caesar Caesar': 'Gaius Iulius Caesar',

        # Juvenal
        'Decimus Iunius Iuvenalis Juvenal': 'Decimus Iunius Iuvenalis',

        # Suetonius
        'Gaius Suetonius Tranquillus Gramm. et Hist.': 'Gaius Suetonius Tranquillus',
        'Claudius Caesar Germanicus': 'Gaius Suetonius Tranquillus',
    }

    return normalizations.get(name, name)

def is_truly_dateless(author_name):
    """Check if an author is truly dateless"""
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
    print("🧠 SMART AUTHOR DATING VIA NAME NORMALIZATION")

    # Step 1: Find all authors and their date status
    print("Step 1: Analyzing author names and dates...")
    author_date_map = {}  # author_name -> (earliest, latest, has_dates)
    total_processed = 0

    for ps in PS.objects.all():
        if '|' in ps.name:
            author = ps.name.split('|')[0].strip()
        else:
            author = ps.name.strip()

        total_processed += 1
        if total_processed % 100000 == 0:
            print(f"  Processed {total_processed} records...")

        if author not in author_date_map:
            author_date_map[author] = [None, None, False]

        if ps.century_earliest and ps.century_latest:
            author_date_map[author] = [ps.century_earliest, ps.century_latest, True]

    print(f"Found {len(author_date_map)} unique author names")

    # Step 2: Apply normalization and find datable authors
    print("\nStep 2: Applying name normalization...")
    normalization_candidates = []

    for author, (earliest, latest, has_dates) in author_date_map.items():
        if is_truly_dateless(author):
            continue  # Skip truly dateless authors

        canonical_name = normalize_author_name(author)

        if canonical_name != author:
            # This author has a canonical form
            normalization_candidates.append((author, canonical_name))

    print(f"Found {len(normalization_candidates)} authors that can be normalized")

    # Step 3: Find authors that can be dated via normalization
    datable_authors = []

    for variant_name, canonical_name in normalization_candidates:
        # Check if the canonical name exists and has dates
        if canonical_name in author_date_map:
            canonical_dates = author_date_map[canonical_name]
            if canonical_dates[2]:  # has_dates is True
                # Check if the variant doesn't have dates
                variant_dates = author_date_map[variant_name]
                if not variant_dates[2]:  # variant doesn't have dates
                    datable_authors.append((variant_name, canonical_dates[0], canonical_dates[1]))

    print(f"Found {len(datable_authors)} authors that can be dated via normalization")

    if not datable_authors:
        print("No authors found that can be dated via normalization.")
        return

    # Show what will be updated
    print("\n📋 AUTHORS TO BE UPDATED:")
    for variant_name, earliest, latest in datable_authors:
        print(f"  • {variant_name} → {earliest} to {latest}")

    # Step 4: Update the database
    print("\n🗄️ UPDATING DATABASE...")
    total_records_updated = 0

    with connection.cursor() as cursor:
        for variant_name, earliest, latest in datable_authors:
            print(f"Updating records for: {variant_name}")

            # DEPRECATED: Legacy century fields - will be removed in future version
            import warnings
            warnings.warn(
                "Populating legacy century fields in smart_author_dating.py. "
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

            # Update all records for this variant author - PRIORITY: new fields, LEGACY: old fields for compatibility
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
                earliest, latest, variant_name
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

    # Show final status
    print("\n🎯 FINAL STATUS:")
    final_with_dates = PS.objects.exclude(century_earliest__isnull=True, century_latest__isnull=True).count()
    final_coverage = final_with_dates / PS.objects.count() * 100
    print(f"  Database coverage: {final_coverage:.1f}% (+{final_with_dates - 743435} records)")

if __name__ == '__main__':
    main()
