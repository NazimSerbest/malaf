import csv
import os
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import BatchTagLog, Tag
import re


class Command(BaseCommand):
    help = 'Update BatchTagLog records to replace legacy object IDs with new codes using CSV mapping'

    def add_arguments(self, parser):
        parser.add_argument(
            '--csv-file',
            type=str,
            default='Phenomenon Mar 25 -2025.csv',
            help='Path to the CSV file containing Object ID to Name mapping'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes'
        )

    def handle(self, *args, **options):
        csv_file = options['csv_file']
        dry_run = options['dry_run']
        
        if not os.path.exists(csv_file):
            self.stdout.write(
                self.style.ERROR(f'CSV file not found: {csv_file}')
            )
            return
        
        # Load the mapping from CSV
        self.stdout.write(f'Loading mapping from {csv_file}...')
        old_code_to_name = {}
        name_to_new_code = {}
        
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                old_code = row['Object ID'].strip()
                name = row['Name'].strip()
                old_code_to_name[old_code] = name
        
        self.stdout.write(f'Loaded {len(old_code_to_name)} old code to name mappings')
        
        # Create name to new code mapping from current Tag model
        tags = Tag.objects.all()
        for tag in tags:
            name_to_new_code[tag.name] = tag.code
        
        self.stdout.write(f'Loaded {len(name_to_new_code)} name to new code mappings from Tag model')
        
        # Get all BatchTagLog records
        batch_logs = BatchTagLog.objects.all()
        self.stdout.write(f'Found {batch_logs.count()} BatchTagLog records')
        
        updated_count = 0
        error_count = 0
        
        for log in batch_logs:
            updated = False
            original_details = log.details
            
            if log.details:
                # Look for old code patterns in the details field
                # Pattern: [object=Tag_OLDCODE_INSTANCE]TEXT[/object]
                pattern = r'\[object=Tag_(\d+)_(\d+)\](.*?)\[/object\]'
                
                def replace_old_code(match):
                    nonlocal updated
                    old_code = match.group(1)
                    instance = match.group(2)
                    text = match.group(3)
                    
                    # Find the name for this old code
                    if old_code in old_code_to_name:
                        name = old_code_to_name[old_code]
                        
                        # Find the new code for this name
                        if name in name_to_new_code:
                            new_code = name_to_new_code[name]
                            updated = True
                            return f'[object=Tag_{new_code}_{instance}]{text}[/object]'
                        else:
                            self.stdout.write(
                                self.style.WARNING(f'No new code found for name: {name} (old code: {old_code})')
                            )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'No name found for old code: {old_code}')
                        )
                    
                    return match.group(0)  # Return unchanged if no mapping found
                
                # Apply the replacement
                new_details = re.sub(pattern, replace_old_code, log.details)
                
                if updated and not dry_run:
                    log.details = new_details
                    log.save()
                    updated_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'Updated BatchTagLog {log.id}: {original_details[:50]}... -> {new_details[:50]}...')
                    )
                elif updated and dry_run:
                    updated_count += 1
                    self.stdout.write(
                        f'[DRY RUN] Would update BatchTagLog {log.id}: {original_details[:50]}... -> {new_details[:50]}...'
                    )
        
        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(f'[DRY RUN] Would update {updated_count} BatchTagLog records')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f'Successfully updated {updated_count} BatchTagLog records')
            )
        
        if error_count > 0:
            self.stdout.write(
                self.style.WARNING(f'Encountered {error_count} errors during processing')
            )
