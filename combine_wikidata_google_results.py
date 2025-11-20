#!/usr/bin/env python3
"""
Combine Wikidata and Google search results into a comprehensive CSV
"""

import pandas as pd
import csv

def combine_results():
    """Combine Wikidata and Google search results"""

    print("🔄 COMBINING WIKIDATA + GOOGLE SEARCH RESULTS")
    print("=" * 60)

    # Load Wikidata results
    try:
        wikidata_df = pd.read_csv('complete_author_dates_final.csv')
        print(f"✅ Loaded Wikidata results: {len(wikidata_df)} authors")
    except FileNotFoundError:
        print("❌ Wikidata results file not found")
        return

    # Load Google search results
    try:
        google_df = pd.read_csv('comprehensive_google_search_results.csv')
        print(f"✅ Loaded Google results: {len(google_df)} authors")
    except FileNotFoundError:
        print("❌ Google results file not found")
        return

    # Create comprehensive results
    comprehensive_results = []

    # Track which authors have dates from either source
    wikidata_dated = set()
    google_dated = set()

    # Process Wikidata results
    for _, row in wikidata_df.iterrows():
        author = row['author']
        status = row['status']

        if status == 'found_dates':
            wikidata_dated.add(author)

        # Start with Wikidata data
        result = {
            'author': author,
            'wikidata_earliest_iso': row.get('date_earliest_iso', ''),
            'wikidata_earliest_num': row.get('date_earliest_num', ''),
            'wikidata_latest_iso': row.get('date_latest_iso', ''),
            'wikidata_latest_num': row.get('date_latest_num', ''),
            'wikidata_status': status,
            'google_earliest_year': '',
            'google_latest_year': '',
            'google_status': 'no_dates',
            'final_earliest_year': '',
            'final_latest_year': '',
            'final_status': 'no_dates',
            'source': 'none'
        }
        comprehensive_results.append(result)

    # Add Google results with more precise matching
    google_dict = {}
    for _, row in google_df.iterrows():
        author = row['author']
        earliest = str(row['Earliest Year']).strip()
        latest = str(row['Latest Year']).strip()

        if earliest and earliest != 'nan' and earliest != '':
            google_dict[author] = {
                'earliest': earliest,
                'latest': latest
            }

    # Merge results with precise matching to avoid incorrect assignments
    for result in comprehensive_results:
        author = result['author']

        # Check if Google has dates for this author
        google_dates = None

        # Only use exact matches to avoid incorrect assignments
        if author in google_dict:
            google_dates = google_dict[author]
            google_dated.add(author)
        # Allow specific known aliases but avoid problematic matches
        elif author == "Homerus Latinus" and "Homerus Epic. Homer" in google_dict:
            # Explicitly skip - these are different authors
            pass
        elif author == "Quintus Tullius Cicero" and "Marcus Tullius Cicero Cicero Tully" in google_dict:
            # Explicitly skip - different Ciceros
            pass
        elif author == "[Homerus] Epic." and "Homerus Epic. Homer" in google_dict:
            # This is the same as Homerus Epic. Homer
            google_dates = google_dict["Homerus Epic. Homer"]
            google_dated.add(author)

        if google_dates:
            result['google_earliest_year'] = google_dates['earliest']
            result['google_latest_year'] = google_dates['latest']
            result['google_status'] = 'found_dates'

    # Manual date overrides from user
    manual_overrides = {
        'Phaedrus': {'earliest': '15 BC', 'latest': '50 AD', 'source': 'manual'},
        'Sextus Pompeius Festus': {'earliest': '150 AD', 'latest': '250 AD', 'source': 'manual'},
        'Albinovanus Pedo': {'earliest': '50 BC', 'latest': '50 AD', 'source': 'manual'},
        'Alfius Avitus': {'earliest': '50 BC', 'latest': '50 AD', 'source': 'manual'},
        'Aufidius Bassus': {'earliest': '1 AD', 'latest': '100 AD', 'source': 'manual'},
        'Aulus Cremutius Cordus': {'earliest': '21 BC', 'latest': '25 AD', 'source': 'manual'},
        'Bruttedius Niger': {'earliest': '1 AD', 'latest': '100 AD', 'source': 'manual'},
        'Gaius Asinius Gallus': {'earliest': '38 BC', 'latest': '33 AD', 'source': 'manual'},
        'Gaius Clodius Licinus': {'earliest': '50 BC', 'latest': '50 AD', 'source': 'manual'},
        'Gaius Licinius Mucianus': {'earliest': '1 AD', 'latest': '100 AD', 'source': 'manual'},
        'Lucius Arruntius': {'earliest': '27 BC', 'latest': '37 AD', 'source': 'manual'},
        'Marcus Antistius Labeo': {'earliest': '50 BC', 'latest': '10 AD', 'source': 'manual'},
        'Marcus Verrius Flaccus': {'earliest': '55 BC', 'latest': '20 AD', 'source': 'manual'},
        'Marullus': {'earliest': '100 AD', 'latest': '200 AD', 'source': 'manual'},
        'Publius Pomponius Secundus': {'earliest': '1 AD', 'latest': '100 AD', 'source': 'manual'},
        'Publius Rutilius Lupus': {'earliest': '50 BC', 'latest': '50 AD', 'source': 'manual'},
        'Quintus Asconius Pedianus': {'earliest': '9 BC', 'latest': '76 AD', 'source': 'manual'},
        'Quintus Tullius Cicero': {'earliest': '102 BC', 'latest': '43 BC', 'source': 'manual'},
        'Severus Soph.': {'earliest': '300 AD', 'latest': '600 AD', 'source': 'manual'},
        'Sextus Pomponius': {'earliest': '100 AD', 'latest': '200 AD', 'source': 'manual'},
        'Strabo Geogr.': {'earliest': '64 BC', 'latest': '24 AD', 'source': 'manual'},
    }

    # Determine final results (prefer Google for famous authors, Wikidata for others, manual overrides take precedence)
    for result in comprehensive_results:
        author = result['author']

        # Check for manual overrides first
        if author in manual_overrides:
            override = manual_overrides[author]
            result['final_earliest_year'] = override['earliest']
            result['final_latest_year'] = override['latest']
            result['final_status'] = 'found_dates'
            result['source'] = override['source']
            continue

        # If Google has dates, use them (they're usually more accurate for famous authors)
        if result['google_status'] == 'found_dates':
            result['final_earliest_year'] = result['google_earliest_year']
            result['final_latest_year'] = result['google_latest_year']
            result['final_status'] = 'found_dates'
            result['source'] = 'google'

        # Otherwise use Wikidata if available
        elif result['wikidata_status'] == 'found_dates':
            # Convert Wikidata ISO dates to BC/AD format for consistency
            result['final_earliest_year'] = iso_to_bc_ad(result['wikidata_earliest_iso'])
            result['final_latest_year'] = iso_to_bc_ad(result['wikidata_latest_iso'])
            result['final_status'] = 'found_dates'
            result['source'] = 'wikidata'

        else:
            result['final_status'] = 'no_dates'
            result['source'] = 'none'

    # Create final DataFrame
    final_df = pd.DataFrame(comprehensive_results)

    # Save comprehensive results
    final_df.to_csv('comprehensive_author_dates_final.csv', index=False)

    # Create simplified review CSV
    review_df = final_df[[
        'author',
        'final_earliest_year',
        'final_latest_year',
        'final_status',
        'source'
    ]].copy()

    review_df.columns = ['author', 'earliest_year', 'latest_year', 'status', 'source']
    review_df.to_csv('author_dates_review_ready.csv', index=False)

    # Statistics
    total_authors = len(final_df)
    wikidata_only = len([r for r in comprehensive_results if r['source'] == 'wikidata'])
    google_only = len([r for r in comprehensive_results if r['source'] == 'google'])
    both_sources = len([r for r in comprehensive_results
                       if r['wikidata_status'] == 'found_dates' and r['google_status'] == 'found_dates'])
    no_dates = len([r for r in comprehensive_results if r['final_status'] == 'no_dates'])

    print("\n📊 COMPREHENSIVE RESULTS SUMMARY:")
    print(f"Total authors: {total_authors}")
    print(f"Authors with dates: {total_authors - no_dates} ({(total_authors - no_dates)/total_authors*100:.1f}%)")
    print(f"  - From Wikidata only: {wikidata_only}")
    print(f"  - From Google only: {google_only}")
    print(f"  - From both sources: {both_sources}")
    print(f"Authors without dates: {no_dates}")
    print()

    print("📁 FILES CREATED:")
    print("• comprehensive_author_dates_final.csv - Full technical details")
    print("• author_dates_review_ready.csv - Simplified for review")
    print()

    print("🎯 REVIEW FILES READY!")
    print("Please review 'author_dates_review_ready.csv' before database import.")

def iso_to_bc_ad(iso_date):
    """Convert ISO date to BC/AD format for display"""
    if not iso_date or pd.isna(iso_date):
        return ''

    try:
        # Extract year from ISO format like "0300-01-01T00:00:00Z"
        year_str = iso_date[:4]
        year = int(year_str)

        if year < 0:
            return f"{abs(year)} BC"
        else:
            return f"{year} AD"
    except:
        return str(iso_date)

if __name__ == '__main__':
    combine_results()
