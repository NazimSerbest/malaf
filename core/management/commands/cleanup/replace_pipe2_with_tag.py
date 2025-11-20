from django.core.management.base import BaseCommand
from core.models import PS
from django.db import transaction


class Command(BaseCommand):
    help = 'Replace all instances of "|2" with "|Tag" in the content_text column of PS table'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find all PS records that contain "|2" in content_text
        ps_records = PS.objects.filter(content_text__contains='|2')
        
        if not ps_records.exists():
            self.stdout.write(
                self.style.WARNING('No PS records found containing "|2" in content_text')
            )
            return
        
        self.stdout.write(f'Found {ps_records.count()} PS records containing "|2" in content_text')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No changes will be made'))
            self.stdout.write('Records that would be updated:')
            for ps in ps_records:
                old_text = ps.content_text
                new_text = old_text.replace('|2', '|Tag')
                self.stdout.write(f'PS ID {ps.id} ({ps.name}):')
                self.stdout.write(f'  Old: {old_text[:100]}{"..." if len(old_text) > 100 else ""}')
                self.stdout.write(f'  New: {new_text[:100]}{"..." if len(new_text) > 100 else ""}')
                self.stdout.write('')
        else:
            # Perform the replacement
            updated_count = 0
            with transaction.atomic():
                for ps in ps_records:
                    old_text = ps.content_text
                    new_text = old_text.replace('|2', '|Tag')
                    ps.content_text = new_text
                    ps.save(update_fields=['content_text'])
                    updated_count += 1
                    
                    self.stdout.write(f'Updated PS ID {ps.id} ({ps.name})')
            
            self.stdout.write(
                self.style.SUCCESS(f'Successfully updated {updated_count} PS records')
            ) 