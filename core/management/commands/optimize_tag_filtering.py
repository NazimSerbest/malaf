"""
Management command to optimize tag filtering performance by creating indexes and caching.
"""
from django.core.management.base import BaseCommand
from django.db import connection
from django.core.cache import cache
from core.models import PS, UnifiedAnnotation, Tag
import time
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Optimize tag filtering performance with indexes and caching'

    def add_arguments(self, parser):
        parser.add_argument(
            '--create-indexes',
            action='store_true',
            help='Create optimized database indexes',
        )
        parser.add_argument(
            '--build-cache',
            action='store_true',
            help='Build tag-PS relationship cache',
        )
        parser.add_argument(
            '--test-performance',
            action='store_true',
            help='Test query performance improvements',
        )

    def handle(self, *args, **options):
        if options['create_indexes']:
            self.create_optimized_indexes()
        
        if options['build_cache']:
            self.build_tag_ps_cache()
        
        if options['test_performance']:
            self.test_performance()

    def create_optimized_indexes(self):
        """Create optimized indexes for tag filtering queries."""
        self.stdout.write('Creating optimized indexes...')
        
        with connection.cursor() as cursor:
            # Index for UnifiedAnnotation tag filtering
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_unified_annotation_tag_filtering 
                ON core_unifiedannotation (target_type, target_id, source_type, source_id)
            """)
            
            # Index for PS ordering (author, title, passage numbers)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ps_ordering 
                ON core_ps (author, title, passage_level1_number, passage_level2_number, passage_level3_number)
            """)
            
            # Index for PS filtering by common fields
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ps_filtering 
                ON core_ps (lang, author, title, date)
            """)
            
            # Composite index for tag-PS lookups
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ua_tag_ps_lookup 
                ON core_unifiedannotation (source_type, target_type, target_id, source_id)
            """)
        
        self.stdout.write(
            self.style.SUCCESS('Successfully created optimized indexes')
        )

    def build_tag_ps_cache(self):
        """Build cache of tag-PS relationships for faster filtering."""
        self.stdout.write('Building tag-PS relationship cache...')
        
        start_time = time.time()
        
        # Get all tags
        tags = Tag.objects.all()
        tag_ps_cache = {}
        
        for tag in tags:
            # Get PS IDs for this tag
            ps_ids = list(UnifiedAnnotation.objects.filter(
                target_type='tag',
                target_id=tag.id,
                source_type='ps'
            ).values_list('source_id', flat=True))
            
            if ps_ids:
                tag_ps_cache[tag.id] = ps_ids
        
        # Cache the relationships
        cache.set('tag_ps_relationships', tag_ps_cache, timeout=86400)  # 24 hours
        
        build_time = time.time() - start_time
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully built cache for {len(tag_ps_cache)} tags in {build_time:.2f} seconds'
            )
        )

    def test_performance(self):
        """Test query performance improvements."""
        self.stdout.write('Testing query performance...')
        
        # Test tag filtering performance
        tag = Tag.objects.filter(name='θεός').first()
        if not tag:
            self.stdout.write(self.style.ERROR('Tag θεός not found'))
            return
        
        # Test 1: Direct query (current approach)
        start_time = time.time()
        ps_ids = list(UnifiedAnnotation.objects.filter(
            target_type='tag',
            target_id=tag.id,
            source_type='ps'
        ).values_list('source_id', flat=True))
        direct_time = time.time() - start_time
        
        # Test 2: Cached approach
        start_time = time.time()
        tag_ps_cache = cache.get('tag_ps_relationships', {})
        cached_ps_ids = tag_ps_cache.get(tag.id, [])
        cached_time = time.time() - start_time
        
        # Test 3: Optimized query with proper ordering
        start_time = time.time()
        if ps_ids:
            ps_records = PS.objects.filter(
                id__in=ps_ids[:1000]  # Limit for testing
            ).order_by('author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number')
            ps_list = list(ps_records.values('id', 'author', 'title', 'passage_level1_number'))
        else:
            ps_list = []
        optimized_time = time.time() - start_time
        
        self.stdout.write(f'Direct query: {len(ps_ids)} records in {direct_time:.3f}s')
        self.stdout.write(f'Cached query: {len(cached_ps_ids)} records in {cached_time:.3f}s')
        self.stdout.write(f'Optimized query: {len(ps_list)} records in {optimized_time:.3f}s')
        
        if cached_time < direct_time:
            improvement = ((direct_time - cached_time) / direct_time) * 100
            self.stdout.write(
                self.style.SUCCESS(f'Cache improvement: {improvement:.1f}% faster')
            )
