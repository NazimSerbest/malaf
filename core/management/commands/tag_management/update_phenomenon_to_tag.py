from django.core.management.base import BaseCommand
from core.models import Tag
import re


class Command(BaseCommand):
    help = 'Update all instances of "Phenomenon" and "phenomenon" in fileable_under field to "Tag"'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Get all Tag records
        tags = Tag.objects.all()
        updated_count = 0
        
        self.stdout.write(f"Found {tags.count()} Tag records to check...")
        
        for tag in tags:
            if tag.fileable_under:
                original_value = tag.fileable_under
                
                # Replace both "Phenomenon" and "phenomenon" with "Tag"
                # Use case-insensitive replacement
                updated_value = re.sub(
                    r'phenomenon', 
                    'tag', 
                    original_value, 
                    flags=re.IGNORECASE
                )
                
                # If the value changed, update it
                if updated_value != original_value:
                    if dry_run:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Would update Tag {tag.code}: "
                                f"'{original_value}' -> '{updated_value}'"
                            )
                        )
                    else:
                        tag.fileable_under = updated_value
                        tag.save()
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Updated Tag {tag.code}: "
                                f"'{original_value}' -> '{updated_value}'"
                            )
                        )
                    updated_count += 1
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"DRY RUN: Would update {updated_count} Tag records"
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully updated {updated_count} Tag records"
                )
            ) 