"""
Management command to assign verse values to PS records based on XML mappings.
"""
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
import os
import logging

from core.services.verse_assignment_service import VerseAssignmentService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Assign verse values to PS records based on author-title mappings from XML files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--tlg-xml',
            type=str,
            default='/Users/nazim/Diogenes-exports/Diogenes-Resources/xml/tlg/authtab-tlg.xml',
            help='Path to TLG XML file (default: /Users/nazim/Diogenes-exports/Diogenes-Resources/xml/tlg/authtab-tlg.xml)'
        )
        parser.add_argument(
            '--phi-xml',
            type=str,
            default='/Users/nazim/Diogenes-exports/Diogenes-Resources/xml/phi/authtab-phi.xml',
            help='Path to PHI XML file (default: /Users/nazim/Diogenes-exports/Diogenes-Resources/xml/phi/authtab-phi.xml)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run in dry-run mode (don\'t actually update records)'
        )
        parser.add_argument(
            '--validate-only',
            action='store_true',
            help='Only validate the mapping without making any changes'
        )
        parser.add_argument(
            '--save-mapping',
            type=str,
            help='Save the verse mapping to a text file for debugging'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip confirmation prompt and proceed with updates'
        )

    def handle(self, *args, **options):
        tlg_xml_path = options['tlg_xml']
        phi_xml_path = options['phi_xml']
        dry_run = options['dry_run']
        validate_only = options['validate_only']
        save_mapping = options['save_mapping']
        force = options['force']

        # Validate XML file paths
        if not os.path.exists(tlg_xml_path):
            raise CommandError(f'TLG XML file not found: {tlg_xml_path}')
        if not os.path.exists(phi_xml_path):
            raise CommandError(f'PHI XML file not found: {phi_xml_path}')

        try:
            # Initialize the service
            self.stdout.write('Initializing verse assignment service...')
            service = VerseAssignmentService(tlg_xml_path, phi_xml_path)
            
            # Get verse works count
            verse_count = service.get_verse_works_count()
            self.stdout.write(
                self.style.SUCCESS(f'Loaded {verse_count} verse works from XML files')
            )
            
            # Save mapping if requested
            if save_mapping:
                self.stdout.write(f'Saving verse mapping to {save_mapping}...')
                service.verse_mapping.save_mapping_to_file(save_mapping)
                self.stdout.write(
                    self.style.SUCCESS(f'Mapping saved to {save_mapping}')
                )
            
            # Validate mapping
            self.stdout.write('Validating mapping...')
            validation_stats = service.validate_mapping()
            
            self.stdout.write('\nValidation Results:')
            self.stdout.write(f'  Total PS records: {validation_stats["total_ps_records"]}')
            self.stdout.write(f'  Would be updated: {validation_stats["would_be_updated"]}')
            self.stdout.write(f'  Verse works in mapping: {validation_stats["verse_works_in_mapping"]}')
            
            if validate_only:
                self.stdout.write(
                    self.style.SUCCESS('Validation complete. No changes made.')
                )
                return
            
            # Confirm before proceeding (unless dry run or force)
            if not dry_run and not force:
                confirm = input(
                    f'\nThis will update {validation_stats["would_be_updated"]} PS records. '
                    'Are you sure? (yes/no): '
                )
                if confirm.lower() != 'yes':
                    self.stdout.write(self.style.WARNING('Operation cancelled.'))
                    return
            
            # Run the assignment
            mode_text = 'DRY RUN' if dry_run else 'LIVE'
            self.stdout.write(f'\nRunning verse assignment ({mode_text})...')
            
            stats = service.assign_verse_values(dry_run=dry_run)
            
            # Display results
            self.stdout.write('\nAssignment Results:')
            self.stdout.write(f'  Total PS records processed: {stats["total_ps_records"]}')
            self.stdout.write(f'  Matched verse works: {stats["matched_verse_works"]}')
            self.stdout.write(f'  Records updated: {stats["updated_records"]}')
            self.stdout.write(f'  Records skipped: {stats["skipped_records"]}')
            self.stdout.write(f'  Errors: {stats["errors"]}')
            
            if dry_run:
                self.stdout.write(
                    self.style.WARNING('DRY RUN completed. No actual changes were made.')
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS('Verse assignment completed successfully!')
                )
                
        except Exception as e:
            logger.error(f'Error in verse assignment command: {e}')
            raise CommandError(f'Verse assignment failed: {e}')
