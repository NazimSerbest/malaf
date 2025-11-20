"""
Management command to multiply PS records by splitting them into line-based chunks.
"""
from django.core.management.base import BaseCommand, CommandError
import logging

from core.services.ps_multiplication_service import PSMultiplicationService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Multiply PS records by splitting them into 25-line chunks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--ps-id',
            type=int,
            help='Specific PS record ID to multiply'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run in dry-run mode (don\'t actually modify records)'
        )
        parser.add_argument(
            '--preview',
            action='store_true',
            help='Preview what would happen without making changes'
        )
        parser.add_argument(
            '--lines-per-chunk',
            type=int,
            default=25,
            help='Number of lines per chunk (default: 25)'
        )
        parser.add_argument(
            '--no-backup',
            action='store_true',
            help='Skip creating backup before multiplication'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip confirmation prompts'
        )

    def handle(self, *args, **options):
        ps_id = options['ps_id']
        dry_run = options['dry_run']
        preview = options['preview']
        lines_per_chunk = options['lines_per_chunk']
        no_backup = options['no_backup']
        force = options['force']

        try:
            # Initialize the service
            service = PSMultiplicationService(lines_per_chunk=lines_per_chunk)
            
            if ps_id:
                # Handle single PS record
                if preview:
                    self.preview_single_record(service, ps_id)
                else:
                    self.multiply_single_record(service, ps_id, dry_run, not no_backup, force)
            else:
                # Handle all candidates
                if preview:
                    self.preview_all_candidates(service)
                else:
                    self.multiply_all_candidates(service, dry_run, not no_backup, force)
                    
        except Exception as e:
            logger.error(f'Error in multiply_ps_records command: {e}')
            raise CommandError(f'PS multiplication failed: {e}')
            
    def preview_single_record(self, service: PSMultiplicationService, ps_id: int):
        """Preview multiplication of a single PS record."""
        self.stdout.write(f'Previewing multiplication of PS record {ps_id}...')
        
        preview_result = service.preview_multiplication(ps_id)
        
        if not preview_result['valid']:
            self.stdout.write(
                self.style.ERROR(f'Cannot multiply PS record {ps_id}: {preview_result["reason"]}')
            )
            return
            
        preview = preview_result['preview']
        original = preview['original_record']
        
        self.stdout.write('\nOriginal Record:')
        self.stdout.write(f'  ID: {original["id"]}')
        self.stdout.write(f'  Name: {original["name"]}')
        self.stdout.write(f'  Author: {original["author"]}')
        self.stdout.write(f'  Title: {original["title"]}')
        self.stdout.write(f'  Passage Level 1: {original["passage_level1"]}')
        self.stdout.write(f'  Passage Level 1 Number: {original["passage_level1_number"]}')
        self.stdout.write(f'  Total Lines: {original["line_count"]}')
        
        self.stdout.write(f'\nWould be split into {len(preview["chunks"])} chunks:')
        for chunk in preview['chunks']:
            self.stdout.write(f'  Chunk {chunk["chunk_number"]}:')
            self.stdout.write(f'    Passage Level 2: {chunk["passage_level2"]}')
            self.stdout.write(f'    Passage Level 2 Number: {chunk["passage_level2_number"]}')
            self.stdout.write(f'    Content Length: {chunk["content_length"]} characters')
            self.stdout.write(f'    Content Preview: {chunk["content_preview"]}')
            self.stdout.write('')
            
    def preview_all_candidates(self, service: PSMultiplicationService):
        """Preview multiplication of all candidate records."""
        self.stdout.write('Finding and analyzing candidates...')
        
        candidates = service.find_candidates()
        self.stdout.write(f'Found {len(candidates)} candidate records')
        
        valid_candidates = service.analyze_candidates(candidates)
        self.stdout.write(f'Found {len(valid_candidates)} valid candidates')
        
        if not valid_candidates:
            self.stdout.write(self.style.WARNING('No valid candidates found'))
            return
            
        self.stdout.write('\nValid candidates:')
        for ps_record, analysis in valid_candidates[:10]:  # Show first 10
            self.stdout.write(f'  ID {ps_record.id}: {ps_record.name} ({analysis["line_count"]} lines, {analysis["chunk_count"]} chunks)')
            
        if len(valid_candidates) > 10:
            self.stdout.write(f'  ... and {len(valid_candidates) - 10} more')
            
        total_chunks = sum(analysis['chunk_count'] for _, analysis in valid_candidates)
        self.stdout.write(f'\nTotal: {len(valid_candidates)} records would be split into {total_chunks} chunks')
        
    def multiply_single_record(self, service: PSMultiplicationService, ps_id: int, dry_run: bool, create_backup: bool, force: bool):
        """Multiply a single PS record."""
        self.stdout.write(f'Multiplying PS record {ps_id}...')
        
        # Preview first
        preview_result = service.preview_multiplication(ps_id)
        
        if not preview_result['valid']:
            self.stdout.write(
                self.style.ERROR(f'Cannot multiply PS record {ps_id}: {preview_result["reason"]}')
            )
            return
            
        preview = preview_result['preview']
        original = preview['original_record']
        
        self.stdout.write(f'Original: {original["name"]} ({original["line_count"]} lines)')
        self.stdout.write(f'Would create: {len(preview["chunks"])} chunks')
        
        if not dry_run and not force:
            confirm = input(f'\nProceed with multiplication? (yes/no): ')
            if confirm.lower() != 'yes':
                self.stdout.write(self.style.WARNING('Operation cancelled'))
                return
                
        # Perform multiplication
        stats = service.multiply_ps_records([ps_id], dry_run=dry_run, create_backup=create_backup)
        
        # Display results
        self.display_results(stats, dry_run)
        
    def multiply_all_candidates(self, service: PSMultiplicationService, dry_run: bool, create_backup: bool, force: bool):
        """Multiply all candidate records."""
        self.stdout.write('Finding and analyzing candidates...')
        
        candidates = service.find_candidates()
        self.stdout.write(f'Found {len(candidates)} candidate records')
        
        valid_candidates = service.analyze_candidates(candidates)
        self.stdout.write(f'Found {len(valid_candidates)} valid candidates')
        
        if not valid_candidates:
            self.stdout.write(self.style.WARNING('No valid candidates found'))
            return
            
        total_chunks = sum(analysis['chunk_count'] for _, analysis in valid_candidates)
        
        self.stdout.write(f'\nSummary:')
        self.stdout.write(f'  Records to multiply: {len(valid_candidates)}')
        self.stdout.write(f'  Total chunks to create: {total_chunks}')
        self.stdout.write(f'  Records to delete: {len(valid_candidates)}')
        
        if not dry_run and not force:
            confirm = input(f'\nProceed with multiplication? (yes/no): ')
            if confirm.lower() != 'yes':
                self.stdout.write(self.style.WARNING('Operation cancelled'))
                return
                
        # Perform multiplication
        stats = service.multiply_ps_records(dry_run=dry_run, create_backup=create_backup)
        
        # Display results
        self.display_results(stats, dry_run)
        
    def display_results(self, stats: dict, dry_run: bool):
        """Display operation results."""
        mode_text = 'DRY RUN' if dry_run else 'LIVE'
        
        self.stdout.write(f'\nMultiplication Results ({mode_text}):')
        self.stdout.write(f'  Total candidates: {stats["total_candidates"]}')
        self.stdout.write(f'  Valid candidates: {stats["valid_candidates"]}')
        self.stdout.write(f'  Records backed up: {stats["records_backed_up"]}')
        self.stdout.write(f'  Records multiplied: {stats["records_multiplied"]}')
        self.stdout.write(f'  New records created: {stats["new_records_created"]}')
        self.stdout.write(f'  Original records deleted: {stats["original_records_deleted"]}')
        self.stdout.write(f'  Errors: {stats["errors"]}')
        
        if 'backup_path' in stats:
            self.stdout.write(f'  Backup created: {stats["backup_path"]}')
            
        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN completed. No actual changes were made.')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('PS multiplication completed successfully!')
            )
