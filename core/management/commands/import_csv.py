import csv
import os
import glob
import sys
from django.core.management.base import BaseCommand
from django.conf import settings
from core.models import PS, PS2, Tag, QU
from core.services.import_safety_service import ImportSafetyService

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)

class Command(BaseCommand):
    help = 'Import PS, Tag, and QU data from CSV files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--input-dir',
            type=str,
            default='imports',
            help='Input directory containing CSV files (default: imports)'
        )
        parser.add_argument(
            '--clear-existing',
            action='store_true',
            help='⚠️ DANGEROUS: Clear existing data before import (requires confirmation)'
        )
        parser.add_argument(
            '--interactive',
            action='store_true',
            help='Interactive mode for handling duplicates'
        )
        parser.add_argument(
            '--update-duplicates',
            action='store_true',
            help='Update existing records instead of skipping (use with caution)'
        )
        parser.add_argument(
            '--safe-mode',
            action='store_true',
            default=True,
            help='Safe mode: only create new records, never update existing ones (default)'
        )
        parser.add_argument(
            '--field-strategy',
            type=str,
            choices=['overwrite', 'append', 'skip'],
            default='overwrite',
            help='Strategy for handling individual fields: overwrite, append, or skip (default: overwrite)'
        )
        parser.add_argument(
            '--field-mapping',
            type=str,
            help='JSON string mapping field names to strategies (e.g., \'{"content_text": "append", "editions": "overwrite"}\')'
        )

    def handle(self, *args, **options):
        input_dir = options['input_dir']
        clear_existing = options['clear_existing']
        interactive = options['interactive']
        update_duplicates = options['update_duplicates']
        safe_mode = options['safe_mode']
        field_strategy = options['field_strategy']
        field_mapping = options['field_mapping']
        
        # Initialize safety service
        safety_service = ImportSafetyService()
        
        # Pre-import integrity check
        self.stdout.write("Performing pre-import integrity check...")
        pre_import_status = safety_service.validate_ps_ps2_integrity()
        if not pre_import_status['is_valid']:
            self.stdout.write(
                self.style.WARNING(
                    "Data integrity issues detected before import. "
                    "Consider running 'python manage.py check_data_integrity --repair' first."
                )
            )
            if not options.get('force_import', False):
                self.stdout.write("Use --force-import to proceed anyway.")
                return
        
        # Parse field mapping if provided
        field_strategies = {}
        if field_mapping:
            try:
                import json
                field_strategies = json.loads(field_mapping)
            except json.JSONDecodeError:
                self.stdout.write(
                    self.style.ERROR('Invalid JSON in field-mapping argument')
                )
                return
        
        if not os.path.exists(input_dir):
            self.stdout.write(
                self.style.ERROR(f'Input directory {input_dir} does not exist')
            )
            return
        
        # Safety check for clear-existing
        if clear_existing:
            self.stdout.write(
                self.style.WARNING('⚠️  WARNING: You are about to DELETE ALL EXISTING DATA!')
            )
            self.stdout.write(f'This will delete:')
            self.stdout.write(f'  - {PS.objects.count()} PS records')
            self.stdout.write(f'  - {Tag.objects.count()} Tag records')
            self.stdout.write(f'  - {QU.objects.count()} QU records')
            
            if not interactive:
                self.stdout.write(
                    self.style.ERROR('Cannot use --clear-existing without --interactive for safety')
                )
                return
            
            response = input('Type "DELETE ALL DATA" to confirm: ')
            if response != 'DELETE ALL DATA':
                self.stdout.write(self.style.SUCCESS('Operation cancelled'))
                return
        
        # Safety check for update-duplicates
        if update_duplicates and not interactive:
            self.stdout.write(
                self.style.WARNING('⚠️  WARNING: You are about to UPDATE EXISTING RECORDS!')
            )
            self.stdout.write('This will overwrite existing data with CSV data.')
            
            response = input('Type "UPDATE EXISTING" to confirm: ')
            if response != 'UPDATE EXISTING':
                self.stdout.write(self.style.SUCCESS('Operation cancelled'))
                return
        
        # Import PS data
        ps_file = self.find_latest_csv(input_dir, 'PS')
        if ps_file:
            self.import_ps(ps_file, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies)
        else:
            self.stdout.write(
                self.style.WARNING(f'No PS CSV files found in {input_dir}')
            )
        
        # Import Tag data
        tag_file = self.find_latest_csv(input_dir, 'Tag')
        if tag_file:
            self.import_tag(tag_file, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies)
        else:
            self.stdout.write(
                self.style.WARNING(f'No Tag CSV files found in {input_dir}')
            )
        
        # Import QU data
        qu_file = self.find_latest_csv(input_dir, 'QU')
        if qu_file:
            self.import_qu(qu_file, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies)
        else:
            self.stdout.write(
                self.style.WARNING(f'No QU CSV files found in {input_dir}')
            )
        
        self.stdout.write(
            self.style.SUCCESS('Import completed successfully!')
        )

    def find_latest_csv(self, directory, prefix):
        """Find the latest CSV file with the given prefix"""
        csv_files = [f for f in os.listdir(directory) if f.startswith(prefix) and f.endswith('.csv')]
        if not csv_files:
            return None
        return os.path.join(directory, sorted(csv_files)[-1])

    def import_ps(self, filename, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies):
        """Import PS data from CSV"""
        if clear_existing:
            PS.objects.all().delete()
            self.stdout.write('Cleared existing PS data')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filename, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    name = row.get('name', '').strip()
                    if not name:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing PS row {row_num}: Missing name')
                        )
                        continue
                    
                    # Check if PS with this name already exists
                    existing_ps = PS.objects.filter(name=name).first()
                    
                    if existing_ps:
                        if safe_mode and not update_duplicates:
                            skipped_count += 1
                            continue
                        
                        if interactive:
                            self.stdout.write(f"  Existing PS: {existing_ps.name}")
                            response = input(f"Update existing PS '{name}'? (y/n/s): ").lower()
                            if response == 's':
                                skipped_count += 1
                                continue
                            elif response != 'y':
                                continue
                        
                        if update_duplicates or interactive:
                            # Update existing record with field strategies
                            updated = False
                            for field in ['content_text', 'name_sort', 'translations']:
                                strategy = field_strategies.get(field, field_strategy)
                                new_value = row.get(field, '') or ''
                                current_value = getattr(existing_ps, field) or ''
                                
                                if strategy == 'overwrite':
                                    setattr(existing_ps, field, new_value if new_value else None)
                                    updated = True
                                elif strategy == 'append':
                                    if current_value and new_value:
                                        combined_value = f"{current_value}\n{new_value}"
                                    elif new_value:
                                        combined_value = new_value
                                    else:
                                        combined_value = current_value
                                    setattr(existing_ps, field, combined_value if combined_value else None)
                                    updated = True
                                # 'skip' strategy does nothing
                            
                            # Handle PS2 fields (editions, commentaries)
                            if row.get('editions') or row.get('commentaries'):
                                ps2, created = PS2.objects.get_or_create(name=row['name'])
                                if row.get('editions'):
                                    ps2.editions = row.get('editions', '') or None
                                if row.get('commentaries'):
                                    ps2.commentaries = row.get('commentaries', '') or None
                                ps2.save()
                                updated = True
                            
                            if updated:
                                existing_ps.save()
                                updated_count += 1
                            else:
                                skipped_count += 1
                        else:
                            skipped_count += 1
                    else:
                        # Create new record with correct fields
                        PS.objects.create(
                            name=row['name'],
                            content_text=row.get('content_text', '') or None,
                            name_sort=row.get('name_sort', '') or None,
                            translations=row.get('translations', '') or None
                        )
                        # PS2 record will be created automatically by signals
                        # Update PS2 with editions and commentaries if provided
                        if row.get('editions') or row.get('commentaries'):
                            ps2, created = PS2.objects.get_or_create(name=row['name'])
                            if row.get('editions'):
                                ps2.editions = row.get('editions', '') or None
                            if row.get('commentaries'):
                                ps2.commentaries = row.get('commentaries', '') or None
                            ps2.save()
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing PS row {row_num}: {e}')
                    )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully processed PS records from {os.path.basename(filename)}:')
        )
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')

    def import_tag(self, filename, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies):
        """Import Tag data from CSV"""
        if clear_existing:
            Tag.objects.all().delete()
            self.stdout.write('Cleared existing Tag data')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filename, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    code = row.get('code', '').strip()
                    if not code:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing Tag row {row_num}: Missing code')
                        )
                        continue
                    
                    # Check if Tag with this code already exists
                    existing_tag = Tag.objects.filter(code=code).first()
                    
                    if existing_tag:
                        if safe_mode and not update_duplicates:
                            skipped_count += 1
                            continue
                        
                        if interactive:
                            self.stdout.write(f"  Existing Tag: {existing_tag.code} - {existing_tag.name}")
                            response = input(f"Update existing Tag '{code}'? (y/n/s): ").lower()
                            if response == 's':
                                skipped_count += 1
                                continue
                            elif response != 'y':
                                continue
                        
                        if update_duplicates or interactive:
                            # Update existing record with field strategies
                            updated = False
                            for field in ['name', 'fileable_under', 'rgb', 'url']:
                                strategy = field_strategies.get(field, field_strategy)
                                new_value = row.get(field, '') or ''
                                current_value = getattr(existing_tag, field) or ''
                                
                                if strategy == 'overwrite':
                                    setattr(existing_tag, field, new_value if new_value else None)
                                    updated = True
                                elif strategy == 'append':
                                    if current_value and new_value:
                                        combined_value = f"{current_value}\n{new_value}"
                                    elif new_value:
                                        combined_value = new_value
                                    else:
                                        combined_value = current_value
                                    setattr(existing_tag, field, combined_value if combined_value else None)
                                    updated = True
                                # 'skip' strategy does nothing
                            
                            if updated:
                                existing_tag.save()
                                updated_count += 1
                            else:
                                skipped_count += 1
                        else:
                            skipped_count += 1
                    else:
                        Tag.objects.create(
                            code=row['code'],
                            name=row['name'],
                            fileable_under=row.get('fileable_under', '') or None,
                            rgb=row.get('rgb', '') or None,
                            url=row.get('url', '') or None
                        )
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing Tag row {row_num}: {e}')
                    )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully processed Tag records from {os.path.basename(filename)}:')
        )
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')

    def import_qu(self, filename, clear_existing, interactive, update_duplicates, safe_mode, field_strategy, field_strategies):
        """Import QU data from CSV"""
        if clear_existing:
            QU.objects.all().delete()
            self.stdout.write('Cleared existing QU data')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filename, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    name = row.get('name', '').strip()
                    if not name:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing QU row {row_num}: Missing name')
                        )
                        continue
                    
                    # Check if QU with this name already exists
                    existing_qu = QU.objects.filter(name=name).first()
                    
                    if existing_qu:
                        if safe_mode and not update_duplicates:
                            skipped_count += 1
                            continue
                        
                        if interactive:
                            self.stdout.write(f"  Existing QU: {existing_qu.name}")
                            response = input(f"Update existing QU '{name}'? (y/n/s): ").lower()
                            if response == 's':
                                skipped_count += 1
                                continue
                            elif response != 'y':
                                continue
                        
                        if update_duplicates or interactive:
                            # Update existing record with field strategies
                            strategy = field_strategies.get('answer', field_strategy)
                            new_value = row.get('answer', '') or ''
                            current_value = existing_qu.answer or ''
                            
                            if strategy == 'overwrite':
                                existing_qu.answer = new_value if new_value else None
                                existing_qu.save()
                                updated_count += 1
                            elif strategy == 'append':
                                if current_value and new_value:
                                    combined_value = f"{current_value}\n{new_value}"
                                elif new_value:
                                    combined_value = new_value
                                else:
                                    combined_value = current_value
                                existing_qu.answer = combined_value if combined_value else None
                                existing_qu.save()
                                updated_count += 1
                            # 'skip' strategy does nothing
                            else:
                                skipped_count += 1
                        else:
                            skipped_count += 1
                    else:
                        # Create new record with correct fields
                        QU.objects.create(
                            name=row['name'],
                            answer=row.get('answer', '') or None
                        )
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing QU row {row_num}: {e}')
                    )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully processed QU records from {os.path.basename(filename)}:')
        )
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}') 