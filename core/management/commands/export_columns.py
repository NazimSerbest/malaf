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
    help = 'Export specific columns from PS, Tag, and QU data to CSV files'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            type=str,
            default='exports',
            help='Output directory for CSV files (default: exports)'
        )
        parser.add_argument(
            '--model',
            type=str,
            choices=['ps', 'tag', 'qu', 'all'],
            default='all',
            help='Model to export (default: all)'
        )
        parser.add_argument(
            '--columns',
            type=str,
            help='Comma-separated list of columns to export'
        )
        parser.add_argument(
            '--include-id',
            action='store_true',
            help='Include ID column in export'
        )

    def handle(self, *args, **options):
        output_dir = options['output_dir']
        model = options['model']
        columns = options['columns']
        include_id = options['include_id']
        
        # Create output directory if it doesn't exist
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            self.stdout.write(f'Created output directory: {output_dir}')
        
        # Generate timestamp for file names
        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        
        # Parse columns
        column_list = []
        if columns:
            column_list = [col.strip() for col in columns.split(',')]
        
        # Export based on model selection
        if model in ['ps', 'all']:
            self.export_ps_columns(output_dir, timestamp, column_list, include_id)
        
        if model in ['tag', 'all']:
            self.export_tag_columns(output_dir, timestamp, column_list, include_id)
        
        if model in ['qu', 'all']:
            self.export_qu_columns(output_dir, timestamp, column_list, include_id)
        
        self.stdout.write(
            self.style.SUCCESS('Column export completed successfully!')
        )

    def export_ps_columns(self, output_dir, timestamp, columns, include_id):
        """Export specific columns from PS model"""
        # Define available columns for PS
        available_columns = ['name', 'name_sort', 'content_text', 'editions', 'translations', 'commentaries']
        if include_id:
            available_columns.insert(0, 'id')
        
        # Filter columns
        export_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    export_columns.append(col)
        else:
            export_columns = available_columns
        
        if not export_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for PS export'))
            return
        
        filename = os.path.join(output_dir, f'PS_columns_{timestamp}.csv')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=export_columns)
            writer.writeheader()
            
            for ps in PS.objects.all():
                row = {}
                for col in export_columns:
                    value = getattr(ps, col)
                    row[col] = value if value is not None else ''
                writer.writerow(row)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported PS columns {export_columns} to {filename}')
        )

    def export_tag_columns(self, output_dir, timestamp, columns, include_id):
        """Export specific columns from Tag model"""
        # Define available columns for Tag
        available_columns = ['code', 'name', 'fileable_under', 'rgb', 'url']
        if include_id:
            available_columns.insert(0, 'id')
        
        # Filter columns
        export_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    export_columns.append(col)
        else:
            export_columns = available_columns
        
        if not export_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for Tag export'))
            return
        
        filename = os.path.join(output_dir, f'Tag_columns_{timestamp}.csv')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=export_columns)
            writer.writeheader()
            
            for tag in Tag.objects.all():
                row = {}
                for col in export_columns:
                    value = getattr(tag, col)
                    row[col] = value if value is not None else ''
                writer.writerow(row)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported Tag columns {export_columns} to {filename}')
        )

    def export_qu_columns(self, output_dir, timestamp, columns, include_id):
        """Export specific columns from QU model"""
        # Define available columns for QU
        available_columns = ['name', 'answer']
        if include_id:
            available_columns.insert(0, 'id')
        
        # Filter columns
        export_columns = []
        if columns:
            for col in columns:
                if col in available_columns:
                    export_columns.append(col)
        else:
            export_columns = available_columns
        
        if not export_columns:
            self.stdout.write(self.style.WARNING('No valid columns specified for QU export'))
            return
        
        filename = os.path.join(output_dir, f'QU_columns_{timestamp}.csv')
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=export_columns)
            writer.writeheader()
            
            for qu in QU.objects.all():
                row = {}
                for col in export_columns:
                    value = getattr(qu, col)
                    row[col] = value if value is not None else ''
                writer.writerow(row)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully exported QU columns {export_columns} to {filename}')
        ) 