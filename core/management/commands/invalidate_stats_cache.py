"""
Management command to manually invalidate the homepage stats cache
"""
from django.core.management.base import BaseCommand
from core.services.stats_service import StatsService


class Command(BaseCommand):
    help = 'Invalidate the homepage stats cache'

    def handle(self, *args, **options):
        """Invalidate the stats cache"""
        try:
            StatsService.invalidate_cache()
            self.stdout.write(
                self.style.SUCCESS('Successfully invalidated homepage stats cache')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error invalidating cache: {str(e)}')
            )
