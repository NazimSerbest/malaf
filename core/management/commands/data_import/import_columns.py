import csv
import os
import sys
from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone
from core.models import PS, PS2, Tag, QU

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)

class Command(BaseCommand):
    help = 'Import specific columns to PS, Tag, and QU data from CSV files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--input-dir',
            type=str,
            default='imports',
            help='Input directory containing CSV files (default: imports)'
        )
        parser.add_argument(
            '--model',
            type=str,
            choices=['ps', 'tag', 'qu', 'all'],
            default='all',
            help='Model to import (default: all)'
        )
        parser.add_argument(
            '--columns',
            type=str,
            help='Comma-separated list of columns to import'
        )
        parser.add_argument(
            '--update-existing',
            action='store_true',
            help='⚠️ DANGEROUS: Update existing records instead of creating new ones (use with caution)'
        )
        parser.add_argument(
            '--interactive',
            action='store_true',
            help='Interactive mode for handling conflicts'
        )
        parser.add_argument(
            '--safe-mode',
            action='store_true',
            default=True,
            help='Safe mode: only create new records, never update existing ones (default)'
        )

    def handle(self, *args, **options):
        input_dir = options['input_dir']
        model = options['model']
        columns = options['columns']
        update_existing = options['update_existing']
        interactive = options['interactive']
        safe_mode = options['safe_mode']
        
        if not os.path.exists(input_dir):
            self.stdout.write(
                self.style.ERROR(f'Input directory {input_dir} does not exist')
            )
            return
        
        # Safety check for update-existing
        if update_existing and not interactive:
            self.stdout.write(
                self.style.WARNING('⚠️  WARNING: You are about to UPDATE EXISTING RECORDS!')
            )
            self.stdout.write('This will overwrite existing data with CSV data.')
            
            response = input('Type "UPDATE EXISTING" to confirm: ')
            if response != 'UPDATE EXISTING':
                self.stdout.write(self.style.SUCCESS('Operation cancelled'))
                return
        
        # Parse columns
        column_list = []
        if columns:
            column_list = [col.strip() for col in columns.split(',')]
        
        # Import based on model selection
        if model in ['ps', 'all']:
            self.import_ps_columns(input_dir, column_list, update_existing, interactive, safe_mode)
        
        if model in ['tag', 'all']:
            self.import_tag_columns(input_dir, column_list, update_existing, interactive, safe_mode)
        
        if model in ['qu', 'all']:
            self.import_qu_columns(input_dir, column_list, update_existing, interactive, safe_mode)
        
        self.stdout.write(
            self.style.SUCCESS('Column import completed successfully!')
        )

    def import_ps_columns(self, input_dir, columns, update_existing, interactive, safe_mode):
        """Import specific columns to PS model"""
        # Define available columns for PS (updated for modern structure)
        available_columns = ['name', 'content_text', 'name_sort', 'editions', 'translations', 'commentaries']
        
        # Find PS CSV files
        ps_files = [f for f in os.listdir(input_dir) if f.startswith('PS_') and f.endswith('.csv')]
        
        if not ps_files:
            self.stdout.write(self.style.WARNING('No PS CSV files found in input directory'))
            return
        
        # Use the latest file
        ps_file = sorted(ps_files)[-1]
        filepath = os.path.join(input_dir, ps_file)
        
        # Filter columns
        import_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    import_columns.append(col)
        else:
            import_columns = available_columns
        
        if not import_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for PS import'))
            return
        
        self.stdout.write(f'Importing PS columns {import_columns} from {ps_file}')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    name = row.get('name', '').strip()
                    if not name:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing PS row {row_num}: Missing name')
                        )
                        continue
                    
                    # Find existing PS record
                    existing_ps = PS.objects.filter(name=name).first()
                    
                    if existing_ps:
                        if safe_mode and not update_existing:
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
                        
                        # Update existing record
                        ps_updated = False
                        for col in import_columns:
                            if col in row and col in ['name', 'content_text', 'name_sort', 'translations']:
                                setattr(existing_ps, col, row[col] if row[col] else None)
                                ps_updated = True
                        
                        if ps_updated:
                            existing_ps.save()
                        
                        # Handle PS2 fields (editions, commentaries)
                        if any(col in import_columns and col in ['editions', 'commentaries'] for col in import_columns):
                            ps2, created = PS2.objects.get_or_create(name=name)
                            for col in import_columns:
                                if col in row and col in ['editions', 'commentaries']:
                                    setattr(ps2, col, row[col] if row[col] else None)
                            ps2.save()
                        
                        updated_count += 1
                    else:
                        # Create new record
                        ps_data = {'name': name}
                        ps2_data = {}
                        for col in import_columns:
                            if col in row:
                                if col in ['name', 'content_text', 'name_sort', 'translations']:
                                    ps_data[col] = row[col] if row[col] else None
                                elif col in ['editions', 'commentaries']:
                                    ps2_data[col] = row[col] if row[col] else None
                        
                        PS.objects.create(**ps_data)
                        
                        # Create PS2 record if needed
                        if ps2_data:
                            ps2_data['name'] = name
                            PS2.objects.create(**ps2_data)
                        
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing PS row {row_num}: {e}')
                    )
        
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')

    def import_tag_columns(self, input_dir, columns, update_existing, interactive, safe_mode):
        """Import specific columns to Tag model"""
        # Define available columns for Tag
        available_columns = ['code', 'name', 'fileable_under', 'rgb', 'url']
        
        # Find Tag CSV files
        tag_files = [f for f in os.listdir(input_dir) if f.startswith('Tag_') and f.endswith('.csv')]
        
        if not tag_files:
            self.stdout.write(self.style.WARNING('No Tag CSV files found in input directory'))
            return
        
        # Use the latest file
        tag_file = sorted(tag_files)[-1]
        filepath = os.path.join(input_dir, tag_file)
        
        # Filter columns
        import_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    import_columns.append(col)
        else:
            import_columns = available_columns
        
        if not import_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for Tag import'))
            return
        
        self.stdout.write(f'Importing Tag columns {import_columns} from {tag_file}')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    code = row.get('code', '').strip()
                    if not code:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing Tag row {row_num}: Missing code')
                        )
                        continue
                    
                    # Find existing Tag record
                    existing_tag = Tag.objects.filter(code=code).first()
                    
                    if existing_tag:
                        if safe_mode and not update_existing:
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
                        
                        # Update existing record
                        for col in import_columns:
                            if col in row:
                                setattr(existing_tag, col, row[col] if row[col] else None)
                        existing_tag.save()
                        updated_count += 1
                    else:
                        # Create new record
                        tag_data = {'code': code}
                        for col in import_columns:
                            if col in row:
                                tag_data[col] = row[col] if row[col] else None
                        Tag.objects.create(**tag_data)
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing Tag row {row_num}: {e}')
                    )
        
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')

    def import_qu_columns(self, input_dir, columns, update_existing, interactive, safe_mode):
        """Import specific columns to QU model"""
        # Define available columns for QU (removed non-existent 'url' field)
        available_columns = ['name', 'answer']
        
        # Find QU CSV files
        qu_files = [f for f in os.listdir(input_dir) if f.startswith('QU_') and f.endswith('.csv')]
        
        if not qu_files:
            self.stdout.write(self.style.WARNING('No QU CSV files found in input directory'))
            return
        
        # Use the latest file
        qu_file = sorted(qu_files)[-1]
        filepath = os.path.join(input_dir, qu_file)
        
        # Filter columns
        import_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    import_columns.append(col)
        else:
            import_columns = available_columns
        
        if not import_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for QU import'))
            return
        
        self.stdout.write(f'Importing QU columns {import_columns} from {qu_file}')
        
        imported_count = 0
        updated_count = 0
        skipped_count = 0
        
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    name = row.get('name', '').strip()
                    if not name:
                        self.stdout.write(
                            self.style.ERROR(f'Error importing QU row {row_num}: Missing name')
                        )
                        continue
                    
                    # Find existing QU record
                    existing_qu = QU.objects.filter(name=name).first()
                    
                    if existing_qu:
                        if safe_mode and not update_existing:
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
                        
                        # Update existing record
                        for col in import_columns:
                            if col in row:
                                setattr(existing_qu, col, row[col] if row[col] else None)
                        existing_qu.save()
                        updated_count += 1
                    else:
                        # Create new record
                        qu_data = {'name': name}
                        for col in import_columns:
                            if col in row:
                                qu_data[col] = row[col] if row[col] else None
                        QU.objects.create(**qu_data)
                        imported_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error importing QU row {row_num}: {e}')
                    )
        
        self.stdout.write(f'  Imported: {imported_count}')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}') 