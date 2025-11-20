from django.core.management.base import BaseCommand
from core.models import QU
import re


class Command(BaseCommand):
    help = 'Clean QU.Answer field by removing old bracket markup and #Tags: sections'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find QU records that still have bracket markup
        qu_records = QU.objects.filter(answer__icontains='[object=')
        
        self.stdout.write(f"Found {qu_records.count()} QU records with bracket markup")
        
        if dry_run:
            self.stdout.write("DRY RUN - No changes will be made")
        
        updated_count = 0
        
        for qu in qu_records:
            original_answer = qu.answer
            clean_answer = self._clean_answer_content(original_answer)
            
            # Skip if the cleaned answer would be empty (due to database constraint)
            if not clean_answer.strip():
                self.stdout.write(f"QU '{qu.name}': SKIPPED (would become empty)")
                self.stdout.write(f"  Original: {original_answer[:100]}...")
                self.stdout.write("")
                continue
            
            if clean_answer != original_answer:
                self.stdout.write(f"QU '{qu.name}':")
                self.stdout.write(f"  Original: {original_answer[:100]}...")
                self.stdout.write(f"  Cleaned:  {clean_answer[:100]}...")
                self.stdout.write("")
                
                if not dry_run:
                    qu.answer = clean_answer
                    qu.save()
                    updated_count += 1
        
        if dry_run:
            self.stdout.write(f"Would update {updated_count} QU records")
        else:
            self.stdout.write(f"Updated {updated_count} QU records")
    
    def _clean_answer_content(self, answer_text):
        """Remove bracket markup and #Tags: sections from answer text"""
        if not answer_text:
            return answer_text
        
        # Remove [object=...]...[/object] patterns
        # This regex matches [object=anything]content[/object] with any content inside
        answer_text = re.sub(r'\[object=[^\]]+\][^[]*?\[/object\]', '', answer_text)
        
        # Remove #Tags: sections (including the header and any content after it)
        # This regex matches #Tags: and everything after it until the end
        answer_text = re.sub(r'#Tags:.*$', '', answer_text, flags=re.MULTILINE | re.DOTALL)
        
        # Clean up any extra whitespace and newlines
        answer_text = re.sub(r'\n+', '\n', answer_text)  # Replace multiple newlines with single
        answer_text = answer_text.strip()
        
        return answer_text
