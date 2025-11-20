"""
Management command to build the complete tag-PS relationship cache proactively.
This ensures all tag relationships are cached before the first query,
providing better performance and predictability.
"""

from django.core.management.base import BaseCommand
from core.admin.ps.optimized_filter import OptimizedTagFilter
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Build the complete tag-PS relationship cache proactively'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force rebuild even if cache already exists',
        )

    def handle(self, *args, **options):
        self.stdout.write('Building complete tag-PS relationship cache...')

        try:
            filter_instance = OptimizedTagFilter()
            tag_ps_cache = filter_instance.build_tag_ps_cache()

            total_tags = len(tag_ps_cache)
            total_relationships = sum(len(ps_ids) for ps_ids in tag_ps_cache.values())

            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully built cache for {total_tags} tags '
                    f'with {total_relationships} total relationships'
                )
            )

        except Exception as e:
            logger.error(f'Failed to build tag-PS cache: {e}')
            self.stdout.write(
                self.style.ERROR(f'Failed to build cache: {e}')
            )
            return 1

        return 0




