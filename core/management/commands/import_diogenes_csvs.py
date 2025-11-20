import csv
import os
import sys
from glob import glob
from typing import List

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import PS

# Allow very large fields
csv.field_size_limit(sys.maxsize)


EXPECTED_HEADERS = [
    'Author', 'Title',
    'Passage_Level1', 'Passage_Level1_Number',
    'Passage_Level2', 'Passage_Level2_Number',
    'Passage_Level3', 'Passage_Level3_Number',
    'Content_Text', 'Source', 'Language', 'Date'
]


class Command(BaseCommand):
    help = 'Batch import Diogenes CSV files into core_ps. Auto-generates PS.name on save.'

    def add_arguments(self, parser):
        parser.add_argument('--input-dir', type=str, required=True,
                            help='Directory containing CSV files (e.g., /Users/nazim/Diogenes-exports/CSV)')
        parser.add_argument('--pattern', type=str, default='*.csv',
                            help='Glob pattern for CSV files (default: *.csv)')
        parser.add_argument('--dry-run', action='store_true', help='Parse and validate without writing to DB')

    def handle(self, *args, **options):
        input_dir: str = options['input_dir']
        pattern: str = options['pattern']
        dry_run: bool = options['dry_run']

        if not os.path.isdir(input_dir):
            self.stderr.write(self.style.ERROR(f'Input directory not found: {input_dir}'))
            return

        files: List[str] = sorted(glob(os.path.join(input_dir, pattern)))
        if not files:
            self.stderr.write(self.style.ERROR(f'No CSV files found in {input_dir} matching {pattern}'))
            return

        self.stdout.write(f'Found {len(files)} CSV files. Starting import...')

        total_created = 0
        total_updated = 0
        total_skipped = 0
        total_errors = 0
        all_deduped_names = []  # names that matched existing PS and were updated

        for idx, file_path in enumerate(files, start=1):
            try:
                created, updated, skipped, deduped_names = self._import_single_file(file_path, dry_run)
                total_created += created
                total_updated += updated
                total_skipped += skipped
                all_deduped_names.extend(deduped_names)
                self.stdout.write(self.style.SUCCESS(
                    f'[{idx}/{len(files)}] {os.path.basename(file_path)} -> created {created}, updated {updated}, skipped {skipped}'
                ))
                if deduped_names:
                    preview = ', '.join(deduped_names[:5])
                    more = f' (+{len(deduped_names)-5} more)' if len(deduped_names) > 5 else ''
                    self.stdout.write(f'  Deduped (updated) names: {preview}{more}')
            except Exception as e:
                total_errors += 1
                self.stderr.write(self.style.ERROR(f'[{idx}/{len(files)}] {os.path.basename(file_path)} failed: {e}'))

        self.stdout.write(self.style.SUCCESS('Done.'))
        self.stdout.write(f'Created: {total_created}, Updated: {total_updated}, Skipped: {total_skipped}, Files with errors: {total_errors}')
        if all_deduped_names:
            self.stdout.write(self.style.WARNING('All deduped (updated) composite names:'))
            for name in all_deduped_names:
                self.stdout.write(f'- {name}')

    def _import_single_file(self, file_path: str, dry_run: bool):
        created = 0
        updated = 0
        skipped = 0
        deduped_names: List[str] = []

        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)

            # Validate header presence; allow extra columns but require expected ones
            headers = reader.fieldnames or []
            missing = [h for h in EXPECTED_HEADERS if h not in headers]
            if missing:
                raise ValueError(f'Missing required headers: {", ".join(missing)}')

            # Process rows
            with transaction.atomic():
                for row in reader:
                    # Build PS fields from row (mapping Diogenes headers to model fields)
                    ps_kwargs = {
                        'author': (row.get('Author') or '').strip() or None,
                        'title': (row.get('Title') or '').strip() or None,
                        'passage_level1': (row.get('Passage_Level1') or '').strip() or None,
                        'passage_level1_number': (row.get('Passage_Level1_Number') or '').strip() or None,
                        'passage_level2': (row.get('Passage_Level2') or '').strip() or None,
                        'passage_level2_number': (row.get('Passage_Level2_Number') or '').strip() or None,
                        'passage_level3': (row.get('Passage_Level3') or '').strip() or None,
                        'passage_level3_number': (row.get('Passage_Level3_Number') or '').strip() or None,
                        'content_text': (row.get('Content_Text') or '').strip() or None,
                        'source': (row.get('Source') or '').strip() or None,
                        'lang': (row.get('Language') or '').strip() or None,
                        'date': (row.get('Date') or '').strip() or None,
                    }

                    # Create a transient PS to compute composite name
                    temp_ps = PS(**ps_kwargs)
                    composite_name = temp_ps.generate_name()
                    if not composite_name:
                        skipped += 1
                        continue

                    existing = PS.objects.filter(name=composite_name).first()
                    if existing:
                        # Update fields; do not touch name (auto)
                        for field, value in ps_kwargs.items():
                            setattr(existing, field, value)
                        if not dry_run:
                            existing.save()
                        updated += 1
                        deduped_names.append(composite_name)
                    else:
                        # Create new record; name auto-generates on save()
                        new_ps = PS(**ps_kwargs)
                        if not dry_run:
                            new_ps.save()
                        created += 1

                if dry_run:
                    # Roll back the atomic block on dry-run
                    raise RuntimeError('Dry-run complete; rolling back transaction')

        return created, updated, skipped, deduped_names


