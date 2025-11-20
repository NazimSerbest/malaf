#!/usr/bin/env python3
"""
Generate the final two CSVs as requested:
1. Updated unique author dates (authors with dates found)
2. Still-undated unique authors (authors without dates)
"""

import pandas as pd

def generate_final_csvs():
    """Generate the two final CSVs"""

    print("📄 GENERATING FINAL CSVS")
    print("=" * 40)

    # Load the comprehensive review-ready CSV
    try:
        df = pd.read_csv('author_dates_review_ready.csv')
        print(f"✅ Loaded comprehensive results: {len(df)} authors")
    except FileNotFoundError:
        print("❌ Comprehensive results file not found")
        return

    # Split into two DataFrames
    authors_with_dates = df[df['status'] == 'found_dates'].copy()
    authors_without_dates = df[df['status'] == 'no_dates'].copy()

    # CSV 1: Updated unique author dates
    updated_authors_df = authors_with_dates[['author', 'earliest_year', 'latest_year', 'source']].copy()
    updated_authors_df.columns = ['Author', 'Earliest_Year', 'Latest_Year', 'Source']
    updated_authors_df.to_csv('updated_unique_author_dates.csv', index=False)

    # CSV 2: Still-undated unique authors
    undated_authors_df = authors_without_dates[['author']].copy()
    undated_authors_df.columns = ['Author']
    undated_authors_df.to_csv('still_undated_unique_authors.csv', index=False)

    print("\n📊 RESULTS:")
    print(f"Authors with dates: {len(updated_authors_df)}")
    print(f"Authors without dates: {len(undated_authors_df)}")
    print(f"Total: {len(updated_authors_df) + len(undated_authors_df)}")

    print("\n📁 FILES GENERATED:")
    print("• updated_unique_author_dates.csv - Authors with dates found")
    print("• still_undated_unique_authors.csv - Authors still needing dates")

    print("\n🎯 SAMPLE UPDATED AUTHORS:")
    print(updated_authors_df.head(10).to_string(index=False))

    print("\n🎯 SAMPLE UNDATED AUTHORS:")
    print(undated_authors_df.head(10).to_string(index=False))

    print("\n✅ FINAL CSVS GENERATED!")
    print("Ready for database import of updated authors.")
    print("Still-undated authors ready for additional research.")

if __name__ == '__main__':
    generate_final_csvs()
