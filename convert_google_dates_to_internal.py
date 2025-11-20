#!/usr/bin/env python3
"""
Convert Google Search date results to internal date format for import
"""

import pandas as pd
import re
from typing import Tuple, Optional

def parse_bc_ad_date(date_str: str) -> Optional[int]:
    """Parse BC/AD date string to internal numeric format"""
    if not date_str or pd.isna(date_str):
        return None

    date_str = str(date_str).strip()

    # Extract number and BC/AD
    match = re.match(r'(\d+)\s*(BC|AD)', date_str.upper())
    if not match:
        return None

    year = int(match.group(1))
    era = match.group(2)

    if era == 'BC':
        return -year
    else:  # AD
        return year

def convert_bc_ad_to_internal_dates(earliest_str: str, latest_str: str) -> Tuple[Optional[str], Optional[str]]:
    """Convert BC/AD date strings to internal ISO and numeric format"""
    earliest_year = parse_bc_ad_date(earliest_str)
    latest_year = parse_bc_ad_date(latest_str)

    # Use the same conversion logic as the main system
    if earliest_year and latest_year:
        # Both dates available - use exact dates
        earliest_iso = f"{abs(earliest_year):04d}-01-01T00:00:00Z" if earliest_year < 0 else f"{earliest_year:04d}-01-01T00:00:00Z"
        earliest_num = int(f"{abs(earliest_year):04d}01010000") if earliest_year < 0 else int(f"{earliest_year:04d}01010000")

        latest_iso = f"{abs(latest_year):04d}-12-31T23:59:59Z" if latest_year < 0 else f"{latest_year:04d}-12-31T23:59:59Z"
        latest_num = int(f"{abs(latest_year):04d}12312359") if latest_year < 0 else int(f"{latest_year:04d}12312359")

    elif earliest_year:
        # Only earliest date - estimate latest
        latest_year = earliest_year + 50  # Rough estimate of lifespan
        earliest_iso = f"{abs(earliest_year):04d}-01-01T00:00:00Z" if earliest_year < 0 else f"{earliest_year:04d}-01-01T00:00:00Z"
        earliest_num = int(f"{abs(earliest_year):04d}01010000") if earliest_year < 0 else int(f"{earliest_year:04d}01010000")

        latest_iso = f"{abs(latest_year):04d}-12-31T23:59:59Z" if latest_year < 0 else f"{latest_year:04d}-12-31T23:59:59Z"
        latest_num = int(f"{abs(latest_year):04d}12312359") if latest_year < 0 else int(f"{latest_year:04d}12312359")

    elif latest_year:
        # Only latest date - estimate earliest
        earliest_year = latest_year - 50  # Rough estimate of lifespan
        earliest_iso = f"{abs(earliest_year):04d}-01-01T00:00:00Z" if earliest_year < 0 else f"{earliest_year:04d}-01-01T00:00:00Z"
        earliest_num = int(f"{abs(earliest_year):04d}01010000") if earliest_year < 0 else int(f"{earliest_year:04d}01010000")

        latest_iso = f"{abs(latest_year):04d}-12-31T23:59:59Z" if latest_year < 0 else f"{latest_year:04d}-12-31T23:59:59Z"
        latest_num = int(f"{abs(latest_year):04d}12312359") if latest_year < 0 else int(f"{latest_year:04d}12312359")

    else:
        return None, None, None, None

    return earliest_iso, str(earliest_num), latest_iso, str(latest_num)

def main():
    """Convert comprehensive search results to internal format"""
    input_file = "author_dates_review_ready.csv"  # Use the final review-ready CSV
    output_file = "author_dates_internal_format.csv"

    try:
        # Read Google search results
        df = pd.read_csv(input_file)
        print(f"Loaded {len(df)} authors from {input_file}")

        # Convert dates
        results = []
        for _, row in df.iterrows():
            author = row['author']
            status = row.get('status', '')
            earliest_str = row.get('earliest_year', '')
            latest_str = row.get('latest_year', '')

            # Only process authors with dates
            if status == 'found_dates' and earliest_str and latest_str:
                earliest_iso, earliest_num, latest_iso, latest_num = convert_bc_ad_to_internal_dates(
                    earliest_str, latest_str
                )

                results.append({
                    'author': author,
                    'date_earliest_iso': earliest_iso or '',
                    'date_earliest_num': earliest_num or '',
                    'date_latest_iso': latest_iso or '',
                    'date_latest_num': latest_num or '',
                    'status': 'found_dates'
                })
            else:
                # Authors without dates
                results.append({
                    'author': author,
                    'date_earliest_iso': '',
                    'date_earliest_num': '',
                    'date_latest_iso': '',
                    'date_latest_num': '',
                    'status': 'no_dates'
            })

        # Save results
        results_df = pd.DataFrame(results)
        results_df.to_csv(output_file, index=False)

        print(f"Converted {len(results)} authors to internal format")
        print(f"Saved to {output_file}")

        # Show sample
        print("\nSample of converted results:")
        print(results_df.head().to_markdown(index=False))

        # Summary
        found_dates = len([r for r in results if r['status'] == 'found_dates'])
        print(f"\nSummary:")
        print(f"Authors with dates: {found_dates}")
        print(f"Authors without dates: {len(results) - found_dates}")

    except FileNotFoundError:
        print(f"Error: Input file '{input_file}' not found.")
        print("Make sure you've run the Google search script first.")
    except Exception as e:
        print(f"Error processing file: {e}")

if __name__ == '__main__':
    main()
