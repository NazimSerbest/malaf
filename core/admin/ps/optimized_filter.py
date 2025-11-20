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


def year_to_date_precision(year):
    """
    Convert a year-based filter value to equivalent date field precision.

    The legacy system stores years as integers where:
    - -106 = 106 BC
    - 354 = 354 AD

    The new system stores actual date ranges that correspond to those centuries.
    For filtering, we need to convert the year filter to the appropriate date precision.

    The key insight: the new date fields represent the actual date boundaries for
    the centuries stored in the legacy fields. So filtering by year X should find
    records whose date ranges overlap with year X.
    """
    if year is None:
        return None

    # For BC years: -8 (8 BC) should filter for records with dates in 8 BC
    # For AD years: 354 (354 AD) should filter for records with dates in 354 AD

    if year < 0:  # BC years
        abs_year = abs(year)  # -8 becomes 8
        # Create date range for the entire BC year: from Jan 1 to Dec 31 of that year BC
        # But since we're filtering date fields that represent century ranges,
        # we need to filter for records that overlap with this specific year
        year_start = - (abs_year * 100000000 + 12312359)  # Dec 31 of the year BC
        year_end = - (abs_year * 100000000 + 1010000)     # Jan 1 of the year BC
        return year_start  # For filtering, we use the upper bound
    else:  # AD years
        # Create date range for the entire AD year
        year_end = year * 100000000 + 12312359  # Dec 31 of the year AD
        return year_end  # For filtering, we use the upper bound


