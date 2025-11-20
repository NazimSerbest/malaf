from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS
import re
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Extract clean text from PS content_text fields'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be extracted without actually doing it',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN MODE - No changes will be made')
            )
        
        try:
            self._extract_content_text_from_ps(dry_run)
            self.stdout.write(
                self.style.SUCCESS('Clean text extraction completed successfully!')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Clean text extraction failed: {str(e)}')
            )
            raise
    
    def _extract_content_text_from_ps(self, dry_run):
        """Extract clean text from PS content_text fields"""
        ps_records = PS.objects.filter(content_text__isnull=False).exclude(content_text='')
        
        self.stdout.write(f'Found {ps_records.count()} PS records with content_text')
        
        processed_count = 0
        updated_count = 0
        
        for ps in ps_records:
            if not ps.content_text:
                # Extract clean text from content_text
                content_text = self._extract_content_text(ps.content_text)
                
                if not dry_run:
                    ps.content_text = content_text
                    ps.save()
                    updated_count += 1
                
                processed_count += 1
                
                if processed_count % 100 == 0:
                    self.stdout.write(f'Processed {processed_count} records...')
        
        self.stdout.write(f'Processed {processed_count} PS records')
        if not dry_run:
            self.stdout.write(f'Updated {updated_count} PS records with content_text')
        else:
            self.stdout.write(f'Would update {updated_count} PS records with content_text')
    
    def _extract_content_text(self, content_text):
        """Extract clean text by removing all bracket markup"""
        if not content_text:
            return ""
        
        # Remove all [object=...]...[/object] patterns
        content_text = re.sub(r'\[object=[^\]]+\](.*?)\[/object\]', r'\1', content_text)
        
        # Clean up any remaining whitespace issues
        content_text = re.sub(r'\s+', ' ', content_text).strip()
        
        return content_text
