import csv
import os
import sys
from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone
from core.models import PS, Tag, QU

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)

class Command(BaseCommand):
    help = 'Export PS, Tag, and QU data to CSV files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            type=str,
            default='exports',
            help='Output directory for CSV files (default: exports)'
        )

    def handle(self, *args, **options):
        output_dir = options['output_dir']
        
        # Create output directory if it doesn't exist
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            self.stdout.write(f'Created output directory: {output_dir}')
        
        # Generate timestamp for file names
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        
        # Export PS data
        ps_file = os.path.join(output_dir, f'PS_{timestamp}.csv')
        self.export_ps(ps_file)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported PS data to {ps_file}')
        )
        
        # Export Tag data
        tag_file = os.path.join(output_dir, f'Tag_{timestamp}.csv')
        self.export_tag(tag_file)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported Tag data to {tag_file}')
        )
        
        # Export QU data
        qu_file = os.path.join(output_dir, f'QU_{timestamp}.csv')
        self.export_qu(qu_file)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported QU data to {qu_file}')
        )
        
        self.stdout.write(
            self.style.SUCCESS('All exports completed successfully!')
        )

    def export_ps(self, filename):
        """Export PS data to CSV"""
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['name', 'content_text', 'name_sort', 'editions', 'translations', 'commentaries']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for ps in PS.objects.all():
                writer.writerow({
                    'name': ps.name,
                    'content_text': ps.content_text or '',
                    'name_sort': ps.name_sort or '',
                    'editions': ps.editions or '',
                    'translations': ps.translations or '',
                    'commentaries': ps.commentaries or ''
                })

    def export_tag(self, filename):
        """Export Tag data to CSV"""
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['code', 'name', 'fileable_under', 'rgb', 'url']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for tag in Tag.objects.all():
                writer.writerow({
                    'code': tag.code,
                    'name': tag.name,
                    'fileable_under': tag.fileable_under or '',
                    'rgb': tag.rgb or '',
                    'url': tag.url or ''
                })

    def export_qu(self, filename):
        """Export QU data to CSV"""
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['name', 'answer']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for qu in QU.objects.all():
                writer.writerow({
                    'name': qu.name,
                    'answer': qu.answer or ''
                }) 