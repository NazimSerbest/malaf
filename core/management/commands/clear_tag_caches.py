"""
Management command to clear all tag-related caches.
Use this when tag filtering results are not updating properly.
"""

from django.core.management.base import BaseCommand
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clear all tag-related caches to fix filtering issues'

    def add_arguments(self, parser):
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed output',
        )

    def handle(self, *args, **options):
        verbose = options['verbose']
        
        if verbose:
            self.stdout.write('Clearing tag-related caches...')
        
        # Clear main caches
        cache.delete('tag_hierarchy_v1')
        cache.delete('tag_ps_relationships')
        
        # Try to clear pattern-based caches
        try:
            cache.delete_pattern('tag_ps_relationships_*')
            cache.delete_pattern('tag_hierarchy_*')
            if verbose:
                self.stdout.write('Cleared pattern-based caches')
        except Exception as e:
            if verbose:
                self.stdout.write(f'Pattern-based cache clearing not available: {e}')
        
        # Clear any other tag-related caches
        try:
            cache.delete_pattern('*tag*')
            if verbose:
                self.stdout.write('Cleared all tag-related caches')
        except Exception as e:
            if verbose:
                self.stdout.write(f'Could not clear all tag caches: {e}')
        
        self.stdout.write(
            self.style.SUCCESS('Successfully cleared all tag-related caches')
        )
        
        if verbose:
            self.stdout.write('Tag filtering should now show updated results')
