from django.core.management.base import BaseCommand
from core.models import UnifiedAnnotation, Tag, PS


class Command(BaseCommand):
    help = 'Clean up incorrect UnifiedAnnotation records that link Tag records to PS records'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find UnifiedAnnotation records where tag is a Tag object and text_record is a PS object
        # These are incorrect - Tag.fileable_under should only contain Tag references
        incorrect_annotations = UnifiedAnnotation.objects.filter(
            tag__isnull=False,  # tag field is set
            text_record__isnull=False  # text_record field is set
        )
        
        self.stdout.write(f"Found {incorrect_annotations.count()} UnifiedAnnotation records")
        
        # Check which ones are incorrect (tag is Tag, text_record is PS)
        to_delete = []
        for annotation in incorrect_annotations:
            # Check if tag is a Tag object and text_record is a PS object
            if hasattr(annotation.tag, 'code') and hasattr(annotation.text_record, 'name'):
                # This is a Tag -> PS annotation, which is incorrect
                to_delete.append(annotation)
                self.stdout.write(f"  Incorrect: Tag '{annotation.tag.name}' -> PS '{annotation.text_record.name}'")
        
        self.stdout.write(f"Found {len(to_delete)} incorrect annotations to delete")
        
        if dry_run:
            self.stdout.write("DRY RUN - No changes will be made")
        else:
            # Delete the incorrect annotations
            for annotation in to_delete:
                annotation.delete()
            self.stdout.write(f"Deleted {len(to_delete)} incorrect annotations")
        
        # Also check for any remaining UnifiedAnnotation records that might be orphaned
        remaining = UnifiedAnnotation.objects.count()
        self.stdout.write(f"Remaining UnifiedAnnotation records: {remaining}")