class OptimizedTagFilter:
    """Optimized tag filtering with permanent caching and performance improvements."""

    def __init__(self):
        # Use permanent caching - only invalidated when new annotations are created
        self.cache_timeout = None  # Permanent cache
    
    def get_ps_ids_by_unified_annotation_filters(self, author_filters=None, title_filters=None,
                                                date_from=None, date_to=None, tag_filters=None, source_type='ps'):
        """
        Get PS IDs that have UnifiedAnnotation records matching the given filters.
        Uses denormalized fields for fast filtering.
        """
        from django.db.models import Q

        # Start with UnifiedAnnotation queryset filtered by source_type
        ua_queryset = UnifiedAnnotation.objects.filter(source_type=source_type)

        # Apply author filters
        if author_filters:
            author_query = Q()
            for author_filter in author_filters[:10]:  # Limit for performance
                author_query |= Q(source_author__icontains=author_filter)
            ua_queryset = ua_queryset.filter(author_query)

        # Apply title filters
        if title_filters:
            title_query = Q()
            for title_filter in title_filters[:10]:  # Limit for performance
                title_query |= Q(source_title__icontains=title_filter)
            ua_queryset = ua_queryset.filter(title_query)

        # Apply date range filters using numeric range fields
        if date_from or date_to:
            if date_from:
                # Convert date_from to numeric format for comparison (use EARLIEST date of century)
                from core.utils.date_utils import parse_century_string, century_to_earliest_date
                century_num, _ = parse_century_string(date_from)
                if century_num:
                    _, from_numeric = century_to_earliest_date(century_num, True)
                    # Filter records where the date range overlaps with or is after the from_date
                    ua_queryset = ua_queryset.filter(
                        # Either latest date is >= from_date, or we don't have range info (backward compatibility)
                        Q(source_date_latest_numeric__gte=from_numeric) |
                        Q(source_date_latest_numeric__isnull=True)
                    )

            if date_to:
                # Convert date_to to numeric format for comparison (use LATEST date of century)
                from core.utils.date_utils import parse_century_string, century_to_latest_date
                century_num, _ = parse_century_string(date_to)
                if century_num:
                    _, to_numeric = century_to_latest_date(century_num, True)
                    # Filter records where the date range overlaps with or is before the to_date
                    ua_queryset = ua_queryset.filter(
                        # Either earliest date is <= to_date, or we don't have range info (backward compatibility)
                        Q(source_date_earliest_numeric__lte=to_numeric) |
                        Q(source_date_earliest_numeric__isnull=True)
                    )

        # For unified filtering, we need to collect PS IDs that satisfy different criteria
        # and then find their intersection. We can't do this in a single UA query because
        # author/title/date info and tag annotations are in separate UA records.

        # First, collect PS IDs that match author/title/date criteria
        author_title_date_ps_ids = set()
        if author_filters or title_filters or date_from or date_to:
            temp_queryset = UnifiedAnnotation.objects.filter(source_type=source_type)

            # Apply author filters
            if author_filters:
                author_query = Q()
                for author_filter in author_filters[:10]:
                    author_query |= Q(source_author__icontains=author_filter)
                temp_queryset = temp_queryset.filter(author_query)

            # Apply title filters
            if title_filters:
                title_query = Q()
                for title_filter in title_filters[:10]:
                    title_query |= Q(source_title__icontains=title_filter)
                temp_queryset = temp_queryset.filter(title_query)

            # Apply date filters (using century boundaries)
            if date_from or date_to:
                if date_from:
                    from core.utils.date_utils import parse_century_string, century_to_earliest_date
                    century_num, _ = parse_century_string(date_from)
                    if century_num:
                        _, from_numeric = century_to_earliest_date(century_num, True)
                        temp_queryset = temp_queryset.filter(
                            Q(source_date_latest_numeric__gte=from_numeric) |
                            Q(source_date_latest_numeric__isnull=True)
                        )

                if date_to:
                    from core.utils.date_utils import parse_century_string, century_to_latest_date
                    century_num, _ = parse_century_string(date_to)
                    if century_num:
                        _, to_numeric = century_to_latest_date(century_num, True)
                        temp_queryset = temp_queryset.filter(
                            Q(source_date_earliest_numeric__lte=to_numeric) |
                            Q(source_date_earliest_numeric__isnull=True)
                        )

            author_title_date_ps_ids = set(temp_queryset.values_list('source_id', flat=True).distinct())

        # Second, collect PS IDs that have tag annotations matching the criteria
        # Use the same logic as get_tag_ps_ids_for_filters (AND between tag groups)
        tag_ps_ids = set()
        if tag_filters:
            # Instead of duplicating the logic, just call the existing method
            tag_ps_ids = self.get_tag_ps_ids_for_filters(tag_filters) or set()
            logger.info(f'Found {len(tag_ps_ids)} PS records with matching tag annotations')

        # Optimized database-level intersection instead of Python set operations
        if author_filters or title_filters or date_from or date_to:
            if tag_filters:
                # Both criteria: do database-level intersection
                logger.info(f'Doing database-level intersection: {len(author_title_date_ps_ids)} author/title/date PS records ∩ {len(tag_ps_ids)} tag PS records')

                # Start with tag-filtered PS IDs and apply author/title/date filters in database
                if tag_ps_ids:
                    from django.db.models import Q
                    ps_queryset = PS.objects.filter(id__in=tag_ps_ids)

                    # Apply author filters
                    if author_filters:
                        author_query = Q()
                        for author_filter in author_filters[:10]:
                            author_query |= Q(author__icontains=author_filter)
                        ps_queryset = ps_queryset.filter(author_query)

                    # Apply title filters
                    if title_filters:
                        title_query = Q()
                        for title_filter in title_filters[:10]:
                            title_query |= Q(title__icontains=title_filter)
                        ps_queryset = ps_queryset.filter(title_query)

                    # Apply date filters using PS table fields
                    if date_from or date_to:
                        if date_from:
                            from core.utils.date_utils import parse_century_string, century_to_earliest_date
                            century_num, _ = parse_century_string(date_from)
                            if century_num:
                                _, from_numeric = century_to_earliest_date(century_num, True)
                                ps_queryset = ps_queryset.filter(date_latest_num__gte=from_numeric)

                        if date_to:
                            from core.utils.date_utils import parse_century_string, century_to_latest_date
                            century_num, _ = parse_century_string(date_to)
                            if century_num:
                                _, to_numeric = century_to_latest_date(century_num, True)
                                ps_queryset = ps_queryset.filter(date_earliest_num__lte=to_numeric)

                    # Get final PS IDs from optimized database query
                    final_ps_ids = set(ps_queryset.values_list('id', flat=True).distinct())
                    logger.info(f'Database-level intersection result: {len(final_ps_ids)} final records')
                else:
                    final_ps_ids = set()

            else:
                # Only author/title/date
                final_ps_ids = author_title_date_ps_ids
                logger.info(f'Author/title/date filtering: {len(final_ps_ids)} PS records')
        else:
            # Only tags
            final_ps_ids = tag_ps_ids
            logger.info(f'Tag filtering: {len(final_ps_ids)} PS records')

        return final_ps_ids

    def get_tag_ps_ids_for_filters(self, tag_filters, early_timeout_check=None):
        """Get PS IDs that match the given tag filters using optimized database aggregation while preserving descendant filtering."""
        if not tag_filters:
            return None

        start_time = time.time()

        # Check for cached tag filter results
        cache_key = f"ps_partial_filter:tags:v4:{hash(tuple(sorted(tag_filters)))}"  # Updated version
        cached_ids = cache.get(cache_key)

        if cached_ids is not None:
            logger.info(f'Using cached tag filter results: {len(cached_ids)} PS records')
            return set(cached_ids)

        # Early timeout check for very slow tag operations
        if early_timeout_check and callable(early_timeout_check):
            elapsed = time.time() - start_time
            if elapsed > 2.0:  # If just checking cache took > 2 seconds, this might be slow
                if early_timeout_check(elapsed):
                    logger.warning(f'Early timeout triggered for tag filtering after {elapsed:.1f}s')
                    return None  # Signal to abort and use fallback

        # Compute tag-filtered PS IDs using optimized database aggregation
        logger.info(f'Computing optimized tag filter results for {len(tag_filters)} tags')

        # Step 1: Resolve tag hierarchies (PRESERVE this functionality)
        tag_service = TagService()
        descendants_payload = tag_service.get_descendant_ids_for_names(tag_filters)

        if not descendants_payload.get('success'):
            logger.warning(f"Falling back to direct Tag lookup due to hierarchy error: {descendants_payload.get('error')}")
            filter_tags = list(Tag.objects.filter(name__in=tag_filters))
            if not filter_tags:
                return set()
            # Create tag groups with single tags
            tag_groups = [[t.id] for t in filter_tags]
        else:
            by_name = descendants_payload.get('by_name', {})
            tag_groups = []
            for tag_name in tag_filters:
                tag_ids = list(by_name.get(tag_name, []))
                if tag_ids:
                    logger.info(f"Tag '{tag_name}' resolved to {len(tag_ids)} descendants")
                    tag_groups.append(tag_ids)
                else:
                    try:
                        tag = Tag.objects.get(name=tag_name)
                        tag_groups.append([tag.id])
                        logger.info(f"Tag '{tag_name}' using direct ID {tag.id}")
                    except Tag.DoesNotExist:
                        continue

        if not tag_groups:
            return set()

        # Step 2: Collect all unique tag IDs from all groups (flatten the hierarchy)
        all_tag_ids = []
        for group in tag_groups:
            all_tag_ids.extend(group)
        all_tag_ids = list(set(all_tag_ids))  # Remove duplicates

        if not all_tag_ids:
            return set()

        # Import here to avoid indentation issues
        from django.db.models import Case, When, IntegerField, Count

        # Performance check: if too many tag IDs, fall back to simpler approach
        if len(all_tag_ids) > 10:
            logger.info(f'Medium-large tag hierarchy detected ({len(all_tag_ids)} tag IDs), using optimized fallback approach')
            # Fallback: collect PS IDs per group and intersect in Python
            group_ps_ids = []
            for group_tag_ids in tag_groups:
                group_annotations = UnifiedAnnotation.objects.filter(
                    source_type='ps',
                    target_type='tag',
                    target_id__in=group_tag_ids
                ).values_list('source_id', flat=True).distinct()
                group_ps_ids.append(set(group_annotations))

            # Intersect all groups (AND logic)
            if group_ps_ids:
                ps_ids_result = group_ps_ids[0]
                for group_set in group_ps_ids[1:]:
                    ps_ids_result = ps_ids_result & group_set
            else:
                ps_ids_result = set()
        else:
            # Use cached tag-to-PS relationships for maximum performance
            logger.info(f'Using cached tag relationships for {len(all_tag_ids)} tag IDs')

            # Get PS IDs for each tag group using the efficient cache
            group_ps_ids = []
            for group_tag_ids in tag_groups:
                # Use the existing get_tag_ps_relationships method (already cached!)
                group_ps_set = self.get_tag_ps_relationships(group_tag_ids)
                if group_ps_set:
                    group_ps_ids.append(set(group_ps_set))
                else:
                    # No PS records found for this group, intersection will be empty
                    group_ps_ids.append(set())

            # Intersect all groups (AND logic) - fast Python set operations
            if group_ps_ids:
                ps_ids_result = group_ps_ids[0]
                for group_set in group_ps_ids[1:]:
                    ps_ids_result = ps_ids_result & group_set
                logger.info(f'Tag group intersection completed, found {len(ps_ids_result)} PS records')
            else:
                ps_ids_result = set()

        filter_time = time.time() - start_time
        logger.info(f'Optimized tag filtering completed in {filter_time:.3f}s, found {len(ps_ids_result)} PS records')

        # Sort results by date for consistent ordering
        if ps_ids_result:
            # Sort PS IDs by date for consistent chronological ordering
            ps_with_dates = PS.objects.filter(id__in=ps_ids_result).values_list('id', 'date_earliest_num')
            sorted_ps_ids = sorted(ps_with_dates, key=lambda x: x[1] if x[1] is not None else 999999999999)
            ps_ids_list = [ps_id for ps_id, _ in sorted_ps_ids]
        else:
            ps_ids_list = []

        # Cache the sorted results
        try:
            cache.set(cache_key, ps_ids_list, timeout=7200)  # Cache for 2 hours
            logger.info(f'Cached optimized tag filter results: {len(ps_ids_list)} PS records (sorted by date)')
        except Exception as e:
            logger.warning(f'Failed to cache tag filter results: {e}')

        # Return the sorted results as a set (order doesn't matter for set operations)
        return set(ps_ids_list) if ps_ids_list else set()

    def get_tag_ps_relationships(self, tag_ids):
        """Get PS IDs for given tag IDs using cache when possible."""
        cache_key = f'tag_ps_relationships_{hash(tuple(sorted(tag_ids)))}'
        cached_result = cache.get(cache_key)

        if cached_result is not None:
            logger.info(f'Cache hit for tag relationships: {len(tag_ids)} tags, {len(cached_result)} PS records')
            return cached_result

        logger.info(f'Cache miss for tag relationships: {len(tag_ids)} tags, doing database query')
        logger.info(f'Tag IDs: {tag_ids}')
        
        # Build relationships from cache or database
        tag_ps_cache = cache.get('tag_ps_relationships', {})
        ps_ids = set()

        # Partition requested tags by cache presence
        missing_tag_ids = []
        cached_count = 0
        for tag_id in tag_ids:
            tag_key = str(tag_id)
            if tag_key in tag_ps_cache:
                ps_ids.update(tag_ps_cache[tag_key])
                cached_count += 1
            else:
                missing_tag_ids.append(tag_id)

        logger.info(f'Global cache status: {cached_count}/{len(tag_ids)} tags cached, {len(missing_tag_ids)} missing')

        # If there are any missing, fetch them in one bulk query to avoid N+1
        if missing_tag_ids:
            logger.info(f'Doing bulk query for {len(missing_tag_ids)} missing tag IDs')
            query_start = time.time()
            bulk_map = {}
            for source_id in UnifiedAnnotation.objects.filter(
                target_type='tag',
                source_type='ps',
                target_id__in=missing_tag_ids
            ).order_by().values_list('source_id', flat=True):
                # We only need the union of PS ids; still build per-tag cache below
                ps_ids.add(source_id)
            query_time = time.time() - query_start
            logger.info(f'Bulk query completed in {query_time:.3f}s, found {len(ps_ids)} PS records')

            # Also build per-tag cache entries to speed up future calls
            # Query once for (target_id, source_id) pairs
            pairs_query_start = time.time()
            pairs = list(UnifiedAnnotation.objects.filter(
                target_type='tag',
                source_type='ps',
                target_id__in=missing_tag_ids
            ).order_by().values_list('target_id', 'source_id'))
            pairs_query_time = time.time() - pairs_query_start
            logger.info(f'Pairs query completed in {pairs_query_time:.3f}s, got {len(pairs)} pairs')

            for tgt_id, src_id in pairs:
                key = str(tgt_id)
                bulk_map.setdefault(key, set()).add(src_id)

            # Merge into existing cache and persist
            if bulk_map:
                # Convert sets to lists for cache serialization
                for k, v in bulk_map.items():
                    tag_ps_cache[k] = list(v)
                try:
                    cache.set('tag_ps_relationships', tag_ps_cache, self.cache_timeout)
                    logger.info(f'Updated global tag_ps_relationships cache with {len(bulk_map)} new entries')
                except Exception as e:
                    logger.error(f'Failed to update global tag cache: {e}')
        
        # Cache the result
        try:
            cache.set(cache_key, list(ps_ids), self.cache_timeout)
            logger.info(f'Cached tag relationships for {len(tag_ids)} tags (key: {cache_key[:50]}...)')
        except Exception as e:
            logger.error(f'Failed to cache tag relationships: {e}')
        return list(ps_ids)
    
    def filter_ps_by_tags_optimized_no_limit(self, tag_filters, queryset=None):
        """Optimized tag filtering without result limiting (for author-title pair compatibility) using AND logic."""
        if not tag_filters:
            return queryset or PS.objects.none()

        start_time = time.time()

        # Check for cached tag filter results
        # Include version to invalidate old cached results
        cache_key = f"ps_partial_filter:tags:v2:{hash(tuple(sorted(tag_filters)))}"
        cached_ids = cache.get(cache_key)

        if cached_ids is not None:
            logger.info(f'Using cached tag filter results: {len(cached_ids)} PS records')
            if queryset is not None:
                result_qs = queryset.filter(id__in=cached_ids)
                result_qs._ps_ids_for_limiting = cached_ids
                return result_qs
            else:
                result_qs = PS.objects.filter(id__in=cached_ids)
                result_qs._ps_ids_for_limiting = cached_ids
                return result_qs

        # Always resolve tag hierarchies for correct results (now optimized and fast)
        logger.info(f'Resolving tag hierarchy for {len(tag_filters)} tags: {tag_filters}')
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
                    logger.info(f"Tag '{tag_name}' resolved to {len(tag_ids)} descendants (including itself)")
                    tag_groups.append(tag_ids)
                else:
                    # Fallback for tags not found in hierarchy
                    try:
                        tag = Tag.objects.get(name=tag_name)
                        tag_groups.append([tag.id])
                        logger.info(f"Tag '{tag_name}' not in hierarchy, using direct ID {tag.id}")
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

        # Cache the tag filter results for future reuse
        ps_ids_list = list(ps_ids_intersection) if ps_ids_intersection else []
        try:
            cache.set(cache_key, ps_ids_list, timeout=1800)  # Cache for 30 minutes
            logger.info(f'Cached tag filter results: {len(ps_ids_list)} PS records')
        except Exception as e:
            logger.warning(f'Failed to cache tag filter results: {e}')

        if ps_ids_intersection:
            if queryset is not None:
                result_qs = queryset.filter(id__in=ps_ids_list)
                # Store the ID list on the queryset for later use in limiting
                result_qs._ps_ids_for_limiting = ps_ids_list
                return result_qs
            else:
                result_qs = PS.objects.filter(id__in=ps_ids_list)
                # Store the ID list on the queryset for later use in limiting
                result_qs._ps_ids_for_limiting = ps_ids_list
                return result_qs
        else:
            return PS.objects.none()
    
    def filter_ps_by_tags_optimized(self, tag_filters, queryset=None):
        """Optimized tag filtering using AND logic between tag groups with result limiting."""
        if not tag_filters:
            return queryset or PS.objects.none()
        
        start_time = time.time()
        
        # Always resolve tag hierarchies for correct results (now optimized and fast)
        logger.info(f'Resolving tag hierarchy for {len(tag_filters)} tags: {tag_filters}')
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
                    logger.info(f"Tag '{tag_name}' resolved to {len(tag_ids)} descendants (including itself)")
                    tag_groups.append(tag_ids)
                else:
                    # Fallback for tags not found in hierarchy
                    try:
                        tag = Tag.objects.get(name=tag_name)
                        tag_groups.append([tag.id])
                        logger.info(f"Tag '{tag_name}' not in hierarchy, using direct ID {tag.id}")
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
                             tag_filters=None, author_title_pairs=None, author_filters=None,
                             date_from=None, date_to=None, user=None, show_all=False):
        """Get optimized queryset with all filters applied and combined result caching."""
        start_time = time.time()

        # Create deterministic cache key from all filter parameters for combined caching
        # Normalize empty strings to None for consistent cache keys
        filter_params = {
            'user_id': user.id if user else None,
            'name_filters': sorted(name_filters or []),
            'title_filters': sorted(title_filters or []),
            'tag_filters': sorted(tag_filters or []),
            'author_title_pairs': sorted(author_title_pairs or []),
            'author_filters': sorted(author_filters or []),
            'date_from': date_from or None,
            'date_to': date_to or None,
            'show_all': show_all
        }

        # Create deterministic cache key for combined filter results
        # Include version to invalidate old cached results when filtering logic changes
        import hashlib
        import json
        filter_params['cache_version'] = 'v17'  # Incremented to v17: Fixed date range filtering logic (date_from uses earliest, date_to uses latest)
        params_str = json.dumps(filter_params, sort_keys=True, default=str)
        combined_cache_key = f"ps_combined_filter:{hashlib.md5(params_str.encode()).hexdigest()}"

        # Check for cached combined filter result
        cached_ps_ids = cache.get(combined_cache_key)
        if cached_ps_ids is not None:
            logger.info(f'Combined filter cache HIT: {len(cached_ps_ids)} PS records for complex query')
            logger.info(f'Cache key: {combined_cache_key}')
            logger.info(f'Filter params: {filter_params}')
            # Preserve the order from cached list by applying Case/When ordering
            # This ensures numeric sorting (1.1, 1.2, 1.p, 1.t) instead of lexicographic (1.1, 1.10, 1.100)
            from django.db.models import Case, When
            queryset = PS.objects.filter(id__in=cached_ps_ids).order_by(
                Case(*[When(id=id_val, then=pos) for pos, id_val in enumerate(cached_ps_ids)])
            )
            # For cached results, assume it was capped if exactly 1000 (common cap limit)
            was_capped = len(cached_ps_ids) == 1000
            return queryset, combined_cache_key, was_capped, len(cached_ps_ids) if was_capped else len(cached_ps_ids)

        logger.info(f'Combined filter cache MISS - computing result for filter combination')
        logger.info(f'Cache key: {combined_cache_key}')
        logger.info(f'Filter params: {json.dumps(filter_params, indent=2)}')
        logger.info(f'Raw author_title_pairs: {author_title_pairs}')
        logger.info(f'User: {user}, User ID: {user.id if user else None}')

        # Defer queryset creation until we know what PS IDs we need
        # This avoids querying the full PS table when we have selective filters
        
        # Apply filters with adaptive ordering based on selectivity and caching
        result_set_size_hint = None

        # Analyze filter combinations and their potential selectivity
        has_author_title = bool(author_title_pairs)
        has_standalone_author = bool(author_filters)
        has_tags = bool(tag_filters)
        has_name_title = bool(name_filters or title_filters)
        has_date_range = bool(date_from or date_to)

        # Collect final PS IDs from all filtering operations
        final_ps_ids = None
        unified_filtering_done = False  # Track if unified filtering was performed

        # OPTIMIZED: Use database-level intersection for combined filters (tags + author/title/date)
        # This eliminates slow Python set operations by doing intersection in SQL
        if has_tags and (has_author_title or has_standalone_author or has_date_range):

            # Extract author and title from author_title_pairs if present
            ua_author_filters = []
            ua_title_filters = []

            # Add standalone author filters
            if author_filters:
                ua_author_filters.extend(author_filters)

            # Add authors from author_title_pairs
            if author_title_pairs:
                for pair in author_title_pairs:
                    if '|||' in pair:
                        parts = pair.split('|||')
                        if len(parts) >= 2:
                            author = parts[0].strip()
                            title = parts[1].strip()
                            if author:
                                ua_author_filters.append(author)
                            if title:
                                ua_title_filters.append(title)

            # Use optimized database-level intersection with timeout protection
            # Get tag-filtered PS IDs first (this is cached and fast)
            tag_filter_start = time.time()

            # Define early timeout check function
            def early_timeout_check(elapsed):
                total_elapsed = time.time() - start_time
                return total_elapsed > 6.0  # If total filtering takes > 6 seconds, abort tag filtering

            tag_ps_ids = self.get_tag_ps_ids_for_filters(tag_filters, early_timeout_check) or set()

            # Check if we got a timeout signal (None return from early timeout)
            if tag_ps_ids is None:
                logger.warning('Tag filtering timed out early, falling back to simpler filtering')
                # Fall back to non-tag filtering for this request
                has_tags = False
                final_ps_ids = None  # Will be computed in the non-tag path
            elif not tag_ps_ids:
                logger.info('No PS records match tag filters')
                return PS.objects.none(), combined_cache_key, False, 0
            else:
                logger.info(f'Found {len(tag_ps_ids)} PS records with matching tag annotations')

            # Now filter PS table directly using the tag-filtered IDs combined with author/title filters
            # This does the intersection at the database level instead of Python
            queryset = PS.objects.filter(id__in=tag_ps_ids)

            # Apply user language filtering (if needed, but skip for now to focus on intersection)
            # Apply author-title pair filters directly on PS table
            if author_title_pairs:
                from django.db.models import Q
                pair_query = Q()
                for pair in author_title_pairs:
                    if '|||' in pair:
                        parts = pair.split('|||')
                        if len(parts) >= 2:
                            author = parts[0].strip()
                            title = parts[1].strip()
                            if author and title:
                                pair_query |= (Q(author__iexact=author) & Q(title__iexact=title))
                            elif author:
                                pair_query |= Q(author__iexact=author)
                            elif title:
                                pair_query |= Q(title__iexact=title)
                if pair_query:
                    queryset = queryset.filter(pair_query)

            # Apply standalone author filters
            if author_filters:
                from django.db.models import Q
                author_query = Q()
                for author_filter in author_filters[:10]:
                    author_query |= Q(author__icontains=author_filter)
                queryset = queryset.filter(author_query)

            # Apply title filters
            if title_filters:
                from django.db.models import Q
                title_query = Q()
                for title_filter in title_filters[:10]:
                    title_query |= Q(title__icontains=title_filter)
                queryset = queryset.filter(title_query)

            # Apply date filters using PS table fields
            if date_from or date_to:
                from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

                logger.info(f'Optimized path date filtering: date_from="{date_from}", date_to="{date_to}"')

                # Apply date filtering using proper range logic
                # date_from: show records that start at or after this date (earliest date >= from_date)
                # date_to: show records that end at or before this date (latest date <= to_date)
                if date_from:
                    from_century_num, _ = parse_century_string(date_from)
                    if from_century_num is not None:
                        _, from_numeric = century_to_earliest_date(from_century_num, True)
                        queryset = queryset.filter(date_earliest_num__gte=from_numeric)
                        logger.info(f'Applied date_from filter: date_earliest_num >= {from_numeric} (from {date_from})')

                if date_to:
                    to_century_num, _ = parse_century_string(date_to)
                    if to_century_num is not None:
                        _, to_numeric = century_to_latest_date(to_century_num, True)
                        queryset = queryset.filter(date_latest_num__lte=to_numeric)
                        logger.info(f'Applied date_to filter: date_latest_num <= {to_numeric} (to {date_to})')

            # Get final PS IDs from optimized database query
            final_ps_ids = set(queryset.values_list('id', flat=True).distinct())
            logger.info(f'Database-level intersection result: {len(final_ps_ids)} final records')
            result_set_size_hint = len(final_ps_ids)

        elif has_author_title or has_standalone_author or has_date_range:
            # Author/title/date ONLY: Use PS direct filtering to ensure complete results
            # This preserves all PS records, not just those with annotations
            logger.info('Using PS direct filtering for author/title/date-only queries (no tags)')

            # Apply PS-based filtering logic here
            queryset = PS.objects.only(
                'id', 'name', 'author', 'title',
                'passage_level1_number', 'passage_level2_number', 'passage_level3_number',
                'source', 'lang'
            )

            # Language filtering removed - all users can now see all languages
            # Permission to create annotations is checked separately via can_annotate

            # Apply author filters
            if author_filters:
                from django.db.models import Q
                author_query = Q()
                for author_filter in author_filters[:10]:
                    author_query |= Q(author__icontains=author_filter)
                queryset = queryset.filter(author_query)

            # Apply author-title pair filters with optimized matching
            if author_title_pairs:
                from django.db.models import Q

                # Check for cached author-title pair results first
                author_title_cache_key = f"author_title_pairs:{hash(tuple(sorted(author_title_pairs)))}"
                cached_ps_ids = cache.get(author_title_cache_key)

                if cached_ps_ids is not None:
                    logger.info(f'Using cached author-title pair results: {len(cached_ps_ids)} PS records')
                    # Start with cached IDs, then apply date filtering if needed
                    author_title_ps_ids = set(cached_ps_ids)
                else:
                    # Build efficient query for author-title pairs
                    pair_query = Q()
                    for pair in author_title_pairs:
                        if '|||' in pair:
                            parts = pair.split('|||')
                            if len(parts) >= 2:
                                author = parts[0].strip()
                                title = parts[1].strip()

                                if author and title:
                                    # Try exact match first for better performance
                                    exact_query = Q(author=author, title=title)
                                    if queryset.filter(exact_query).exists():
                                        pair_query |= exact_query
                                        logger.info(f'Using exact match for author-title pair: "{author}" -> "{title}"')
                                    else:
                                        # Fall back to icontains for partial matches
                                        pair_query |= (Q(author__icontains=author) & Q(title__icontains=title))
                                        logger.info(f'Using icontains match for author-title pair: "{author}" -> "{title}"')
                                elif author:
                                    pair_query |= Q(author__icontains=author)
                                elif title:
                                    pair_query |= Q(title__icontains=title)

                    if pair_query:
                        queryset = queryset.filter(pair_query)

                        # Cache the results for future use
                        ps_ids_list = list(queryset.values_list('id', flat=True))
                        try:
                            cache.set(author_title_cache_key, ps_ids_list, timeout=1800)  # Cache for 30 minutes
                            logger.info(f'Cached author-title pair results: {len(ps_ids_list)} PS records')
                        except Exception as cache_error:
                            logger.warning(f'Failed to cache author-title pair results: {cache_error}')

                        author_title_ps_ids = set(ps_ids_list)
                    else:
                        author_title_ps_ids = set()

                logger.info(f'Got {len(author_title_ps_ids)} PS records from author-title pair filtering')

            # Apply date filters using PS table fields
            if date_from or date_to:
                from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

                logger.info(f'PS direct filtering date params: date_from="{date_from}", date_to="{date_to}"')

                # Apply date filtering using proper range logic
                # date_from: show records that start at or after this date (earliest date >= from_date)
                # date_to: show records that end at or before this date (latest date <= to_date)

                # Build date filter conditions
                date_conditions = Q()
                if date_from:
                    from_century_num, _ = parse_century_string(date_from)
                    if from_century_num is not None:
                        _, from_numeric = century_to_earliest_date(from_century_num, True)
                        date_conditions &= Q(date_earliest_num__gte=from_numeric)
                        logger.info(f'Applied PS direct date_from filter: date_earliest_num >= {from_numeric} (from {date_from})')

                if date_to:
                    to_century_num, _ = parse_century_string(date_to)
                    if to_century_num is not None:
                        _, to_numeric = century_to_latest_date(to_century_num, True)
                        date_conditions &= Q(date_latest_num__lte=to_numeric)
                        logger.info(f'Applied PS direct date_to filter: date_latest_num <= {to_numeric} (to {date_to})')

                # Apply date filtering to queryset (for fresh queries) or filter IDs (for cached results)
                if 'author_title_ps_ids' in locals() and author_title_ps_ids:
                    # We have cached author-title IDs, filter them by date
                    if date_conditions:
                        date_filtered_ids = set(PS.objects.filter(
                            Q(id__in=author_title_ps_ids) & date_conditions
                        ).values_list('id', flat=True))
                        final_ps_ids = date_filtered_ids
                        result_set_size_hint = len(final_ps_ids)
                    else:
                        final_ps_ids = author_title_ps_ids
                        result_set_size_hint = len(final_ps_ids)
                else:
                    # Apply to queryset (for cases without author-title filtering)
                    if date_conditions:
                        queryset = queryset.filter(date_conditions)
                    # Get PS IDs
                    ps_ids_list = list(queryset.values_list('id', flat=True))
                    final_ps_ids = set(ps_ids_list)
                    result_set_size_hint = len(final_ps_ids)
            else:
                # No date filtering, use author-title results if available
                if 'author_title_ps_ids' in locals():
                    final_ps_ids = author_title_ps_ids
                    result_set_size_hint = len(final_ps_ids)
                else:
                    # Get PS IDs from queryset
                    ps_ids_list = list(queryset.values_list('id', flat=True))
                    final_ps_ids = set(ps_ids_list)
                    result_set_size_hint = len(final_ps_ids)

            logger.info(f'Got {len(final_ps_ids)} PS records from PS direct filtering')

        elif not unified_filtering_done:
            # Handle author-title pairs without tags
            if has_author_title and not has_tags:
                # Apply author-title pair filters directly on PS table
                queryset = PS.objects.all()

                # Apply author-title pair filters with optimized matching
                if author_title_pairs:
                    from django.db.models import Q

                    # Check for cached author-title pair results first
                    author_title_cache_key = f"author_title_pairs:{hash(tuple(sorted(author_title_pairs)))}"
                    cached_ps_ids = cache.get(author_title_cache_key)

                    if cached_ps_ids is not None:
                        logger.info(f'Using cached author-title pair results: {len(cached_ps_ids)} PS records')
                        final_ps_ids = set(cached_ps_ids)
                        result_set_size_hint = len(final_ps_ids)
                    else:
                        # Build efficient query for author-title pairs
                        pair_query = Q()
                        for pair in author_title_pairs:
                            if '|||' in pair:
                                parts = pair.split('|||')
                                if len(parts) >= 2:
                                    author = parts[0].strip()
                                    title = parts[1].strip()

                                    if author and title:
                                        # Try exact match first for better performance
                                        exact_query = Q(author=author, title=title)
                                        if queryset.filter(exact_query).exists():
                                            pair_query |= exact_query
                                            logger.info(f'Using exact match for author-title pair: "{author}" -> "{title}"')
                                        else:
                                            # Fall back to icontains for partial matches
                                            pair_query |= (Q(author__icontains=author) & Q(title__icontains=title))
                                            logger.info(f'Using icontains match for author-title pair: "{author}" -> "{title}"')
                                    elif author:
                                        pair_query |= Q(author__icontains=author)
                                    elif title:
                                        pair_query |= Q(title__icontains=title)

                        if pair_query:
                            queryset = queryset.filter(pair_query)

                            # Cache the results for future use
                            ps_ids_list = list(queryset.values_list('id', flat=True))
                            try:
                                cache.set(author_title_cache_key, ps_ids_list, timeout=1800)  # Cache for 30 minutes
                                logger.info(f'Cached author-title pair results: {len(ps_ids_list)} PS records')
                            except Exception as cache_error:
                                logger.warning(f'Failed to cache author-title filter results: {cache_error}')

                            final_ps_ids = set(ps_ids_list)
                            result_set_size_hint = len(final_ps_ids)
                            logger.info(f'Got {len(final_ps_ids)} PS records from author-title pair filtering')

                # Apply date filters using PS table fields
                if date_from or date_to:
                    from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

                    logger.info(f'Author-title date filtering: date_from="{date_from}", date_to="{date_to}"')

                    # Apply date filtering using proper range logic
                    # date_from: show records that start at or after this date (earliest date >= from_date)
                    # date_to: show records that end at or before this date (latest date <= to_date)
                    if date_from:
                        from_century_num, _ = parse_century_string(date_from)
                        if from_century_num is not None:
                            _, from_numeric = century_to_earliest_date(from_century_num, True)
                            queryset = queryset.filter(date_earliest_num__gte=from_numeric)
                            logger.info(f'Applied author-title date_from filter: date_earliest_num >= {from_numeric} (from {date_from})')

                    if date_to:
                        to_century_num, _ = parse_century_string(date_to)
                        if to_century_num is not None:
                            _, to_numeric = century_to_latest_date(to_century_num, True)
                            queryset = queryset.filter(date_latest_num__lte=to_numeric)
                            logger.info(f'Applied author-title date_to filter: date_latest_num <= {to_numeric} (to {date_to})')

                # Get final PS IDs
                if 'final_ps_ids' not in locals():
                    ps_ids_list = list(queryset.values_list('id', flat=True))
                    final_ps_ids = set(ps_ids_list)
                    logger.info(f'Got {len(final_ps_ids)} PS records from author-title + date filtering')

            # Only tag filters present (skip if unified filtering was already done)
            elif has_tags:
                tag_filtered_ps_ids = self.get_tag_ps_ids_for_filters(tag_filters)
                if tag_filtered_ps_ids:
                    final_ps_ids = tag_filtered_ps_ids
                    logger.info(f'Got {len(final_ps_ids)} PS records from tag filtering')
                    result_set_size_hint = len(final_ps_ids)
                else:
                    logger.info('No PS records match tag filters')
                    return PS.objects.none(), combined_cache_key, False, 0

        # Now create the final queryset using collected PS IDs
        if not final_ps_ids:
            logger.info('No PS IDs collected from filtering')
            return PS.objects.none(), combined_cache_key, False, 0

        logger.info(f'Creating final queryset with {len(final_ps_ids)} PS IDs')

        # Create base queryset - all users can now see all languages
        queryset = PS.objects.only(
            'id', 'name', 'author', 'title', 'date', 'content_text',
            'passage_level1_number', 'passage_level2_number', 'passage_level3_number',
            'source', 'lang'
        )

        # Language filtering removed - all users can now see all languages
        # Permission to create annotations is checked separately via can_annotate

        # Filter to our collected PS IDs
        queryset = queryset.filter(id__in=final_ps_ids)

        # Apply name/title filters if present
        if name_filters:
            from django.db.models import Q
            name_query = Q()
            for name_filter in name_filters[:10]:
                name_query |= Q(lang__icontains=name_filter)
            queryset = queryset.filter(name_query)
            logger.info(f'Applied name filters: {len(name_filters)}')
        
        if title_filters:
            from django.db.models import Q
            title_query = Q()
            for title_filter in title_filters[:10]:
                title_query |= Q(title__icontains=title_filter)
            queryset = queryset.filter(title_query)
            logger.info(f'Applied title filters: {len(title_filters)}')

        result_set_size_hint = len(final_ps_ids)

        # Use DB-level ordering by century_earliest with proper numeric sorting
        # For large datasets (>10k records), skip ordering here and handle it during limiting
        skip_ordering = result_set_size_hint > 10000

        if not skip_ordering:
            logger.info('Applying ordering to queryset using denormalized date fields')
            try:
                # Use denormalized date fields from UnifiedAnnotation when available
                # Left join with UnifiedAnnotation to get date ordering
                # NOTE: Do NOT order by passage fields here - they use string sorting (lexicographic)
                # Passage sorting will be handled by Python sorting below for proper numeric ordering
                from django.db.models import OuterRef, Subquery, Case, When, Value, BigIntegerField
                queryset = queryset.annotate(
                    ua_date=Subquery(
                        UnifiedAnnotation.objects.filter(
                            source_type='ps',
                            source_id=OuterRef('pk'),
                            source_date_earliest_numeric__isnull=False
                        ).values('source_date_earliest_numeric')[:1],
                        output_field=BigIntegerField()
                    ),
                    sort_date=Case(
                        When(ua_date__isnull=False, then='ua_date'),
                        When(date_earliest_num__isnull=False, then='date_earliest_num'),
                        default=Value(999999999999, output_field=BigIntegerField())
                    )
                ).order_by(
                    'sort_date',
                    'author',
                    'title'
                    # Removed passage_level ordering - will be handled by Python sorting for numeric order
                )
                logger.info('Denormalized date ordering applied successfully (without passage fields)')
            except Exception as e:
                logger.error(f'Denormalized date ordering failed: {e}')
                try:
                    # Fallback to PS date fields - also without passage level ordering
                    queryset = queryset.annotate(
                        sort_date=Case(
                            When(date_earliest_num__isnull=False, then='date_earliest_num'),
                            default=Value(999999999999, output_field=BigIntegerField())
                        )
                    ).order_by(
                        'sort_date',
                        'author',
                        'title'
                        # Removed passage_level ordering - will be handled by Python sorting for numeric order
                    )
                    logger.info('Fallback PS date ordering applied successfully (without passage fields)')
                except Exception as fallback_e:
                    logger.error(f'Fallback ordering also failed: {fallback_e}')
        else:
            logger.info(f'Skipping order_by for large dataset ({result_set_size_hint} records)')

        # Apply hard limits for performance - cap aggressively to ensure good response times
        # Skip capping if show_all is requested
        if show_all:
            MAX_RESULTS = None
            logger.info(f'Showing all results (show_all=True), no capping applied')
        else:
            logger.info(f'Checking cap for result_set_size_hint: {result_set_size_hint}')
            if result_set_size_hint > 50000:
                MAX_RESULTS = 1000  # Changed from 50 to 1000 for better UX
                logger.warning(f'Extremely large result set ({result_set_size_hint} records), limiting to {MAX_RESULTS}')
            elif result_set_size_hint > 5000:
                MAX_RESULTS = 1000
                logger.warning(f'Large result set ({result_set_size_hint} records), limiting to {MAX_RESULTS}')
            elif result_set_size_hint > 1000:
                MAX_RESULTS = 1000  # Cap at 1000 for consistency and performance
                logger.info(f'Medium result set ({result_set_size_hint} records), capping to {MAX_RESULTS} for consistency')
            else:
                MAX_RESULTS = None
                logger.info(f'Small result set ({result_set_size_hint} records), no capping needed')

        # Track sorted IDs list separately to preserve order for caching
        sorted_ids_list = None
        
        # Always apply proper passage level sorting for reasonable dataset sizes
        # This ensures correct numeric ordering (1.1, 1.2, 1.p, 1.t) instead of lexicographic (1.1, 1.10, 1.100)
        # Use a higher threshold to ensure most queries get proper sorting
        MAX_SIZE_FOR_PYTHON_SORTING = 10000  # Increased from 5000 to handle more cases
        if result_set_size_hint <= MAX_SIZE_FOR_PYTHON_SORTING and not skip_ordering:
            logger.info(f'Applying proper passage level sorting for dataset of {result_set_size_hint} records')
            try:
                # Load all objects for this dataset
                all_objects = list(queryset)
                # Sort using PS.get_sort_key for proper numeric passage level ordering
                all_objects.sort(key=PS.get_sort_key)
                # Get sorted IDs - preserve as list to maintain order
                sorted_ids_list = [obj.id for obj in all_objects]
                final_ps_ids = set(sorted_ids_list)
                # Create new queryset with sorted IDs
                from django.db.models import Case, When
                queryset = PS.objects.filter(id__in=sorted_ids_list).order_by(
                    Case(*[When(id=id_val, then=pos) for pos, id_val in enumerate(sorted_ids_list)])
                )
                logger.info('Proper passage level sorting applied successfully')
            except Exception as sort_error:
                logger.warning(f'Failed to apply proper passage sorting: {sort_error}, falling back to database ordering')
                # If sorting fails, at least we don't have wrong passage ordering from DB
        else:
            if skip_ordering:
                logger.info(f'Skipping Python sorting due to skip_ordering flag (dataset size: {result_set_size_hint})')
            else:
                logger.info(f'Skipping Python sorting due to large dataset size: {result_set_size_hint} > {MAX_SIZE_FOR_PYTHON_SORTING}')

        # Apply result limiting if needed
        if MAX_RESULTS and len(final_ps_ids) > MAX_RESULTS:
            logger.warning(f'Applying result limit: {len(final_ps_ids)} → {MAX_RESULTS}')

            if skip_ordering and result_set_size_hint > 10000:
                # For large datasets where we skipped ordering, get chronologically ordered results
                logger.info('Applying chronological ordering for large dataset capping')
                limited_ps_ids = self._get_chronologically_ordered_subset(final_ps_ids, MAX_RESULTS)
                # Convert to list preserving order if possible
                if sorted_ids_list:
                    # Preserve order from sorted_ids_list, taking only the limited ones
                    limited_sorted_ids = [id_val for id_val in sorted_ids_list if id_val in limited_ps_ids]
                    sorted_ids_list = limited_sorted_ids
                else:
                    sorted_ids_list = list(limited_ps_ids)
            else:
                # For smaller datasets or when ordering was applied, use simple limiting
                if sorted_ids_list:
                    # Preserve order from sorted_ids_list
                    sorted_ids_list = sorted_ids_list[:MAX_RESULTS]
                    limited_ps_ids = set(sorted_ids_list)
                else:
                    # Fallback: limit from final_ps_ids (order may not be preserved)
                    limited_ps_ids = set(list(final_ps_ids)[:MAX_RESULTS])

            # Filter the queryset to only these limited IDs
            # If we have sorted_ids_list, preserve order in queryset
            if sorted_ids_list:
                from django.db.models import Case, When
                queryset = PS.objects.filter(id__in=sorted_ids_list).order_by(
                    Case(*[When(id=id_val, then=pos) for pos, id_val in enumerate(sorted_ids_list)])
                )
            else:
                queryset = queryset.filter(id__in=limited_ps_ids)
            was_capped = True
            original_count = len(final_ps_ids)
            final_ps_ids = limited_ps_ids
        else:
            was_capped = False
            original_count = len(final_ps_ids)

        # Cache the final PS IDs for this filter combination (permanent cache)
        # Use sorted_ids_list if available to preserve order, otherwise convert from set
        if sorted_ids_list:
            final_ps_ids_list = sorted_ids_list
        else:
            # Fallback: convert from set (order may not be preserved)
            final_ps_ids_list = list(final_ps_ids)
        try:
            cache.set(combined_cache_key, final_ps_ids_list, timeout=None)  # Permanent cache
            logger.info(f'Cached combined filter result: {len(final_ps_ids_list)} PS IDs for key: {combined_cache_key[:50]}...')
        except Exception as cache_error:
            logger.warning(f'Failed to cache combined filter result: {cache_error}')

        total_time = time.time() - start_time
        logger.info(f'Optimized queryset built with ID collection in {total_time:.3f}s')

        return queryset, combined_cache_key, was_capped, original_count

    def _get_chronologically_ordered_subset(self, ps_ids_set, max_results):
        """
        Get a chronologically ordered subset of PS IDs using denormalized date fields.
        Uses efficient database ordering to get the earliest records without loading all data.
        """
        ps_ids_list = list(ps_ids_set)
        total_ps_ids = len(ps_ids_list)

        # For all datasets, sort by PS date field for consistent chronological ordering
        logger.info(f'Sorting {len(ps_ids_list)} PS IDs by date for chronological subset...')
        ps_with_dates = PS.objects.filter(id__in=ps_ids_list).values_list('id', 'date_earliest_num')
        sorted_ps_ids = sorted(ps_with_dates, key=lambda x: x[1] if x[1] is not None else 999999999999)
        sorted_ps_ids_list = [ps_id for ps_id, _ in sorted_ps_ids]

        # Take the first max_results chronologically ordered records
        selected_ids = sorted_ps_ids_list[:max_results]
        logger.info(f'Returned {len(selected_ids)} chronologically ordered records (first {max_results} by date)')

        logger.info(f'Chronological subset: {len(selected_ids)} records selected from {total_ps_ids} total PS IDs')

        return set(selected_ids)

    def _estimate_author_title_selectivity(self, author_title_pairs):
        """Estimate the selectivity of author-title filters (higher = more selective)."""
        if not author_title_pairs:
            return 0

        # Author-title pairs are generally very selective
        # More pairs = more restrictive (higher selectivity)
        base_selectivity = 0.9  # Author-title pairs are highly selective

        # Adjust based on number of pairs (more pairs = more restrictive)
        pair_count_factor = min(len(author_title_pairs), 5) / 5.0  # Cap at 5 pairs
        selectivity = base_selectivity + (pair_count_factor * 0.1)

        return min(selectivity, 1.0)

    def _estimate_tag_selectivity(self, tag_filters):
        """Estimate the selectivity of tag filters (higher = more selective)."""
        if not tag_filters:
            return 0

        # Tag selectivity varies widely based on the tags
        # Some tags are very common, others are rare
        base_selectivity = 0.3  # Default moderate selectivity

        # More tags generally mean more restrictive (AND logic)
        tag_count = len(tag_filters)
        if tag_count == 1:
            selectivity = 0.4  # Single tag - moderately selective
        elif tag_count == 2:
            selectivity = 0.6  # Two tags - fairly selective
        elif tag_count >= 3:
            selectivity = 0.8  # Three or more tags - highly selective

        # Could be enhanced with tag frequency statistics in the future
        return selectivity

    def _estimate_date_range_selectivity(self, date_from, date_to):
        """Estimate the selectivity of date range filters (higher = more selective)."""
        if not date_from and not date_to:
            return 0

        # Date ranges can be very selective depending on the span
        # Parse the dates to estimate the range
        def parse_year(value):
            if not value:
                return None
            s = value.strip()
            if s.startswith('(') and s.endswith(')'):
                s = s[1:-1].strip()
            s = s.replace('c. ', '')
            import re
            m = re.search(r'(\d+)', s)
            if not m:
                return None
            n = int(m.group(1))
            # BC dates are negative
            if 'B.C.' in s or 'BC' in s:
                return -n
            return n

        from_year = parse_year(date_from)
        to_year = parse_year(date_to)

        # Estimate selectivity based on date range span
        if from_year is not None and to_year is not None:
            # Both bounds specified - calculate span
            span = abs(to_year - from_year)
            if span <= 100:  # Narrow range (e.g., 1 century)
                selectivity = 0.7  # Fairly selective
            elif span <= 500:  # Medium range (e.g., 5 centuries)
                selectivity = 0.5  # Moderately selective
            elif span <= 1000:  # Broad range (e.g., 10 centuries)
                selectivity = 0.3  # Less selective
            else:  # Very broad range
                selectivity = 0.1  # Not very selective
        elif from_year is not None or to_year is not None:
            # One bound specified - moderately selective
            selectivity = 0.4
        else:
            # Invalid dates
            selectivity = 0.2

        return selectivity

    def _apply_author_title_filters(self, queryset, author_title_pairs):
        """Apply author-title pair filters to queryset with caching."""
        if not author_title_pairs:
            return queryset

        # Check for cached author-title filter results
        # Include version to invalidate old cached results
        cache_key = f"ps_partial_filter:author_title:v2:{hash(tuple(sorted(author_title_pairs)))}"
        cached_ids = cache.get(cache_key)

        if cached_ids is not None:
            logger.info(f'Using cached author-title filter results: {len(cached_ids)} PS records')
            return queryset.filter(id__in=cached_ids)

        # Apply the filters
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
                filtered_queryset = queryset.filter(pair_query)
                # Cache the resulting PS IDs for future reuse
                try:
                    ps_ids = list(filtered_queryset.values_list('id', flat=True))
                    cache.set(cache_key, ps_ids, timeout=7200)  # Cache for 2 hours
                    logger.info(f'Cached author-title filter results: {len(ps_ids)} PS records')
                except Exception as e:
                    logger.warning(f'Failed to cache author-title filter results: {e}')
                queryset = filtered_queryset
            else:
                logger.info('No valid author-title pairs found, skipping filtering')
            logger.info(f'Applied {len(author_title_pairs)} author-title pair filters')

        return queryset

    def _apply_date_range_filters(self, queryset, date_from, date_to):
        """Apply date range filters to queryset."""
        if not date_from and not date_to:
            return queryset

        from core.utils.date_utils import parse_century_string, century_to_earliest_date, century_to_latest_date

        logger.info(f'Date filtering input: date_from="{date_from}", date_to="{date_to}"')

        # Get count before filtering for debugging
        count_before = queryset.count()
        logger.info(f'Records before date filtering: {count_before}')

        # Optimized date filtering using indexed fields with proper century boundary logic
        from django.db.models import Q

        # First, apply fast indexed filters to reduce the dataset
        prefilter_cond = Q()

        if date_to:
            # Conservative prefilter for date_to: records that end before or at the target date
            to_century_num, _ = parse_century_string(date_to)
            if to_century_num is not None:
                _, to_numeric = century_to_latest_date(to_century_num, True)
                # Add buffer of 1000 years for conservative prefiltering
                prefilter_threshold = to_numeric + 1000000000  # Roughly 1000 years later (less restrictive)
                prefilter_cond &= Q(date_latest_num__lte=prefilter_threshold)
                logger.info(f'Prefilter for date_to: date_latest_num <= {prefilter_threshold} (conservative for {date_to})')

        if date_from:
            # For date_from prefiltering, records that start after the target date
            from_century_num, _ = parse_century_string(date_from)
            if from_century_num is not None:
                _, from_numeric = century_to_earliest_date(from_century_num, True)
                # Add buffer of 1000 years for conservative prefiltering
                prefilter_threshold = from_numeric - 1000000000  # Roughly 1000 years earlier
                prefilter_cond &= Q(date_earliest_num__gte=prefilter_threshold)
                logger.info(f'Prefilter for date_from: date_earliest_num >= {prefilter_threshold} (conservative for {date_from})')

        # Apply prefilter to reduce dataset before expensive computation
        if prefilter_cond:
            queryset = queryset.filter(prefilter_cond)
            prefilter_count = queryset.count()
            logger.info(f'After prefiltering: {prefilter_count} records (reduced from {count_before})')

        # Apply precise date filtering using indexed numeric fields directly
        from django.db.models import Q

        # Debug: Show some sample records before final filtering
        if queryset.count() > 0:
            sample_records = list(queryset.values_list('id', 'date_earliest_iso', 'date_latest_iso', 'date_earliest_num', 'date_latest_num')[:3])
            logger.info(f'Sample records for final date filtering: {sample_records}')

        # Precise overlap logic using indexed numeric fields (no expensive annotations needed)
        final_cond = Q()
        if date_to:
            # date_to: show records that end at or before this date (latest date <= to_date)
            to_century_num, _ = parse_century_string(date_to)
            if to_century_num is not None:
                _, to_numeric = century_to_latest_date(to_century_num, True)
                final_cond &= Q(date_latest_num__lte=to_numeric)
                logger.info(f'Final filter for date_to: date_latest_num <= {to_numeric} (to {date_to})')

        if date_from:
            # date_from: show records that start at or after this date (earliest date >= from_date)
            from_century_num, _ = parse_century_string(date_from)
            if from_century_num is not None:
                _, from_numeric = century_to_earliest_date(from_century_num, True)
                final_cond &= Q(date_earliest_num__gte=from_numeric)
                logger.info(f'Final filter for date_from: date_earliest_num >= {from_numeric} (from {date_from})')

        if final_cond:
            queryset = queryset.filter(final_cond)

        # Get count after filtering
        count_after = queryset.count()
        total_filtered = count_before - count_after
        logger.info(f'Records after date filtering: {count_after} (filtered out {total_filtered})')

        # Additional debug: check final results (use available numeric fields)
        if count_after > 0 and count_after <= 5:
            final_sample = list(queryset.values_list('id', 'date_earliest_iso', 'date_latest_iso', 'date_earliest_num', 'date_latest_num')[:count_after])
            logger.info(f'Final results after date filtering: {final_sample}')

        return queryset
    
    def build_tag_ps_cache(self):
        """Build comprehensive tag-PS relationship cache with optimized single query."""
        logger.info('Building comprehensive tag-PS relationship cache with single bulk query...')
        start_time = time.time()

        # Single bulk query to get all tag-PS relationships
        tag_ps_pairs = UnifiedAnnotation.objects.filter(
            target_type='tag',
            source_type='ps'
        ).values_list('target_id', 'source_id')

        # Group by tag_id using dictionary
        tag_ps_cache = {}
        for tag_id, ps_id in tag_ps_pairs:
            tag_key = str(tag_id)
            if tag_key not in tag_ps_cache:
                tag_ps_cache[tag_key] = []
            tag_ps_cache[tag_key].append(ps_id)

        # Remove duplicates and sort for consistency
        for tag_key in tag_ps_cache:
            tag_ps_cache[tag_key] = sorted(list(set(tag_ps_cache[tag_key])))

        # Cache the complete relationships map
        cache.set('tag_ps_relationships', tag_ps_cache, self.cache_timeout)

        build_time = time.time() - start_time
        total_relationships = sum(len(ps_ids) for ps_ids in tag_ps_cache.values())
        logger.info(f'Built comprehensive cache for {len(tag_ps_cache)} tags with {total_relationships} total relationships in {build_time:.2f}s')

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

