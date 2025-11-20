"""
Stats Service for calculating and caching homepage statistics
"""
import logging
from typing import Dict, Any
from django.core.cache import cache
from django.db.models import Count, Q
from core.models import PS, UnifiedAnnotation

logger = logging.getLogger(__name__)


class StatsService:
    """Service for calculating and caching homepage statistics"""
    
    CACHE_KEY_PREFIX = 'homepage_stats'
    CACHE_TIMEOUT = 3600  # 1 hour
    
    @classmethod
    def get_homepage_stats(cls) -> Dict[str, Any]:
        """
        Get cached homepage statistics or calculate and cache them
        """
        cache_key = f"{cls.CACHE_KEY_PREFIX}_main"
        cached_stats = cache.get(cache_key)
        
        if cached_stats is not None:
            logger.debug("Returning cached homepage stats")
            return cached_stats
        
        logger.info("Calculating homepage stats (cache miss)")
        stats = cls._calculate_stats()
        
        # Cache the results
        cache.set(cache_key, stats, cls.CACHE_TIMEOUT)
        logger.info(f"Cached homepage stats: {stats}")
        
        return stats
    
    @classmethod
    def _calculate_stats(cls) -> Dict[str, Any]:
        """
        Calculate all homepage statistics
        """
        try:
            # 1. Unique authors per language in core_ps
            unique_authors_by_lang = cls._get_unique_authors_by_language()
            
            # 2. Disambiguated annotations (empty ambiguity field)
            disambiguated_count = cls._get_disambiguated_annotations_count()
            
            # 3. Ambiguous annotations (non-empty ambiguity field)
            ambiguous_count = cls._get_ambiguous_annotations_count()
            
            stats = {
                'unique_authors_by_language': unique_authors_by_lang,
                'disambiguated_annotations': disambiguated_count,
                'ambiguous_annotations': ambiguous_count,
                'total_annotations': disambiguated_count + ambiguous_count,
            }
            
            logger.info(f"Calculated stats: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating homepage stats: {str(e)}")
            return {
                'unique_authors_by_language': {},
                'disambiguated_annotations': 0,
                'ambiguous_annotations': 0,
                'total_annotations': 0,
                'error': str(e)
            }
    
    @classmethod
    def _get_unique_authors_by_language(cls) -> Dict[str, int]:
        """
        Get count of unique authors per language in core_ps
        Currently supports Greek and Latin
        """
        try:
            # Get unique authors per language
            lang_author_counts = PS.objects.filter(
                author__isnull=False,
                lang__in=['Greek', 'Latin']  # Based on the requirement
            ).values('lang').annotate(
                unique_authors=Count('author', distinct=True)
            ).order_by('lang')
            
            result = {}
            for item in lang_author_counts:
                result[item['lang']] = item['unique_authors']
            
            # Ensure we have entries for Greek and Latin even if 0
            if 'Greek' not in result:
                result['Greek'] = 0
            if 'Latin' not in result:
                result['Latin'] = 0
                
            return result
            
        except Exception as e:
            logger.error(f"Error calculating unique authors by language: {str(e)}")
            return {'Greek': 0, 'Latin': 0}
    
    @classmethod
    def _get_disambiguated_annotations_count(cls) -> int:
        """
        Get count of UnifiedAnnotation records that are disambiguated:
        - Have no parsing_options (not ambiguous) OR
        - Have parsing_options AND have overriding_parse (disambiguated)
        """
        try:
            return UnifiedAnnotation.objects.filter(
                Q(parsing_options__isnull=True) |
                Q(parsing_options='') |
                Q(overriding_parse__isnull=False) & ~Q(overriding_parse='')
            ).count()
        except Exception as e:
            logger.error(f"Error calculating disambiguated annotations count: {str(e)}")
            return 0
    
    @classmethod
    def _get_ambiguous_annotations_count(cls) -> int:
        """
        Get count of UnifiedAnnotation records that are ambiguous:
        - Have parsing_options AND no overriding_parse (not yet disambiguated)
        """
        try:
            return UnifiedAnnotation.objects.filter(
                Q(parsing_options__isnull=False) &
                ~Q(parsing_options='') &
                (Q(overriding_parse__isnull=True) | Q(overriding_parse=''))
            ).count()
        except Exception as e:
            logger.error(f"Error calculating ambiguous annotations count: {str(e)}")
            return 0
    
    @classmethod
    def invalidate_cache(cls):
        """
        Invalidate the homepage stats cache
        """
        cache_key = f"{cls.CACHE_KEY_PREFIX}_main"
        cache.delete(cache_key)
        logger.info("Invalidated homepage stats cache")
    
    @classmethod
    def invalidate_cache_on_ps_change(cls):
        """
        Invalidate cache when PS records change
        """
        logger.info("PS records changed, invalidating stats cache")
        cls.invalidate_cache()
    
    @classmethod
    def invalidate_cache_on_annotation_change(cls):
        """
        Invalidate cache when UnifiedAnnotation records change
        """
        logger.info("UnifiedAnnotation records changed, invalidating stats cache")
        cls.invalidate_cache()
