from django.core.management.base import BaseCommand
from core.models import Tag, PS, QU


class Command(BaseCommand):
    help = 'Update all instances of the old yellow color #FFFF00 to the new golden yellow #FFD700'

    def handle(self, *args, **options):
        # Update Tag model
        tag_count = Tag.objects.filter(rgb='#FFFF00').update(rgb='#FFD700')
        self.stdout.write(f'Updated {tag_count} Tag records from #FFFF00 to #FFD700')
        
        # Update PS model (if it has rgb field)
        try:
            ps_count = PS.objects.filter(rgb='#FFFF00').update(rgb='#FFD700')
            self.stdout.write(f'Updated {ps_count} PS records from #FFFF00 to #FFD700')
        except:
            self.stdout.write('PS model does not have rgb field or no updates needed')
        
        # Update QU model (if it has rgb field)
        try:
            qu_count = QU.objects.filter(rgb='#FFFF00').update(rgb='#FFD700')
            self.stdout.write(f'Updated {qu_count} QU records from #FFFF00 to #FFD700')
        except:
            self.stdout.write('QU model does not have rgb field or no updates needed')
        
        self.stdout.write(
            self.style.SUCCESS('Successfully updated yellow color from #FFFF00 to #FFD700')
        ) 