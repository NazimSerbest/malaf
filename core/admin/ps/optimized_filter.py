"""
Optimized tag filtering for hxfilter-with-tags with caching and better performance.
"""
from django.core.cache import cache
from django.db.models import Q, Case, When, Value, IntegerField
from django.db.models.functions import Cast, Replace
from core.models import PS, UnifiedAnnotation, Tag
from core.services.tag_service import TagService
import logging
import time

logger = logging.getLogger(__name__)


class OptimizedTagFilter:
    """Optimized tag filtering with caching and performance improvements."""
    
    def __init__(self):
        self.cache_timeout = 86400  # 24 hours
    
    def get_tag_ps_relationships(self, tag_ids):
        """Get PS IDs for given tag IDs using cache when possible."""
        cache_key = f'tag_ps_relationships_{hash(tuple(sorted(tag_ids)))}'
        cached_result = cache.get(cache_key)
        
        if cached_result is not None:
            logger.info(f'Cache hit for tag relationships: {len(tag_ids)} tags')
            return cached_result
        
        # Build relationships from cache or database
        tag_ps_cache = cache.get('tag_ps_relationships', {})
        ps_ids = set()

        # Partition requested tags by cache presence
        missing_tag_ids = []
        for tag_id in tag_ids:
            tag_key = str(tag_id)
            if tag_key in tag_ps_cache:
                ps_ids.update(tag_ps_cache[tag_key])
            else:
                missing_tag_ids.append(tag_id)

        # If there are any missing, fetch them in one bulk query to avoid N+1
        if missing_tag_ids:
            bulk_map = {}
            for source_id, in UnifiedAnnotation.objects.filter(
                target_type='tag',
                source_type='ps',
                target_id__in=missing_tag_ids
            ).values_list('source_id'):
                # We only need the union of PS ids; still build per-tag cache below
                ps_ids.add(source_id)

            # Also build per-tag cache entries to speed up future calls
            # Query once for (target_id, source_id) pairs
            pairs = UnifiedAnnotation.objects.filter(
                target_type='tag',
                source_type='ps',
                target_id__in=missing_tag_ids
            ).values_list('target_id', 'source_id')

            for tgt_id, src_id in pairs:
                key = str(tgt_id)
                bulk_map.setdefault(key, set()).add(src_id)

            # Merge into existing cache and persist
            if bulk_map:
                # Convert sets to lists for cache serialization
                for k, v in bulk_map.items():
                    tag_ps_cache[k] = list(v)
                cache.set('tag_ps_relationships', tag_ps_cache, self.cache_timeout)
        
        # Cache the result
        cache.set(cache_key, list(ps_ids), self.cache_timeout)
        return list(ps_ids)
    
    def filter_ps_by_tags_optimized_no_limit(self, tag_filters, queryset=None):
        """Optimized tag filtering without result limiting (for author-title pair compatibility) using AND logic."""
        if not tag_filters:
            return queryset or PS.objects.none()
        
        start_time = time.time()
        
        # Resolve transitive descendant IDs for each tag group separately
        tag_service = TagService()
        descendants_payload = tag_service.get_descendant_ids_for_names(tag_filters)
        
        if not descendants_payload.get('success'):
            logger.warning(f"Falling back to direct Tag lookup due to hierarchy error: {descendants_payload.get('error')}")
            filter_tags = list(Tag.objects.filter(name__in=tag_filters))
            if not filter_tags:
                return PS.objects.none()
            # Create individual groups for each tag
            tag_groups = [[t.id] for t in filter_tags]
        else:
            # Get descendants for each tag individually
            by_name = descendants_payload.get('by_name', {})
            tag_groups = []
            for tag_name in tag_filters:
                tag_ids = list(by_name.get(tag_name, []))
                if tag_ids:
                    tag_groups.append(tag_ids)
                else:
                    # Fallback for tags not found in hierarchy
                    try:
                        tag = Tag.objects.get(name=tag_name)
                        tag_groups.append([tag.id])
                    except Tag.DoesNotExist:
                        continue
        
        if not tag_groups:
            return PS.objects.none()
        
        # Use AND logic between tag groups: intersect PS IDs from each group
        ps_ids_intersection = None
        for group_tag_ids in tag_groups:
            group_ps_ids = set(self.get_tag_ps_relationships(group_tag_ids))
            if ps_ids_intersection is None:
                ps_ids_intersection = group_ps_ids
            else:
                ps_ids_intersection &= group_ps_ids  # Intersection (AND logic)
        
        filter_time = time.time() - start_time
        logger.info(f'Tag filtering (no limit) took {filter_time:.3f}s, found {len(ps_ids_intersection)} PS records')
        
        if ps_ids_intersection:
            if queryset is not None:
                return queryset.filter(id__in=list(ps_ids_intersection))
            else:
                return PS.objects.filter(id__in=list(ps_ids_intersection))
        else:
            return PS.objects.none()
    
    def filter_ps_by_tags_optimized(self, tag_filters, queryset=None):
        """Optimized tag filtering using AND logic between tag groups with result limiting."""
        if not tag_filters:
            return queryset or PS.objects.none()
        
        start_time = time.time()
        
        # Resolve transitive descendant IDs for each tag group separately
        tag_service = TagService()
        descendants_payload = tag_service.get_descendant_ids_for_names(tag_filters)
        
        if not descendants_payload.get('success'):
            logger.warning(f"Falling back to direct Tag lookup due to hierarchy error: {descendants_payload.get('error')}")
            filter_tags = list(Tag.objects.filter(name__in=tag_filters))
            if not filter_tags:
                return PS.objects.none()
            # Create individual groups for each tag
            tag_groups = [[t.id] for t in filter_tags]
        else:
            # Get descendants for each tag individually
            by_name = descendants_payload.get('by_name', {})
            tag_groups = []
            for tag_name in tag_filters:
                tag_ids = list(by_name.get(tag_name, []))
                if tag_ids:
                    tag_groups.append(tag_ids)
                else:
                    # Fallback for tags not found in hierarchy
                    try:
                        tag = Tag.objects.get(name=tag_name)
                        tag_groups.append([tag.id])
                    except Tag.DoesNotExist:
                        continue
        
        if not tag_groups:
            return PS.objects.none()
        
        # Use AND logic between tag groups: intersect PS IDs from each group
        ps_ids_intersection = None
        for group_tag_ids in tag_groups:
            group_ps_ids = set(self.get_tag_ps_relationships(group_tag_ids))
            logger.info(f"Tag group with {len(group_tag_ids)} tags found {len(group_ps_ids)} PS records")
            
            if ps_ids_intersection is None:
                ps_ids_intersection = group_ps_ids
            else:
                ps_ids_intersection &= group_ps_ids
        
        filter_time = time.time() - start_time
        logger.info(f'Tag filtering took {filter_time:.3f}s, found {len(ps_ids_intersection or set())} PS records')
        
        if ps_ids_intersection:
            # Limit results to prevent performance issues
            max_results = 1000  # Limit to 1k results for performance
            if len(ps_ids_intersection) > max_results:
                logger.warning(f'Limiting results from {len(ps_ids_intersection)} to {max_results} for performance')
                ps_ids_intersection = set(list(ps_ids_intersection)[:max_results])
            
            if queryset is not None:
                return queryset.filter(id__in=list(ps_ids_intersection))
            else:
                return PS.objects.filter(id__in=list(ps_ids_intersection))
        else:
            return PS.objects.none()
    
    def get_optimized_queryset(self, name_filters=None, title_filters=None, 
                             tag_filters=None, author_title_pairs=None,
                             date_from=None, date_to=None, user=None):
        """Get optimized queryset with all filters applied."""
        start_time = time.time()
        
        # Start with base queryset (defer content_text for performance)
        # Use only() to limit fields and improve performance
        queryset = PS.objects.only(
            'id', 'name', 'author', 'title',
            'passage_level1_number', 'passage_level2_number', 'passage_level3_number',
            'source', 'lang'
        )
        
        # Apply user language filtering based on annotator permissions
        if user and not user.is_superuser:
            from core.models import UserProfile
            allowed_languages = UserProfile.get_user_annotator_languages(user)
            if allowed_languages:
                queryset = queryset.filter(lang__in=allowed_languages)
            else:
                # If user has no language permissions, return empty queryset
                return PS.objects.none()
        
        # Apply name filters (lang field)
        if name_filters:
            name_query = Q()
            for name_filter in name_filters[:10]:  # Limit to prevent performance issues
                name_query |= Q(lang__icontains=name_filter)
            queryset = queryset.filter(name_query)
        
        # Apply title filters
        if title_filters:
            title_query = Q()
            for title_filter in title_filters[:10]:
                title_query |= Q(title__icontains=title_filter)
            queryset = queryset.filter(title_query)
        
        # Apply author-title pair filters FIRST (before tag filtering limit)
        if author_title_pairs:
            pair_query = Q()
            for pair in author_title_pairs[:10]:  # Limit pairs
                try:
                    author_val, title_val = pair.split('|||', 2)[0:2]
                    subq = Q()
                    if author_val:
                        subq &= Q(author__iexact=author_val)
                    if title_val and title_val not in ['null', 'None', '']:
                        # Only filter by title if it's not empty/null/None
                        subq &= Q(title__iexact=title_val)
                    elif title_val in ['null', 'None', ''] or not title_val:
                        # If title is null/empty/None, only match by author (author-only favorites)
                        pass  # subq already has author filter
                    if subq:
                        pair_query |= subq
                except ValueError:
                    continue
            if pair_query:
                queryset = queryset.filter(pair_query)
                # Avoid expensive COUNT() here; paginator logic will handle capped totals
                logger.info('Applied author-title pair filters')
        
        # Apply tag filters (optimized) - but only if we don't have author-title pairs
        # If we have author-title pairs, we need to be more careful about the limit
        if tag_filters:
            if author_title_pairs:
                # If we have author-title pairs, don't apply the 10k limit yet
                # Apply tag filtering without the limit first
                queryset = self.filter_ps_by_tags_optimized_no_limit(tag_filters, queryset)
            else:
                # If no author-title pairs, apply normal tag filtering with limit
                queryset = self.filter_ps_by_tags_optimized(tag_filters, queryset)
        
        # Apply date range filtering using century_earliest/century_latest (DB-side)
        if date_from or date_to:
            def parse_user_year(value: str):
                if not value:
                    return None
                s = value.strip()
                # Normalize common prefixes and parentheses
                if s.startswith('(') and s.endswith(')'):
                    s = s[1:-1].strip()
                s = s.replace('c. ', '')
                # Detect BC/AD
                is_bc = 'B.C.' in s or 'BC' in s
                is_ad = 'A.D.' in s or 'AD' in s
                # Extract first integer
                import re
                m = re.search(r'(\d+)', s)
                if not m:
                    return None
                n = int(m.group(1))
                if is_bc and not is_ad:
                    return -n
                return n

            from_year = parse_user_year(date_from)
            to_year = parse_user_year(date_to)

            # Annotate numeric versions of century fields (strip '?', cast to int)
            queryset = queryset.annotate(
                _ce_num=Cast(Replace('century_earliest', Value('?'), Value('')), IntegerField()),
                _cl_num=Cast(Replace('century_latest', Value('?'), Value('')), IntegerField()),
            )

            # Overlap logic: record overlaps filter range if:
            # (to_year is None or _ce_num <= to_year) and (from_year is None or _cl_num >= from_year)
            cond = Q()
            if to_year is not None:
                cond &= Q(_ce_num__lte=to_year)
            if from_year is not None:
                cond &= Q(_cl_num__gte=from_year)
            queryset = queryset.filter(cond)
        
        # Use DB-level ordering by century_earliest with proper numeric sorting
        # Handle negative years correctly (-3 before -1) and keep empty fields last
        # Prefer native numeric column for ordering (NULLS LAST semantics)
        queryset = (
            queryset
            .order_by(Case(
                When(century_earliest_num__isnull=True, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            ), 'century_earliest_num', 'author', 'title')
        )

        # Apply a hard cap without triggering COUNT(); caller will paginate IDs
        MAX_RESULTS = 1000
        queryset = queryset[:MAX_RESULTS]

        total_time = time.time() - start_time
        logger.info(f'Optimized queryset built with DB ordering in {total_time:.3f}s')
        return queryset
    
    def build_tag_ps_cache(self):
        """Build comprehensive tag-PS relationship cache."""
        logger.info('Building tag-PS relationship cache...')
        start_time = time.time()
        
        tag_ps_cache = {}
        tags = Tag.objects.all()
        
        for tag in tags:
            ps_ids = list(UnifiedAnnotation.objects.filter(
                target_type='tag',
                target_id=tag.id,
                source_type='ps'
            ).values_list('source_id', flat=True))
            
            if ps_ids:
                # Ensure consistent key type (string) for cache compatibility
                tag_ps_cache[str(tag.id)] = ps_ids
        
        # Cache the relationships
        cache.set('tag_ps_relationships', tag_ps_cache, self.cache_timeout)
        
        build_time = time.time() - start_time
        logger.info(f'Built cache for {len(tag_ps_cache)} tags in {build_time:.2f}s')
        
        return tag_ps_cache
    
    def _record_matches_date_range(self, record, date_from, date_to):
        """
        Check if a record's date falls within the specified date range.
        Handles complex date formats like (c. 5-4 B.C.) and proper chronological ordering.
        """
        if not record.date:
            return False
        
        import re
        
        # Extract date range from record (e.g., "5-4 B.C." from "(c. 5-4 B.C.)")
        record_date_str = record.date.strip()
        
        # Parse the record's date to get min/max values
        record_min, record_max = self._parse_date_range(record_date_str)
        if record_min is None and record_max is None:
            return False
        
        # Parse filter dates
        from_min, from_max = None, None
        to_min, to_max = None, None
        
        if date_from:
            from_min, from_max = self._parse_date_range(date_from)
        if date_to:
            to_min, to_max = self._parse_date_range(date_to)
        
        # Check if record overlaps with the filter range
        # Record must have some overlap with the filter range
        
        # If we have a "from" filter, record's latest date must be >= from filter's earliest date
        if from_min is not None:
            if record_max is None or record_max < from_min:
                return False
        
        # If we have a "to" filter, record's earliest date must be <= to filter's latest date  
        if to_max is not None:
            if record_min is None or record_min > to_max:
                return False
        
        return True
    
    def _parse_date_range(self, date_str):
        """
        Parse a date string and return (min_value, max_value) for chronological comparison.
        Returns (None, None) if parsing fails.
        
        Examples:
        "6 B.C." -> (-6, -6)
        "5-4 B.C." -> (-5, -4) 
        "A.D. 1" -> (1, 1)
        "A.D. 1-2" -> (1, 2)
        """
        if not date_str:
            return None, None
        
        import re
        
        # Remove parentheses and "c." prefix
        clean_date = re.sub(r'^\(c\.\s*', '', date_str)
        clean_date = re.sub(r'\)$', '', clean_date)
        clean_date = clean_date.strip()
        
        # Handle BC dates
        if 'B.C.' in clean_date:
            # Look for patterns like "6 B.C." or "5-4 B.C."
            bc_match = re.search(r'(\d+)(?:-(\d+))?\s*B\.C\.', clean_date)
            if bc_match:
                start_num = int(bc_match.group(1))
                end_num = int(bc_match.group(2)) if bc_match.group(2) else start_num
                # BC dates are negative, and higher numbers are earlier
                return (-start_num, -end_num)
        
        # Handle AD dates
        elif 'A.D.' in clean_date:
            # Look for patterns like "A.D. 1" or "A.D. 1-2"
            ad_match = re.search(r'A\.D\.\s*(\d+)(?:-(\d+))?', clean_date)
            if ad_match:
                start_num = int(ad_match.group(1))
                end_num = int(ad_match.group(2)) if ad_match.group(2) else start_num
                return (start_num, end_num)
        
        return None, None

