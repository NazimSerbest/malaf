"""
Management command to extract unique date values from core_ps.date and compute date_earliest and date_latest values.
Creates a CSV file with date, date_earliest, and date_latest columns for review before database import.
"""
import csv
from django.core.management.base import BaseCommand
from django.db import connection
from core.models import PS
import re


class Command(BaseCommand):
    help = 'Extract unique date values from core_ps.date and compute date_earliest and date_latest values'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-file',
            type=str,
            default='date_range_values.csv',
            help='Output CSV file path (default: date_range_values.csv)'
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
        
        # Process each date and compute date_earliest and date_latest
        processed_dates = []
        for date_str in unique_dates:
            earliest, latest = self.parse_date_range(date_str)
            processed_dates.append({
                'date': date_str,
                'date_earliest': earliest,
                'date_latest': latest
            })
        
        # Sort by earliest date for better review
        processed_dates.sort(key=lambda x: x['date_earliest'] if x['date_earliest'] is not None else 9999)
        
        # Write to CSV
        self.stdout.write(f'Writing results to {output_file}...')
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['date', 'date_earliest', 'date_latest']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(processed_dates)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {output_file} with {len(processed_dates)} date entries')
        )
        
        # Show some examples
        self.stdout.write('\nFirst 10 entries:')
        for i, entry in enumerate(processed_dates[:10]):
            self.stdout.write(f"  {entry['date']} -> earliest: {entry['date_earliest']}, latest: {entry['date_latest']}")
        
        if len(processed_dates) > 10:
            self.stdout.write(f'\n... and {len(processed_dates) - 10} more entries')

    def parse_date_range(self, date_str):
        """
        Parse a date string and return (earliest_year, latest_year) for chronological comparison.
        Returns (None, None) if parsing fails.
        
        Examples:
        "6 B.C." -> (-6, -6)
        "5-4 B.C." -> (-5, -4) 
        "A.D. 1" -> (1, 1)
        "A.D. 1-2" -> (1, 2)
        "(c. 1. B.C.-1 A.D.)" -> (-1, 1)
        """
        if not date_str:
            return None, None
        
        # Remove parentheses and "c." prefix
        clean_date = re.sub(r'^\(c\.\s*', '', date_str)
        clean_date = re.sub(r'\)$', '', clean_date)
        clean_date = clean_date.strip()
        
        # Handle cross-era dates FIRST (like "1 B.C.-A.D. 1" or "5 B.C./A.D. 10")
        # First try the dash format: "B.C.-A.D."
        cross_era_dash_match = re.search(r'(\d+)(\??)\.?\s*B\.C\.\s*-\s*A\.D\.\s*(\d+)(\??)', clean_date)
        if cross_era_dash_match:
            bc_num = int(cross_era_dash_match.group(1))
            bc_uncertain = cross_era_dash_match.group(2)
            ad_num = int(cross_era_dash_match.group(3))
            ad_uncertain = cross_era_dash_match.group(4)
            return (f"{-bc_num}{bc_uncertain}", f"{ad_num}{ad_uncertain}")
        
        # Then try the slash format: "B.C./A.D."
        cross_era_slash_match = re.search(r'(\d+)(\??)\.?\s*B\.C\.\s*/\s*A\.D\.\s*(\d+)(\??)', clean_date)
        if cross_era_slash_match:
            bc_num = int(cross_era_slash_match.group(1))
            bc_uncertain = cross_era_slash_match.group(2)
            ad_num = int(cross_era_slash_match.group(3))
            ad_uncertain = cross_era_slash_match.group(4)
            return (f"{-bc_num}{bc_uncertain}", f"{ad_num}{ad_uncertain}")
        
        # Handle BC dates (only if not cross-era)
        if 'B.C.' in clean_date:
            # Look for patterns like "6 B.C.", "5-4 B.C.", and capture optional trailing '?' after B.C.
            bc_match = re.search(r'(\d+)(\??)(?:-(\d+)(\??))?\s*B\.C\.(\??)', clean_date)
            if bc_match:
                start_num = int(bc_match.group(1))
                start_uncertain_num = bc_match.group(2)
                end_num = int(bc_match.group(3)) if bc_match.group(3) else start_num
                end_uncertain_num = bc_match.group(4) if bc_match.group(4) else start_uncertain_num
                trailing_bc_uncertain = bc_match.group(5)
                # If there's a trailing '?' after B.C., apply it to both bounds (range-level uncertainty)
                start_uncertain = start_uncertain_num or trailing_bc_uncertain
                end_uncertain = end_uncertain_num or trailing_bc_uncertain
                # BC dates are negative, and higher numbers are earlier
                # For BC: start_num is earlier (more negative), end_num is later (less negative)
                return (f"{-start_num}{start_uncertain}", f"{-end_num}{end_uncertain}")
        
        # Handle AD dates (only if not cross-era)
        elif 'A.D.' in clean_date:
            # Look for patterns like "A.D. 1" or "A.D. 1-2"
            ad_match = re.search(r'A\.D\.\s*(\d+)(\??)(?:-(\d+)(\??))?', clean_date)
            if ad_match:
                start_num = int(ad_match.group(1))
                start_uncertain = ad_match.group(2)
                end_num = int(ad_match.group(3)) if ad_match.group(3) else start_num
                end_uncertain = ad_match.group(4) if ad_match.group(4) else start_uncertain
                return (f"{start_num}{start_uncertain}", f"{end_num}{end_uncertain}")
        
        return None, None
