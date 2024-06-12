"""
Management command to set up optimized filtering system.
"""
from django.core.management.base import BaseCommand
from django.core.cache import cache
from core.admin.ps.optimized_filter import OptimizedTagFilter
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Set up optimized filtering system with indexes and caching'

    def handle(self, *args, **options):
        self.stdout.write('Setting up optimized filtering system...')
        
        # Create optimized filter instance
        optimized_filter = OptimizedTagFilter()
        
        # Build tag-PS relationship cache
        self.stdout.write('Building tag-PS relationship cache...')
        tag_ps_cache = optimized_filter.build_tag_ps_cache()
        
        # Test the cache
        self.stdout.write('Testing cache performance...')
        import time
        test_tag_ids = [431]  # θεός tag
        start_time = time.time()
        ps_ids = optimized_filter.get_tag_ps_relationships(test_tag_ids)
        cache_time = time.time() - start_time
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Cache setup complete! Found {len(ps_ids)} PS records for test tag in {cache_time:.3f}s'
            )
        )
        
        # Show cache statistics
        cache_stats = cache.get('tag_ps_relationships', {})
        self.stdout.write(f'Cached relationships for {len(cache_stats)} tags')
        
        # Show some examples
        if cache_stats:
            sample_tags = list(cache_stats.items())[:3]
            for tag_id, ps_ids in sample_tags:
                self.stdout.write(f'  Tag {tag_id}: {len(ps_ids)} PS records')
