import csv
import os
import sys
import re
from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import timezone
from core.models import PS, Tag, QU

# Increase CSV field size limit to handle large text fields
csv.field_size_limit(sys.maxsize)

class Command(BaseCommand):
    help = 'Export PS, Tag, and QU data to CSV files without hyperlinks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            type=str,
            default='exports',
            help='Output directory for CSV files (default: exports)'
        )
        parser.add_argument(
            '--include-id',
            action='store_true',
            help='Include ID column in export'
        )

    def handle(self, *args, **options):
        output_dir = options['output_dir']
        include_id = options['include_id']
        
        # Create output directory if it doesn't exist
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            self.stdout.write(f'Created output directory: {output_dir}')
        
        # Generate timestamp for file names
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        
        # Export PS data without hyperlinks
        ps_file = os.path.join(output_dir, f'PS_no_hyperlinks_{timestamp}.csv')
        self.export_ps_without_hyperlinks(ps_file, include_id)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported PS data without hyperlinks to {ps_file}')
        )
        
        # Export Tag data
        tag_file = os.path.join(output_dir, f'Tag_{timestamp}.csv')
        self.export_tag(tag_file, include_id)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported Tag data to {tag_file}')
        )
        
        # Export QU data without hyperlinks
        qu_file = os.path.join(output_dir, f'QU_no_hyperlinks_{timestamp}.csv')
        self.export_qu_without_hyperlinks(qu_file, include_id)
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported QU data without hyperlinks to {qu_file}')
        )
        
        self.stdout.write(
            self.style.SUCCESS('All exports without hyperlinks completed successfully!')
        )

    def remove_hyperlinks(self, text):
        """Remove hyperlinks from text while preserving the link text"""
        if not text:
            return text
        
        # Pattern to match hyperlinks: <a href="...">text</a>
        # This will replace the entire hyperlink with just the text content
        pattern = r'<a\s+href="[^"]*"[^>]*>(.*?)</a>'
        return re.sub(pattern, r'\1', text, flags=re.IGNORECASE | re.DOTALL)

    def export_ps_without_hyperlinks(self, filename, include_id):
        """Export PS data to CSV without hyperlinks"""
        fieldnames = ['name', 'content_text', 'name_sort', 'editions', 'translations', 'commentaries']
        if include_id:
            fieldnames.insert(0, 'id')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for ps in PS.objects.all():
                row = {
                    'name': ps.name,
                    'content_text': self.remove_hyperlinks(ps.content_text) if ps.content_text else '',
                    'name_sort': ps.name_sort or '',
                    'editions': self.remove_hyperlinks(ps.editions) if ps.editions else '',
                    'translations': self.remove_hyperlinks(ps.translations) if ps.translations else '',
                    'commentaries': self.remove_hyperlinks(ps.commentaries) if ps.commentaries else ''
                }
                if include_id:
                    row['id'] = ps.id
                writer.writerow(row)

    def export_tag(self, filename, include_id):
        """Export Tag data to CSV"""
        fieldnames = ['code', 'name', 'fileable_under', 'rgb', 'url']
        if include_id:
            fieldnames.insert(0, 'id')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for tag in Tag.objects.all():
                row = {
                    'code': tag.code,
                    'name': tag.name,
                    'fileable_under': tag.fileable_under or '',
                    'rgb': tag.rgb or '',
                    'url': tag.url or ''
                }
                if include_id:
                    row['id'] = tag.id
                writer.writerow(row)

    def export_qu_without_hyperlinks(self, filename, include_id):
        """Export QU data to CSV without hyperlinks"""
        fieldnames = ['name', 'answer']
        if include_id:
            fieldnames.insert(0, 'id')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for qu in QU.objects.all():
                row = {
                    'name': qu.name,
                    'answer': self.remove_hyperlinks(qu.answer) if qu.answer else ''
                }
                if include_id:
                    row['id'] = qu.id
                writer.writerow(row)
