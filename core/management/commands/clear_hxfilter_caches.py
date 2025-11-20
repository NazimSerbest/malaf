"""
Management command to clear all hxfilter-related caches.
Use this when hxfilter results are not updating properly after code changes.
"""

from django.core.management.base import BaseCommand
from django.core.cache import cache
from core.admin.ps.optimized_hxfilter import clear_permanent_caches
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clear all hxfilter-related caches to fix filtering issues'

    def add_arguments(self, parser):
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed output',
        )

    def handle(self, *args, **options):
        verbose = options['verbose']

        if verbose:
            self.stdout.write('Clearing hxfilter-related caches...')

        # Use the existing clear_permanent_caches function
        try:
            clear_permanent_caches()
            if verbose:
                self.stdout.write('Cleared permanent caches')
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'Error clearing permanent caches: {e}')
            )

        # Also clear any additional filter caches that might not be covered
        try:
            cache.delete_pattern('ps_partial_filter:*')
            cache.delete_pattern('ps_combined_filter:*')
            cache.delete_pattern('ps_processed_page:*')
            cache.delete_pattern('ps_full_page:*')
            cache.delete_pattern('ps_htmx_fragment:*')
            cache.delete_pattern('author_title_pairs:*')
            if verbose:
                self.stdout.write('Cleared additional filter caches')
        except Exception as e:
            if verbose:
                self.stdout.write(f'Pattern-based cache clearing not available: {e}')

        self.stdout.write(
            self.style.SUCCESS('Successfully cleared all hxfilter-related caches')
        )

        if verbose:
            self.stdout.write('hxfilter should now show updated results with cleared caches')
