import re
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import QU, Tag


class Command(BaseCommand):
    help = 'Update legacy hyperlink format to new format in QU Answer fields'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip confirmation prompts',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        force = options['force']
        
        self.stdout.write("🔍 Scanning QU records for legacy hyperlinks...")
        
        # Find all QU records with answer content
        qu_records = QU.objects.filter(answer__isnull=False).exclude(answer='')
        
        legacy_pattern = r'\[object=tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        records_to_update = []
        
        for qu in qu_records:
            matches = re.findall(legacy_pattern, qu.answer)
            if matches:
                records_to_update.append((qu, matches))
        
        if not records_to_update:
            self.stdout.write(self.style.SUCCESS("✅ No legacy hyperlinks found in QU records"))
            return
        
        self.stdout.write(f"📊 Found {len(records_to_update)} QU records with legacy hyperlinks")
        
        # Show sample changes
        self.stdout.write("\n📋 Sample changes:")
        for i, (qu, matches) in enumerate(records_to_update[:3]):
            self.stdout.write(f"  QU ID {qu.id} ({qu.name}):")
            for legacy_code, instance, snippet in matches[:2]:  # Show first 2 matches
                try:
                    tag = Tag.objects.get(name=snippet)
                    new_code = f"00{tag.name}"
                    self.stdout.write(f"    [object=tag_{legacy_code}_{instance}]{snippet}[/object]")
                    self.stdout.write(f"    → [object=tag_{new_code}_{instance}]{snippet}[/object]")
                except Tag.DoesNotExist:
                    self.stdout.write(f"    ⚠️  Tag '{snippet}' not found - will keep legacy format")
        
        if len(records_to_update) > 3:
            self.stdout.write(f"    ... and {len(records_to_update) - 3} more records")
        
        if dry_run:
            self.stdout.write(self.style.WARNING("\n🔍 DRY RUN - No changes will be made"))
            return
        
        # Confirm before proceeding
        if not force:
            self.stdout.write("\n⚠️  This will update legacy hyperlinks in QU Answer fields")
            response = input("Type 'YES' to proceed: ")
            if response != 'YES':
                self.stdout.write("❌ Operation cancelled")
                return
        
        # Perform the updates
        self.stdout.write("\n🔄 Updating legacy hyperlinks...")
        updated_count = 0
        
        with transaction.atomic():
            for qu, matches in records_to_update:
                original_answer = qu.answer
                updated_answer = original_answer
                
                for legacy_code, instance, snippet in matches:
                    try:
                        # Try to find tag by name first (since snippet = TagName for QU)
                        tag = Tag.objects.get(name=snippet)
                        new_code = f"00{tag.name}"
                        old_pattern = f'[object=tag_{legacy_code}_{instance}]{snippet}[/object]'
                        new_pattern = f'[object=tag_{new_code}_{instance}]{snippet}[/object]'
                        updated_answer = updated_answer.replace(old_pattern, new_pattern)
                    except Tag.DoesNotExist:
                        # If not found by name, try by legacy code
                        try:
                            tag = Tag.objects.get(id=legacy_code)
                            new_code = f"00{tag.name}"
                            old_pattern = f'[object=tag_{legacy_code}_{instance}]{snippet}[/object]'
                            new_pattern = f'[object=tag_{new_code}_{instance}]{snippet}[/object]'
                            updated_answer = updated_answer.replace(old_pattern, new_pattern)
                        except Tag.DoesNotExist:
                            self.stdout.write(f"  ⚠️  Tag not found for legacy code '{legacy_code}' or name '{snippet}' in QU {qu.id}")
                            continue
                
                if updated_answer != original_answer:
                    qu.answer = updated_answer
                    qu.save()
                    updated_count += 1
                    self.stdout.write(f"  ✅ Updated QU {qu.id} ({qu.name})")
        
        self.stdout.write(self.style.SUCCESS(f"\n✅ Successfully updated {updated_count} QU records"))
        self.stdout.write("🎉 Legacy hyperlink conversion completed!")
