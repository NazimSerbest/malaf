from django.core.management.base import BaseCommand
from django.core.cache import cache


class Command(BaseCommand):
    help = 'Clear the cached unique rows table for PS model'

    def add_arguments(self, parser):
        parser.add_argument(
            '--rebuild',
            action='store_true',
            help='Rebuild the cache after clearing it',
        )

    def handle(self, *args, **options):
        # Clear all possible cache keys for unique rows
        cache_keys = [
            'ps_unique_rows_table',
            'ps_unique_rows_table_author_asc',
            'ps_unique_rows_table_author_desc', 
            'ps_unique_rows_table_date_asc',
            'ps_unique_rows_table_date_desc'
        ]
        
        # Clear the cache
        for cache_key in cache_keys:
            cache.delete(cache_key)
        self.stdout.write(
            self.style.SUCCESS('Successfully cleared unique rows cache (all sort combinations)')
        )
        
        if options['rebuild']:
            self.stdout.write('Rebuilding cache...')
            # Import here to avoid circular imports
            from core.admin.ps.admin import PSAdmin
            from core.models import PS
            from django.test import RequestFactory
            
            # Create a proper request using Django's RequestFactory
            factory = RequestFactory()
            request = factory.get('/admin/core/ps/hxfilter-with-tags/?_list_per_page=25')
            
            admin = PSAdmin(PS, None)
            try:
                admin.hxfilter_ps_with_tags(request)
                self.stdout.write(
                    self.style.SUCCESS('Successfully rebuilt unique rows cache')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Failed to rebuild cache: {e}')
                )
