"""
Management command to extract unique date values from core_ps.date and compute sort_date_year values.
Creates a CSV file with date and sort_date_year columns for review before database import.
"""
import csv
from django.core.management.base import BaseCommand
from django.db import connection
from core.models import PS
import re


class Command(BaseCommand):
    help = 'Extract unique date values from core_ps.date and compute sort_date_year values'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-file',
            type=str,
            default='date_sort_values.csv',
            help='Output CSV file path (default: date_sort_values.csv)'
        )

    def handle(self, *args, **options):
        output_file = options['output_file']
        
        self.stdout.write('Extracting unique date values from core_ps...')
        
        # Get unique date values from the database
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT date 
                FROM core_ps 
                WHERE date IS NOT NULL AND date != ''
                ORDER BY date
            """)
            unique_dates = [row[0] for row in cursor.fetchall()]
        
        self.stdout.write(f'Found {len(unique_dates)} unique date values')
        
        # Process each date and compute sort_date_year
        processed_dates = []
        for date_str in unique_dates:
            sort_year, is_empty = self.parse_date_for_sorting(date_str)
            processed_dates.append({
                'date': date_str,
                'sort_date_year': sort_year,
                'is_empty': is_empty
            })
        
        # Sort by sort_date_year for better review
        processed_dates.sort(key=lambda x: x['sort_date_year'])
        
        # Write to CSV
        self.stdout.write(f'Writing results to {output_file}...')
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['date', 'sort_date_year', 'is_empty']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(processed_dates)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {output_file} with {len(processed_dates)} date entries')
        )
        
        # Show some examples
        self.stdout.write('\nFirst 10 entries:')
        for i, entry in enumerate(processed_dates[:10]):
            self.stdout.write(f"  {entry['date']} -> {entry['sort_date_year']} (empty: {entry['is_empty']})")
        
        if len(processed_dates) > 10:
            self.stdout.write(f'\n... and {len(processed_dates) - 10} more entries')

    def parse_date_for_sorting(self, date_str):
        """
        Parse date string for sorting purposes using the same logic as PS.parse_date_for_sorting.
        Returns a tuple (year, is_empty) where year is the earliest year found,
        and is_empty indicates if the date field was empty.
        Empty dates should come last, so they get a very high year value.
        
        Handles complex formats like:
        - "(c. 6-5 B.C.)" -> (-6, False)
        - "(c. 1. B.C.-1 A.D.)" -> (-1, False) 
        - "6 B.C." -> (-6, False)
        - "5-4 B.C." -> (-5, False)
        - "A.D. 1" -> (1, False)
        - "A.D. 1-2" -> (1, False)
        """
        if not date_str or not date_str.strip():
            return (9999, True)  # Empty dates come last
        
        date_str = date_str.strip()
        
        # Use the same parsing logic as the smart Date Range feature
        min_year, max_year = self._parse_date_range(date_str)
        
        if min_year is None and max_year is None:
            return (9999, True)  # Unparseable dates come last
        
        # Use the earliest year for sorting
        return (min_year, False)
    
    def _parse_date_range(self, date_str):
        """
        Parse a date string and return (min_value, max_value) for chronological comparison.
        Returns (None, None) if parsing fails.
        
        Examples:
        "6 B.C." -> (-6, -6)
        "5-4 B.C." -> (-5, -4) 
        "A.D. 1" -> (1, 1)
        "A.D. 1-2" -> (1, 2)
        """
        if not date_str:
            return None, None
        
        # Remove parentheses and "c." prefix
        clean_date = re.sub(r'^\(c\.\s*', '', date_str)
        clean_date = re.sub(r'\)$', '', clean_date)
        clean_date = clean_date.strip()
        
        # Handle BC dates
        if 'B.C.' in clean_date:
            # Look for patterns like "6 B.C." or "5-4 B.C."
            bc_match = re.search(r'(\d+)(?:-(\d+))?\s*B\.C\.', clean_date)
            if bc_match:
                start_num = int(bc_match.group(1))
                end_num = int(bc_match.group(2)) if bc_match.group(2) else start_num
                # BC dates are negative, and higher numbers are earlier
                return (-start_num, -end_num)
        
        # Handle AD dates
        elif 'A.D.' in clean_date:
            # Look for patterns like "A.D. 1" or "A.D. 1-2"
            ad_match = re.search(r'A\.D\.\s*(\d+)(?:-(\d+))?', clean_date)
            if ad_match:
                start_num = int(ad_match.group(1))
                end_num = int(ad_match.group(2)) if ad_match.group(2) else start_num
                return (start_num, end_num)
        
        # Handle cross-era dates like "1. B.C.-1 A.D."
        cross_era_match = re.search(r'(\d+)\.?\s*B\.C\.\s*-\s*(\d+)\s*A\.D\.', clean_date)
        if cross_era_match:
            bc_num = int(cross_era_match.group(1))
            ad_num = int(cross_era_match.group(2))
            return (-bc_num, ad_num)
        
        return None, None

