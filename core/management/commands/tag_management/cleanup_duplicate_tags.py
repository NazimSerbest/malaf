from django.core.management.base import BaseCommand
from django.contrib import admin
from core.admin import CustomAdminSite


class Command(BaseCommand):
    help = 'Clean up duplicate tags in PS records to fix broken hyperlinks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )
        parser.add_argument(
            '--ps-name',
            type=str,
            help='Clean up only a specific PS record by name',
        )

    def handle(self, *args, **options):
        from core.models import PS
        from core.admin import CustomAdminSite
        
        admin_site = CustomAdminSite()
        
        if options['ps_name']:
            # Clean up specific PS record
            try:
                ps = PS.objects.get(name=options['ps_name'])
                self.stdout.write(f"Cleaning up duplicate tags in PS: {ps.name}")
                
                if not ps.content_text:
                    self.stdout.write(self.style.WARNING("PS record has no content_text"))
                    return
                
                if options['dry_run']:
                    cleaned_text, changes_made = admin_site.cleanup_duplicate_tags_in_text(ps.content_text)
                    if changes_made:
                        self.stdout.write(self.style.SUCCESS(f"Would clean up duplicate tags in PS {ps.name}"))
                        self.stdout.write(f"Original: {ps.content_text}")
                        self.stdout.write(f"Cleaned:  {cleaned_text}")
                    else:
                        self.stdout.write(self.style.WARNING(f"No duplicate tags found in PS {ps.name}"))
                else:
                    original_text = ps.content_text
                    cleaned_text, changes_made = admin_site.cleanup_duplicate_tags_in_text(ps.content_text)
                    if changes_made:
                        ps.content_text = cleaned_text
                        ps.save()
                        self.stdout.write(self.style.SUCCESS(f"Cleaned up duplicate tags in PS {ps.name}"))
                        self.stdout.write(f"Original: {original_text}")
                        self.stdout.write(f"Cleaned:  {cleaned_text}")
                    else:
                        self.stdout.write(self.style.WARNING(f"No duplicate tags found in PS {ps.name}"))
                        
            except PS.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"PS record with name '{options['ps_name']}' not found"))
                return
        else:
            # Clean up all PS records
            if options['dry_run']:
                self.stdout.write("DRY RUN - No changes will be made")
                self.stdout.write("Scanning for duplicate tags...")
                
                total_records = 0
                would_clean = 0
                
                for ps in PS.objects.all():
                    total_records += 1
                    if ps.content_text:
                        cleaned_text, changes_made = admin_site.cleanup_duplicate_tags_in_text(ps.content_text)
                        if changes_made:
                            would_clean += 1
                            self.stdout.write(f"Would clean PS {ps.name}")
                
                self.stdout.write(self.style.SUCCESS(f"Found {would_clean} PS records with duplicate tags out of {total_records} total records"))
                
            else:
                self.stdout.write("Cleaning up duplicate tags in all PS records...")
                summary = admin_site.cleanup_all_duplicate_tags()
                
                self.stdout.write(self.style.SUCCESS(
                    f"Cleanup completed: {summary['cleaned_records']} records cleaned out of {summary['total_records']} total records"
                ))
                
                if summary['cleaned_records'] > 0:
                    self.stdout.write(self.style.SUCCESS(f"Fixed {summary['total_changes']} duplicate tag issues"))
                else:
                    self.stdout.write(self.style.WARNING("No duplicate tags found"))
