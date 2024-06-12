"""
Import century_earliest and century_latest into core_ps by mapping on the date field.
CSV expected headers: date,century_earliest,century_latest
"""
import csv
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS


class Command(BaseCommand):
    help = 'Import century_earliest and century_latest into core_ps by mapping on date'

    def add_arguments(self, parser):
        parser.add_argument('--csv', required=True, help='Path to date_range_values.csv file')
        parser.add_argument('--dry-run', action='store_true', help='Dry run: do not write changes')
        parser.add_argument('--batch-size', type=int, default=1000, help='Batch size for updates')

    def handle(self, *args, **options):
        csv_path = options['csv']
        dry_run = options['dry_run']
        batch_size = options['batch_size']

        mapping = {}
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            required_cols = {'date', 'century_earliest', 'century_latest'}
            if not required_cols.issubset(reader.fieldnames):
                missing = required_cols - set(reader.fieldnames or [])
                raise SystemExit(f'Missing columns in CSV: {missing}')
            for row in reader:
                date_val = (row['date'] or '').strip()
                ce = (row['century_earliest'] or '').strip()
                cl = (row['century_latest'] or '').strip()
                if date_val:
                    mapping[date_val] = (ce, cl)

        self.stdout.write(f'Loaded {len(mapping)} rows from CSV')

        qs = PS.objects.filter(date__in=list(mapping.keys())).only('id', 'date')
        total = qs.count()
        self.stdout.write(f'Matching PS rows by date: {total}')

        updated = 0
        to_update = []

        for ps in qs.iterator(chunk_size=batch_size):
            ce, cl = mapping.get(ps.date, ('', ''))
            if ce or cl:
                ps.century_earliest = ce or None
                ps.century_latest = cl or None
                to_update.append(ps)
                if len(to_update) >= batch_size:
                    if not dry_run:
                        with transaction.atomic():
                            PS.objects.bulk_update(to_update, ['century_earliest', 'century_latest'], batch_size=batch_size)
                    updated += len(to_update)
                    to_update.clear()

        if to_update:
            if not dry_run:
                with transaction.atomic():
                    PS.objects.bulk_update(to_update, ['century_earliest', 'century_latest'], batch_size=batch_size)
            updated += len(to_update)
            to_update.clear()

        if dry_run:
            self.stdout.write(self.style.WARNING(f'DRY RUN: {updated} rows would be updated'))
        else:
            self.stdout.write(self.style.SUCCESS(f'Updated {updated} PS rows'))

