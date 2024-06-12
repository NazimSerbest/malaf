from django.core.management.base import BaseCommand
from core.models import Tag, TagAnnotation


class Command(BaseCommand):
    help = 'Set up proper TagAnnotation records for Tag.fileable_under field'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Get all tags that have fileable_under content
        tags_with_fileable_under = Tag.objects.exclude(fileable_under__isnull=True).exclude(fileable_under='')
        
        self.stdout.write(f"Found {tags_with_fileable_under.count()} tags with fileable_under content")
        
        created_count = 0
        for tag in tags_with_fileable_under:
            fileable_under_text = tag.fileable_under.strip()
            
            # Split by comma and space, then handle multiple references
            # First split by comma, then by space for each part
            references = []
            comma_parts = [ref.strip() for ref in fileable_under_text.split(',')]
            for part in comma_parts:
                if part:
                    # Split by space and try to match multi-word tags first
                    space_parts = part.split()
                    if len(space_parts) > 1:
                        # Try to find multi-word tags first
                        for i in range(len(space_parts), 0, -1):
                            for j in range(len(space_parts) - i + 1):
                                potential_tag = ' '.join(space_parts[j:j+i])
                                if Tag.objects.filter(name=potential_tag).exists():
                                    references.append(potential_tag)
                                    # Remove the matched words from the list
                                    space_parts = space_parts[:j] + space_parts[j+i:]
                                    break
                            else:
                                continue
                            break
                        # Add remaining single words
                        references.extend([word for word in space_parts if word])
                    else:
                        references.append(part)
            
            for reference in references:
                if not reference:
                    continue
                    
                # Try to find the referenced tag by name
                try:
                    referenced_tag = Tag.objects.get(name=reference)
                    
                    # Find the position of this reference in the fileable_under text
                    start_offset = fileable_under_text.find(reference)
                    end_offset = start_offset + len(reference)
                    
                    # Create TagAnnotation linking this tag to the referenced tag
                    annotation, created = TagAnnotation.objects.get_or_create(
                        source_tag=tag,  # The tag that has the fileable_under
                        target_tag=referenced_tag,  # The tag it's filed under
                        defaults={
                            'start_offset': start_offset,
                            'end_offset': end_offset,
                            'snippet': reference
                        }
                    )
                    
                    if created:
                        created_count += 1
                        self.stdout.write(f"  Created: {tag.name} -> {referenced_tag.name}")
                    else:
                        self.stdout.write(f"  Already exists: {tag.name} -> {referenced_tag.name}")
                        
                except Tag.DoesNotExist:
                    self.stdout.write(f"  Warning: Could not find tag '{reference}' referenced by '{tag.name}'")
                except Tag.MultipleObjectsReturned:
                    self.stdout.write(f"  Warning: Multiple tags found with name '{reference}' referenced by '{tag.name}'")
        
        self.stdout.write(f"Created {created_count} new TagAnnotation records")
        
        # Show summary
        total_annotations = TagAnnotation.objects.count()
        self.stdout.write(f"Total TagAnnotation records: {total_annotations}")
        
        if dry_run:
            self.stdout.write("DRY RUN - No changes were made")
