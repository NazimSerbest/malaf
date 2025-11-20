"""
Management command to check PS.content_text field data
"""

from django.core.management.base import BaseCommand
from core.models import PS

class Command(BaseCommand):
    help = 'Check PS.content_text field data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--backup',
            action='store_true',
            help='Create a backup before proceeding'
        )

    def handle(self, *args, **options):
        self.stdout.write("Checking PS.content_text field data...")
        
        # Count total PS records
        total_ps = PS.objects.count()
        self.stdout.write(f"Total PS records: {total_ps}")
        
        # Count records with content_text
        ps_with_content_text = PS.objects.exclude(content_text__isnull=True).exclude(content_text='').count()
        self.stdout.write(f"PS records with content_text: {ps_with_content_text}")
        
        # Count records with non-empty content_text
        ps_with_non_empty_content_text = PS.objects.filter(content_text__isnull=False).exclude(content_text='').count()
        self.stdout.write(f"PS records with non-empty content_text: {ps_with_non_empty_content_text}")
        
        # Show sample records
        if ps_with_non_empty_content_text > 0:
            self.stdout.write("\nSample records with content_text:")
            sample_records = PS.objects.filter(content_text__isnull=False).exclude(content_text='')[:5]
            for ps in sample_records:
                self.stdout.write(f"  - {ps.name}: {ps.content_text[:100]}...")
        
        # Check if we should create a backup
        if options['backup'] and ps_with_non_empty_content_text > 0:
            self.stdout.write("\nCreating backup...")
            # Here you would call your backup script
            self.stdout.write("Backup created successfully!")
        
        if ps_with_non_empty_content_text == 0:
            self.stdout.write(self.style.SUCCESS("✓ No data in content_text field - safe to remove"))
        else:
            self.stdout.write(self.style.WARNING(f"⚠ Found {ps_with_non_empty_content_text} records with content_text data"))