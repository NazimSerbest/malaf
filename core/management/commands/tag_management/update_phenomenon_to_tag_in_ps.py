from django.core.management.base import BaseCommand
from core.models import PS
import re

class Command(BaseCommand):
    help = 'Update all instances of "Phenomenon" and "phenomenon" in content_text field of PS records to "Tag"'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        ps_records = PS.objects.all()
        updated_count = 0
        self.stdout.write(f"Found {ps_records.count()} PS records to check...")
        for ps in ps_records:
            if ps.content_text:
                original_value = ps.content_text
                updated_value = re.sub(
                    r'phenomenon',
                    'Tag',
                    original_value,
                    flags=re.IGNORECASE
                )
                if updated_value != original_value:
                    if dry_run:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Would update PS {ps.id}: '...{original_value[:40]}...' -> '...{updated_value[:40]}...'"
                            )
                        )
                    else:
                        ps.content_text = updated_value
                        ps.save()
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Updated PS {ps.id}: '...{original_value[:40]}...' -> '...{updated_value[:40]}...'"
                            )
                        )
                    updated_count += 1
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"DRY RUN: Would update {updated_count} PS records"
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully updated {updated_count} PS records"
                )
            ) 