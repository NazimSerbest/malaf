"""
Management command to test homepage stats calculation
"""
from django.core.management.base import BaseCommand
from core.services.stats_service import StatsService


class Command(BaseCommand):
    help = 'Test homepage stats calculation'

    def handle(self, *args, **options):
        """Test the stats calculation"""
        try:
            stats = StatsService.get_homepage_stats()
            
            self.stdout.write("Homepage Stats:")
            self.stdout.write("=" * 50)
            
            # Unique authors by language
            unique_authors = stats.get('unique_authors_by_language', {})
            self.stdout.write(f"Greek Authors: {unique_authors.get('Greek', 0)}")
            self.stdout.write(f"Latin Authors: {unique_authors.get('Latin', 0)}")
            
            # Annotation stats
            self.stdout.write(f"Disambiguated Annotations: {stats.get('disambiguated_annotations', 0)}")
            self.stdout.write(f"Ambiguous Annotations: {stats.get('ambiguous_annotations', 0)}")
            self.stdout.write(f"Total Annotations: {stats.get('total_annotations', 0)}")
            
            if 'error' in stats:
                self.stdout.write(
                    self.style.ERROR(f"Error in stats: {stats['error']}")
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS("Stats calculated successfully")
                )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error calculating stats: {str(e)}')
            )
