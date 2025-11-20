"""
Management command to export unique authors with missing dates to CSV for review
"""

import csv
from django.core.management.base import BaseCommand
from core.models import PS


class Command(BaseCommand):
    help = 'Export unique authors with missing date fields to CSV for review'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output',
            type=str,
            default='unique_authors_missing_dates.csv',
            help='Output CSV file path'
        )
        parser.add_argument(
            '--exclude-patterns',
            type=str,
            nargs='*',
            default=['Schol', 'Anonym', 'Vita', 'Commentar', 'Appendix', 'Anthologia'],
            help='Author name patterns to exclude'
        )

    def handle(self, *args, **options):
        output_file = options['output']
        exclude_patterns = options['exclude_patterns']

        # Get unique authors with missing date fields
        authors_queryset = PS.objects.filter(
            date_earliest_iso__isnull=True
        )

        # Exclude patterns
        for pattern in exclude_patterns:
            authors_queryset = authors_queryset.exclude(author__icontains=pattern)

        # Get distinct author names by using a set to properly deduplicate
        author_names = authors_queryset.values_list('author', flat=True)
        authors_set = set()
        for author in author_names:
            if author:  # Skip None/empty
                authors_set.add(author.strip())  # Strip whitespace

        authors_list = sorted(list(authors_set))

        # Write to CSV - just author names
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['author']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            writer.writeheader()

            for author in authors_list:
                writer.writerow({
                    'author': author
                })

        self.stdout.write(
            self.style.SUCCESS(
                f'Exported {len(authors_list)} unique authors to {output_file}'
            )
        )

        # Show sample of the data
        self.stdout.write('\nFirst 10 authors:')
        for i, author in enumerate(authors_list[:10]):
            self.stdout.write(f'  {i+1}. {author}')
