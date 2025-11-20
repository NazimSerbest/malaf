"""
Management command to export unique authors with missing dates to CSV for review
"""

import csv
from django.core.management.base import BaseCommand
from django.db.models import Count
from core.models import PS


class Command(BaseCommand):
    help = 'Export unique authors with missing date fields to CSV for review'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output',
            type=str,
            default='authors_missing_dates.csv',
            help='Output CSV file path'
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Limit number of authors to export'
        )

    def handle(self, *args, **options):
        output_file = options['output']
        limit = options['limit']

        # Get unique authors with missing date fields, excluding Schol/Anonym
        authors_queryset = PS.objects.filter(
            date_earliest_iso__isnull=True
        ).exclude(
            author__icontains='Schol'
        ).exclude(
            author__icontains='Anonym'
        ).values('author').annotate(
            record_count=Count('id')
        ).order_by('-record_count')  # Order by record count descending

        if limit:
            authors_queryset = authors_queryset[:limit]

        authors_data = list(authors_queryset)

        # Write to CSV
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['author', 'record_count', 'cleaned_name', 'include']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            writer.writeheader()

            for author_data in authors_data:
                author = author_data['author']
                record_count = author_data['record_count']

                # Clean the author name for Wikidata search
                cleaned_name = self.clean_author_name_for_wikidata(author)

                writer.writerow({
                    'author': author,
                    'record_count': record_count,
                    'cleaned_name': cleaned_name,
                    'include': 'yes'  # Default to include
                })

        total_authors = len(authors_data)
        total_records = sum(author['record_count'] for author in authors_data)

        self.stdout.write(
            self.style.SUCCESS(
                f'Exported {total_authors} unique authors to {output_file}'
            )
        )
        self.stdout.write(f'Total PS records that would be affected: {total_records}')

        # Show sample of the data
        self.stdout.write('\nSample of exported data:')
        for i, author_data in enumerate(authors_data[:5]):
            author = author_data['author']
            record_count = author_data['record_count']
            cleaned_name = self.clean_author_name_for_wikidata(author)
            self.stdout.write(f'  {i+1}. {author} ({record_count} records) → {cleaned_name}')

    def clean_author_name_for_wikidata(self, author_name):
        """Clean author name for Wikidata search, handling verbose database names"""
        import re

        if not author_name:
            return ""

        # Convert to string if needed
        name = str(author_name).strip()

        # Remove common academic suffixes and identifiers
        name = re.sub(r'\s+(Hist|Geogr|Med|Soph|Myth|Trag|Com|Jr|Sr|II|III|IV)\.?$', '', name, flags=re.IGNORECASE)

        # Handle repeated names like "Cicero Cicero Tully" -> "Cicero"
        words = name.split()
        if len(words) > 2:
            # Remove duplicates (case-insensitive)
            seen = set()
            deduped = []
            for word in words:
                word_lower = word.lower()
                if word_lower not in seen:
                    seen.add(word_lower)
                    deduped.append(word)
            name = ' '.join(deduped)

        # Remove parentheses content
        name = re.sub(r'\s*\([^)]*\)', '', name)

        # Clean up extra spaces
        name = re.sub(r'\s+', ' ', name).strip()

        return name


