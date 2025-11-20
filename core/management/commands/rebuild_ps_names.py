from django.core.management.base import BaseCommand
from core.models import PS


class Command(BaseCommand):
    help = "Rebuild PS.name for all records using the current generate_name logic"

    def handle(self, *args, **options):
        updated = 0
        total = 0
        for ps in PS.objects.all().only('id', 'name', 'author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number'):
            total += 1
            new_name = ps.generate_name()
            if ps.name != new_name:
                ps.name = new_name
                ps.save(update_fields=['name'])
                updated += 1
        self.stdout.write(self.style.SUCCESS(f"Rebuilt names for {updated} of {total} PS records."))


