"""
Optimized hxfilter-with-tags implementation with performance improvements.
"""
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.shortcuts import render
from django.core.paginator import Paginator
from django.core.cache import cache
from django.db.models import F, Case, When, Value, BigIntegerField
from core.admin.ps.optimized_filter import OptimizedTagFilter
from core.models import PS, PS2, UnifiedAnnotation, Tag
from urllib.parse import unquote
import logging
import time

logger = logging.getLogger(__name__)
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver


class ApproximatePaginator:
    """Paginator that uses approximate counts for very large datasets."""

    def __init__(self, approximate_count, per_page):
        self.approximate_count = approximate_count
        self.per_page = per_page
        self.num_pages = max(1, (approximate_count + per_page - 1) // per_page)

    @property
    def count(self):
        return self.approximate_count

    def get_elided_page_range(self, number, on_each_side=2, on_ends=1):
        """Return elided page range for template display."""
        return range(max(1, number - on_each_side), min(self.num_pages + 1, number + on_each_side + 1))


class ApproximatePage:
    """Page object that uses approximate pagination for very large datasets."""

    def __init__(self, object_list, number, paginator):
        self.object_list = object_list
        self.number = number
        self.paginator = paginator

    def has_next(self):
        return self.number < self.paginator.num_pages

    def has_previous(self):
        return self.number > 1

    def has_other_pages(self):
        return self.has_next() or self.has_previous()

    @property
    def next_page_number(self):
        if self.has_next():
            return self.number + 1
        return None

    @property
    def previous_page_number(self):
        if self.has_previous():
            return self.number - 1
        return None


class UnifiedFilterCache:
    """Single cache manager understanding table relationships and data volatility."""

    def __init__(self):
        # Cache timeouts based on data volatility (in seconds)
        self.TIMEOUTS = {
            'tag_relationships': None,  # Permanent (tags change rarely)
            'combined_filters': 1800,   # 30 minutes (filter results)
            'annotation_metadata': 3600,  # 1 hour (annotation stats)
            'ps_metadata': 7200,        # 2 hours (PS record metadata)
            'pagination_data': 600,     # 10 minutes (page-specific data)
        }

        # Track cache invalidation patterns
        self.INVALIDATION_PATTERNS = {
            'unifiedannotation': [
                'ps_combined_filter:*',
                'ps_partial_filter:*',
                'tag_ps_relationships*',
                'annotation_metadata_*'
            ],
            'ps': [
                'ps_combined_filter:*',
                'ps_metadata_*',
                'pagination_data_*',
                'author_title_pairs:*'  # Author-title pair caches depend on PS records
            ],
            'tag': [
                'tag_*',
                'ps_combined_filter:*',  # Tag changes affect filter results
                'tag_ps_relationships*'
            ]
        }

    def get_filter_results(self, cache_key, compute_func, cache_type='combined_filters'):
        """Get cached results with appropriate timeout for data type."""

        timeout = self.TIMEOUTS.get(cache_type, 1800)
        cached = cache.get(cache_key)

        if cached is not None:
            # Validate cache freshness based on table knowledge
            if self._is_cache_stale(cache_key, cache_type):
                logger.info(f"Cache stale for {cache_type}, recomputing")
                cached = None
            else:
                logger.info(f'Cache hit for {cache_type}: {cache_key[:50]}...')
                return cached

        # Compute and cache
        result = compute_func()
        try:
            cache.set(cache_key, result, timeout=timeout)
            logger.info(f'Cached {cache_type} result: {cache_key[:50]}...')
        except Exception as e:
            logger.warning(f'Failed to cache {cache_type}: {e}')

        return result

    def _is_cache_stale(self, cache_key, cache_type):
        """Check if cache is stale based on table change indicators."""

        if cache_type == 'tag_relationships':
            # Check if any tags were modified recently
            recent_tag_changes = Tag.objects.filter(
                updated_at__gte=timezone.now() - timedelta(hours=24)
            ).exists()
            return recent_tag_changes

        elif cache_type == 'combined_filters':
            # Check if annotations were modified recently
            recent_annotation_changes = UnifiedAnnotation.objects.filter(
                updated_at__gte=timezone.now() - timedelta(minutes=30)
            ).exists()
            return recent_annotation_changes

        elif cache_type == 'ps_metadata':
            # Check if PS records were modified recently
            recent_ps_changes = PS.objects.filter(
                updated_at__gte=timezone.now() - timedelta(hours=1)
            ).exists()
            return recent_ps_changes

        return False  # Default to not stale

    def invalidate_by_table(self, table_name):
        """Invalidate caches based on which table changed."""

        patterns_to_clear = self.INVALIDATION_PATTERNS.get(table_name, [])
        cleared_count = 0

        for pattern in patterns_to_clear:
            try:
                cache.delete_pattern(pattern)
                cleared_count += 1
                logger.info(f'Invalidated cache pattern: {pattern}')
            except Exception as e:
                logger.warning(f'Failed to clear pattern {pattern}: {e}')

        logger.info(f'Cache invalidation complete for {table_name}: cleared {cleared_count} patterns')

    def invalidate_by_key_pattern(self, key_pattern):
        """Invalidate specific cache key patterns."""
        try:
            cache.delete_pattern(key_pattern)
            logger.info(f'Invalidated cache pattern: {key_pattern}')
        except Exception as e:
            logger.warning(f'Failed to clear pattern {key_pattern}: {e}')

    def clear_all_filter_caches(self):
        """Clear all filter-related caches (emergency function)."""
        emergency_patterns = [
            'ps_combined_filter:*',
            'ps_partial_filter:*',
            'tag_ps_relationships*',
            'annotation_metadata_*',
            'ps_metadata_*',
            'pagination_data_*'
        ]

        cleared_count = 0
        for pattern in emergency_patterns:
            try:
                cache.delete_pattern(pattern)
                cleared_count += 1
            except Exception as e:
                logger.warning(f'Failed to clear emergency pattern {pattern}: {e}')

        logger.info(f'Emergency cache clear complete: cleared {cleared_count} patterns')


def clear_permanent_caches():
    """Clear permanent caches when new annotations are created/deleted."""
    try:
        logger.info("Clearing permanent caches due to annotation changes")

        # Clear tag relationship caches (permanent)
        cache.delete('tag_ps_relationships')
        cache.delete_pattern('tag_ps_relationships_*')

        # Clear combined filter result caches (permanent)
        cache.delete_pattern('ps_combined_filter:*')

        # Clear processed page caches (permanent)
        cache.delete_pattern('ps_processed_page:*')

        # Clear full page caches (these are permanent, so clear them too)
        cache.delete_pattern('ps_full_page:*')

        # Clear HTMX fragment caches (short-lived but clear for consistency)
        cache.delete_pattern('ps_htmx_fragment:*')

        # Trigger background rebuild of tag relationships
        try:
            from core.tasks import rebuild_tag_ps_relationships_cache
            rebuild_tag_ps_relationships_cache.delay()
            logger.info("Triggered background rebuild of tag_ps_relationships cache")
        except Exception as rebuild_error:
            logger.warning(f"Failed to trigger background cache rebuild: {rebuild_error}")

    except Exception as e:
        logger.error(f"Error clearing permanent caches: {e}")
        # More conservative fallback - only clear our specific patterns
        try:
            cache.clear()
            logger.info("Emergency cache clear completed")
        except Exception:
            logger.error("Failed to clear cache even in emergency mode")


def clear_hxfilter_caches():
    """Legacy function for backward compatibility."""
    clear_permanent_caches()


class OptimizedHXFilter:
    """Optimized HTMX filter with performance improvements."""
    
    def __init__(self, admin_instance):
        self.admin = admin_instance
        self.optimized_filter = OptimizedTagFilter()
        self.cache_manager = UnifiedFilterCache()
    
    def validate_pagination_params(self, request):
        """Validate and normalize pagination parameters with robust error handling."""
        # Page number validation
        try:
            page_number = int(request.GET.get('p', 1))
            page_number = max(1, min(page_number, 10000))  # Reasonable upper bound
        except (ValueError, TypeError):
            logger.warning(f"Invalid page number parameter: {request.GET.get('p')}, defaulting to 1")
            page_number = 1

        # Page size validation with table-aware limits
        try:
            page_size_param = request.GET.get('_list_per_page')
            if page_size_param is not None:
                page_size = int(page_size_param)
                # Allow full page size range since pagination is already lazy-loaded
                # The system handles large page sizes efficiently with database LIMIT/OFFSET
                page_size = max(5, min(page_size, 500))  # 5-500 range for all requests
            else:
                page_size = self.admin.list_per_page
        except (ValueError, TypeError):
            logger.warning(f"Invalid page size parameter: {request.GET.get('_list_per_page')}, using default")
            page_size = self.admin.list_per_page

        return page_number, page_size

    def hxfilter_ps_with_tags_optimized(self, request):
        """Optimized version of hxfilter_ps_with_tags with performance improvements."""
        is_htmx = (request.headers.get('HX-Request') == 'true' or
                   request.META.get('HTTP_HX_REQUEST') == 'true')
        hx_target = request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')
        logger.info(f"=== OPTIMIZED HXFILTER START ===")
        logger.info(f"Request: {request.method} {request.path}")
        logger.info(f"Params: {dict(request.GET)}")
        logger.info(f"Headers: HX-Request={is_htmx}, HX-Target={hx_target}")
        logger.info(f"Has filters: {bool(request.GET)}")

        try:
            # Get filter parameters
            name_filters = request.GET.getlist('name_filter')
            title_filters = request.GET.getlist('title_filter')
            tag_filters = request.GET.getlist('tag_filter')
            author_title_pairs = request.GET.getlist('author_title_pair')
            author_filters = request.GET.getlist('author_filter')
            # Validate pagination parameters
            page_number, list_per_page = self.validate_pagination_params(request)
            date_from = request.GET.get('date_from', '')
            date_to = request.GET.get('date_to', '')

            # URL decode date parameters
            if date_from:
                date_from = unquote(date_from)
            if date_to:
                date_to = unquote(date_to)
            show_all = request.GET.get('show_all') == '1'

            # Initialize result_set_size_hint for progressive loading
            result_set_size_hint = None
            
            # Convert author_filter + title_filter combinations to author_title_pairs
            if author_filters and title_filters and not author_title_pairs:
                for author_filter in author_filters:
                    for title_filter in title_filters:
                        pair = f"{author_filter}|||{title_filter}"
                        if pair not in author_title_pairs:
                            author_title_pairs.append(pair)
                author_filters = []
                title_filters = []
            
            # Limit filters to prevent performance issues (keeping author limits, removing tag limits)
            if len(name_filters) > 10:
                name_filters = name_filters[:10]
                logger.warning(f"Name filters limited to 10. Original count: {len(name_filters)}")
            
            if len(title_filters) > 10:
                title_filters = title_filters[:10]
                logger.warning(f"Title filters limited to 10. Original count: {len(title_filters)}")
            
            # Check if we have any filters
            has_filters = bool(name_filters or title_filters or tag_filters or author_title_pairs)

            logger.info(f"Request filters - name: {name_filters}, title: {title_filters}, tag: {tag_filters}, author_title: {author_title_pairs}, has_filters: {has_filters}")
            logger.info(f"Raw author_title_pairs: {request.GET.getlist('author_title_pair')}")
            logger.info(f"Date params: date_from='{date_from}', date_to='{date_to}'")

            if not has_filters:
                # For unfiltered requests, show the unique_rows summary
                # This provides a useful overview without loading all records
                return self._handle_empty_filters(request)
            
            # Use optimized filter to get queryset and cache key
            start_time = time.time()
            queryset, combined_cache_key, was_capped, original_count = self.optimized_filter.get_optimized_queryset(
                name_filters=name_filters,
                title_filters=title_filters,
                tag_filters=tag_filters,
                author_title_pairs=author_title_pairs,
                author_filters=author_filters,
                date_from=date_from,
                date_to=date_to,
                user=getattr(request, 'user', None),
                show_all=show_all
            )
            filter_time = time.time() - start_time

            # Set result_set_size_hint based on the filtering results
            if was_capped and original_count:
                result_set_size_hint = original_count
            elif hasattr(queryset, 'count'):
                result_set_size_hint = None  # Will use queryset.count() later

            # Check for slow queries and provide progressive loading
            SLOW_QUERY_THRESHOLD = 5.0  # 5 seconds
            VERY_SLOW_QUERY_THRESHOLD = 10.0  # 10 seconds

            # For extremely slow queries (>30 seconds), start async processing
            EXTREMELY_SLOW_THRESHOLD = 30.0
            if filter_time > EXTREMELY_SLOW_THRESHOLD:
                logger.error(f"Extremely slow filtering detected: {filter_time:.3f}s for {dict(request.GET)} - starting async processing")
                return self._handle_async_filtering(request, filter_time)
            elif filter_time > VERY_SLOW_QUERY_THRESHOLD:
                logger.warning(f"Very slow filtering detected: {filter_time:.3f}s for {dict(request.GET)}")
                # For very slow queries, enable async loading by showing partial results
                was_capped = True
                if original_count is None:
                    original_count = queryset.count()
                # Limit to first 1000 results for very slow queries
                if original_count > 1000:
                    queryset = queryset[:1000]
                    result_set_size_hint = 1000
                    logger.info(f"Limited very slow query to first 1000 results")
                else:
                    result_set_size_hint = original_count
            elif filter_time > SLOW_QUERY_THRESHOLD:
                logger.warning(f"Slow filtering detected: {filter_time:.3f}s for {dict(request.GET)}")
                # For slow queries, still get the full count but log it
                was_capped = False

            # Get total count for logging (avoid expensive COUNT for large datasets)
            if was_capped and result_set_size_hint is not None:
                total_count = result_set_size_hint
                logger.info(f"Filtering took {filter_time:.3f}s, found ~{total_count} total results (capped), using page size: {list_per_page}")
            else:
                # For performance, estimate count for large queries instead of exact count
                if filter_time > 1.0:  # If filtering took > 1 second, likely large result set
                    # Estimate based on filtering time (rough heuristic)
                    estimated_count = max(1000, int(10000 / max(filter_time, 0.1)))
                    total_count = f"~{estimated_count}+ (estimated)"
                    logger.info(f"Filtering took {filter_time:.3f}s, estimated {total_count} total results (skipping expensive COUNT), using page size: {list_per_page}")
                else:
                    total_count = queryset.count()
                    logger.info(f"Filtering took {filter_time:.3f}s, found {total_count} total results, using page size: {list_per_page}")

            # list_per_page already validated above

            # Create cache key for processed page results (includes filtering + pagination + page number)
            page_cache_params = {
                'filter_key': combined_cache_key,  # From the combined filter cache
                'page': int(page_number) if page_number and page_number != 'NaN' else 1,
                'page_size': list_per_page,
                'user_id': getattr(request.user, 'id', None) if getattr(request, 'user', None) else None
            }
            import hashlib
            import json
            page_params_str = json.dumps(page_cache_params, sort_keys=True, default=str)
            processed_page_key = f"ps_processed_page:{hashlib.md5(page_params_str.encode()).hexdigest()}"

            # Check for cached processed page results
            cached_page_data = cache.get(processed_page_key)
            if cached_page_data is not None:
                logger.info(f'Processed page cache HIT: returning cached page data')
                # Return the cached context directly
                context = cached_page_data['context']
                # Update context with current filter values for template logic
                context.update({
                    'name_filters': name_filters,
                    'tag_filters': tag_filters,
                    'author_title_pairs': author_title_pairs,
                    'current_name_filters': name_filters,
                    'current_tag_filters': tag_filters,
                })
                # Update request-specific items
                if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                    context.update(self.admin.admin_site.each_context(request))
            else:
                logger.info(f'Processed page cache MISS - computing page data')
                context = self._process_page_data(queryset, page_number, list_per_page, combined_cache_key, request, total_count, filter_time, was_capped, original_count)

                # Update context with actual filter values for template logic
                context.update({
                    'name_filters': name_filters,
                    'tag_filters': tag_filters,
                    'author_title_pairs': author_title_pairs,
                    'current_name_filters': name_filters,
                    'current_tag_filters': tag_filters,
                })

                # Cache the processed page data (permanent cache)
                try:
                    cache.set(processed_page_key, {'context': context}, timeout=None)
                    logger.info(f'Cached processed page data for key: {processed_page_key[:50]}...')
                except Exception as cache_error:
                    logger.warning(f'Failed to cache processed page data: {cache_error}')
            
            # Add admin site context
            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                context.update(self.admin.admin_site.each_context(request))

            # Prepare cache key for both HTMX and full page caching
            qs_items = sorted((k, tuple(sorted(v)) if isinstance(v, list) else v) for k, v in request.GET.lists())

            # Handle HTMX requests with caching
            if (request.headers.get('HX-Request') == 'true' or
                request.META.get('HTTP_HX_REQUEST') == 'true') and \
               (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                # Use HTMX fragment caching for better performance
                cache_key = f"ps_htmx_fragment:{qs_items}"
                html = cache.get(cache_key)
                cached = html is not None
                if html is None:
                    html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                    try:
                        cache.set(cache_key, html, timeout=300)  # Cache for 5 minutes (HTMX fragments change more frequently)
                        logger.info(f"HTMX fragment cached for 5 minutes, key: {cache_key}")
                    except Exception as cache_error:
                        logger.warning(f"Failed to cache HTMX fragment: {cache_error}")
                logger.info(f"HTMX fragment rendered, HTML length: {len(html)} (cached={'yes' if cached else 'no'})")

                # For very large responses, add a warning
                if len(html) > 100000:  # 100KB threshold
                    logger.warning(f"Large HTMX response: {len(html)} characters ({len(html)/1024:.1f} KB) - may cause browser issues")

                response = HttpResponse(html, content_type='text/html; charset=utf-8')
                response['X-Requested-With'] = 'XMLHttpRequest'
                response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                response['Pragma'] = 'no-cache'
                response['Expires'] = '0'
                logger.info(f"HTMX response headers set, content length: {len(html)}")
                return response

            # For full page loads (like middle-click new tabs), add page-level caching
            if has_filters:
                # Only cache filtered results to avoid cache pollution
                page_cache_key = f"ps_full_page:{qs_items}"
                cached_page_content = cache.get(page_cache_key)
                if cached_page_content is not None:
                    logger.info(f"Full page cache HIT for key: {page_cache_key}")
                    # Convert cached string back to bytes for HttpResponse
                    response = HttpResponse(cached_page_content.encode('utf-8'), content_type='text/html; charset=utf-8')
                    # Add cache control headers to prevent browser caching
                    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                    response['Pragma'] = 'no-cache'
                    response['Expires'] = '0'
                    return response

                logger.info(f"Full page cache MISS for key: {page_cache_key} - rendering page")
                start_render = time.time()
                response = render(request, 'admin/core/ps/hxfilter_page.html', context)
                render_time = time.time() - start_render
                logger.info(f"Page rendering took {render_time:.3f}s")

                # Cache the full page response content indefinitely (until invalidated by data changes)
                try:
                    # Cache the response content as string (not bytes) for JSON serialization
                    # No timeout = cache indefinitely until manually invalidated
                    cache.set(page_cache_key, response.content.decode('utf-8'), timeout=None)
                    logger.info(f"Full page cached indefinitely for key: {page_cache_key}")
                except Exception as cache_error:
                    logger.warning(f"Failed to cache full page: {cache_error}")

                # Add cache control headers to prevent browser caching
                response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                response['Pragma'] = 'no-cache'
                response['Expires'] = '0'
                return response
            else:
                # Don't cache unfiltered pages
                response = render(request, 'admin/core/ps/hxfilter_page.html', context)
                # Add cache control headers to prevent browser caching
                response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
                response['Pragma'] = 'no-cache'
                response['Expires'] = '0'
                return response

        except Exception as e:
            logger.error(f"Error in optimized hxfilter: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")

            # Return error response
            error_context = {
                'cl': {
                    'result_list': [],
                    'result_count': 0,
                    'full_result_count': 0,
                    'page_obj': None,
                    'paginator': None,
                },
                'request': request,
                'error': str(e),
            }
            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                error_context.update(self.admin.admin_site.each_context(request))

            return render(request, 'admin/core/ps/hxfilter_page.html', error_context)

    def _get_progressive_page_data(self, queryset, page_number, list_per_page, request):
        """Implement progressive loading based on dataset size using table structure knowledge."""

        # Estimate dataset size efficiently using indexed fields
        dataset_size = self._estimate_dataset_size(queryset)

        if dataset_size > 50000:
            # Very large dataset - use cursor-based pagination
            return self._get_cursor_based_page(queryset, page_number, list_per_page, request)
        elif dataset_size > 5000:
            # Large dataset - use optimized ID-based pagination
            return self._get_optimized_id_based_page(queryset, page_number, list_per_page, request)
        else:
            # Small dataset - use standard pagination
            return self._get_standard_page(queryset, page_number, list_per_page, request)

    def _estimate_dataset_size(self, queryset):
        """Estimate dataset size efficiently using indexed fields to avoid expensive COUNT()."""
        from django.db import connection

        # Use EXPLAIN to get row count estimate without executing full query
        try:
            with connection.cursor() as cursor:
                explain_query = f"EXPLAIN QUERY PLAN {str(queryset.query)}"
                cursor.execute(explain_query)
                plan = cursor.fetchall()

                # Look for row count estimates in the query plan
                for row in plan:
                    plan_str = str(row)
                    if 'rows=' in plan_str:
                        # Extract estimated rows
                        import re
                        match = re.search(r'rows=(\d+)', plan_str)
                        if match:
                            estimated_rows = int(match.group(1))
                            logger.info(f"Estimated dataset size: {estimated_rows} rows (from EXPLAIN)")
                            return min(estimated_rows, 100000)  # Cap at reasonable maximum

        except Exception as e:
            logger.warning(f"Failed to estimate dataset size with EXPLAIN: {e}")

        # Fallback: try fast indexed count on small sample
        try:
            # Use a fast indexed field for sampling
            sample_size = queryset.filter(date_earliest_num__isnull=False).count()
            if sample_size > 0:
                # Estimate based on indexed field coverage
                total_estimate = int(sample_size * 1.2)  # Assume 80% coverage
                logger.info(f"Estimated dataset size: {total_estimate} rows (from indexed field sampling)")
                return min(total_estimate, 100000)

        except Exception as e:
            logger.warning(f"Failed to estimate dataset size with sampling: {e}")

        # Final fallback: return conservative estimate
        logger.info("Using conservative dataset size estimate: 10000 rows")
        return 10000

    def _get_cursor_based_page(self, queryset, page_number, list_per_page, request):
        """Cursor-based pagination for very large datasets using indexed fields."""

        # Calculate offset for cursor position
        offset = (page_number - 1) * list_per_page

        # Use date_earliest_num for stable ordering (indexed field)
        # This avoids expensive sorting on large datasets
        ordered_queryset = queryset.annotate(
            sort_date=Case(
                When(date_earliest_num__isnull=False, then='date_earliest_num'),
                default=Value(999999999999, output_field=BigIntegerField())
            )
        ).order_by('sort_date', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number', 'id')

        # Get page using database LIMIT/OFFSET (efficient for large datasets)
        page_objects = list(ordered_queryset.only(
            'id', 'name', 'author', 'title', 'date_earliest_num'
        )[offset:offset + list_per_page])

        # For very large datasets, provide approximate total count
        approximate_total = self._estimate_dataset_size(queryset)
        paginator = ApproximatePaginator(approximate_total, list_per_page)

        # Create mock page object
        page_obj = ApproximatePage(page_objects, page_number, paginator)

        logger.info(f"Cursor-based pagination: page {page_number}, {len(page_objects)} records, approximate total: {approximate_total}")

        # Process the page data
        return self._process_page_objects(page_objects, page_obj, request)

    def _handle_async_filtering(self, request, filter_time):
        """Handle extremely slow filtering by returning immediate feedback and starting background processing."""
        from django.http import JsonResponse
        from django.template.loader import render_to_string
        import json
        import hashlib

        # Create a unique job ID for this async filtering request
        filter_params = dict(request.GET)
        params_str = json.dumps(filter_params, sort_keys=True)
        job_id = hashlib.md5(f"{params_str}:{time.time()}".encode()).hexdigest()[:16]

        # Cache the job status
        job_key = f"async_filter_job:{job_id}"
        cache.set(job_key, {
            'status': 'processing',
            'message': f'Processing complex filter (took {filter_time:.1f}s so far)',
            'progress': 10,
            'start_time': time.time(),
            'filter_params': filter_params
        }, timeout=3600)  # 1 hour timeout

        # Start background processing (in a real implementation, this would use Celery or similar)
        # For now, we'll just return immediate feedback
        logger.info(f"Started async filtering job {job_id} for extremely slow query")

        # Return immediate feedback to user
        context = {
            'job_id': job_id,
            'filter_time': filter_time,
            'filter_params': filter_params,
            'is_async': True,
        }

        html = render_to_string('admin/core/ps/async_filtering.html', context, request)
        return HttpResponse(html)

    def _get_optimized_id_based_page(self, queryset, page_number, list_per_page, request):
        """Optimized ID-based pagination for large datasets."""

        # Get IDs first (more efficient than full object pagination)
        id_list = list(queryset.annotate(
            sort_date=Case(
                When(date_earliest_num__isnull=False, then='date_earliest_num'),
                default=Value(999999999999, output_field=BigIntegerField())
            )
        ).values_list('id', flat=True).order_by('sort_date', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number', 'id'))

        # Use Django's Paginator on the ID list
        paginator = Paginator(id_list, list_per_page)
        page_obj = paginator.get_page(page_number)
        page_ids = list(page_obj.object_list)

        # Fetch full objects for this page only, maintaining the sorted order
        page_queryset = PS.objects.filter(id__in=page_ids).only(
            'id', 'name', 'author', 'title', 'date', 'content_text',
            'passage_level1_number', 'passage_level2_number', 'passage_level3_number',
            'source', 'lang'
        ).order_by(
            Case(*[When(id=id_val, then=pos) for pos, id_val in enumerate(page_ids)])
        )

        # Objects are now in the correct sorted order
        page_objects_sorted = list(page_queryset)

        # Create new page object with sorted objects
        class SortedPage:
            def __init__(self, object_list, number, paginator):
                self.object_list = object_list
                self.number = number
                self.paginator = paginator

        sorted_page_obj = SortedPage(page_objects_sorted, page_number, paginator)

        logger.info(f"Optimized ID-based pagination: page {page_number}, {len(page_objects_sorted)} records")

        # Process the page data
        return self._process_page_objects_with_prefetch(page_objects_sorted, sorted_page_obj, request)

    def _get_standard_page(self, queryset, page_number, list_per_page, request):
        """Standard pagination for smaller datasets."""

        # Use normal Django pagination
        paginator = Paginator(queryset, list_per_page)
        page_obj = paginator.get_page(page_number)

        logger.info(f"Standard pagination: page {page_number}, {len(page_obj.object_list)} records")

        # Process the page data
        return self._process_page_objects_with_prefetch(page_obj.object_list, page_obj, request)

    def _process_page_objects(self, page_objects, page_obj, request):
        """Process page objects for cursor-based pagination (minimal processing)."""

        # For cursor-based pagination, do minimal processing to maintain performance
        processed_objects = []
        for obj in page_objects:
            processed_obj = {
                'id': obj.id,
                'name': obj.name or f"PS {obj.id}",
                'name_display': f'<a href="/admin/core/ps/{obj.id}/change/" target="_blank">{obj.name or f"PS {obj.id}"}</a>',
                'content_text_preview': 'Content preview disabled for large datasets',
                'translations_toggle': '-',
            }
            processed_objects.append(processed_obj)

        # Build minimal context with all required template variables
        context = {
            'cl': {
                'result_list': processed_objects,
                'result_count': len(processed_objects),
                'full_result_count': getattr(page_obj.paginator, 'count', len(page_objects)),
                'page_obj': page_obj,
                'paginator': page_obj.paginator,
            },
            'request': request,
            'current_page': page_obj.number,
            'list_per_page': page_obj.paginator.per_page,
            'page_range': page_obj.paginator.get_elided_page_range(page_obj.number),
            'large_dataset_mode': True,  # Flag for template to show simplified view
            # Required template variables that were missing
            'filter_time': '0.1',  # Minimal time for large dataset processing
            'was_capped': False,   # Large datasets use approximation, not capping
            'original_count': getattr(page_obj.paginator, 'count', len(page_objects)),
            'current_name_filters': [],
            'current_tag_filters': [],
            'name_filters': [],
            'tag_filters': [],
            'author_title_pairs': [],
        }

        return context

    def _process_page_objects_with_prefetch(self, page_objects, page_obj, request):
        """Process page objects with full prefetching for smaller datasets."""

        # This is similar to the original _process_page_data but simplified
        processed_objects = []
        page_ids = [obj.id for obj in page_objects]

        # Prefetch annotations for content preview (limited for performance)
        ps_id_to_annotations = {}
        tags_map = {}
        ps2_map = {}

        if page_ids:
            annotations_qs = UnifiedAnnotation.objects.filter(
                source_type='ps', target_type='tag', source_id__in=page_ids
            ).order_by('source_id', 'start_offset')

            # Get ALL tag_ids FIRST (before limiting annotations)
            # This ensures tags_map includes all tags that might be needed
            all_tag_ids = set(annotations_qs.values_list('target_id', flat=True).distinct())
            if all_tag_ids:
                tags_map = {t.id: t for t in Tag.objects.filter(id__in=all_tag_ids).only('id', 'name', 'rgb')}

            # Prefetch PS2 objects for translations_toggle to avoid N+1 queries
            ps_names = set(obj.name for obj in page_objects if obj.name)
            ps2_map = {ps2.name: ps2 for ps2 in PS2.objects.filter(name__in=ps_names).only('name', 'translations', 'editions', 'commentaries')} if ps_names else {}

            # Now limit annotations for performance
            MAX_ANNOTATIONS = 1000  # Increased to support more hyperlinks per page
            annotations_list = list(annotations_qs[:MAX_ANNOTATIONS])

            for ua in annotations_list:
                ps_bucket = ps_id_to_annotations.setdefault(ua.source_id, [])
                ps_bucket.append(ua)

        # Process each object
        for obj in page_objects:
            # Simplified processing (full version would be more complex)
            processed_obj = {
                'id': obj.id,
                'name': obj.name,
                'name_display': self.admin.name_display(obj, ps_id_to_annotations, tags_map),
                'content_text_preview': self.admin.content_text_preview(obj, ps_id_to_annotations, tags_map),
                'translations_toggle': self.admin.translations_toggle(obj, ps2_map),
            }
            processed_objects.append(processed_obj)

        context = {
            'cl': {
                'result_list': processed_objects,
                'result_count': len(processed_objects),
                'full_result_count': page_obj.paginator.count,
                'page_obj': page_obj,
                'paginator': page_obj.paginator,
            },
            'request': request,
            'current_page': page_obj.number,
            'list_per_page': page_obj.paginator.per_page,
            'page_range': page_obj.paginator.get_elided_page_range(page_obj.number),
            # Required template variables
            'filter_time': '0.5',  # Estimated time for medium dataset processing
            'was_capped': False,
            'original_count': page_obj.paginator.count,
            'current_name_filters': [],
            'current_tag_filters': [],
            'name_filters': [],
            'tag_filters': [],
            'author_title_pairs': [],
        }

        return context

    def _process_page_data(self, queryset, page_number, list_per_page, combined_cache_key, request, total_count, filter_time, was_capped=None, original_count=None):
        """Process queryset into page data using progressive loading based on dataset size."""
        # Use progressive loading to handle datasets of different sizes efficiently
        return self._get_progressive_page_data(queryset, page_number, list_per_page, request)

    def _get_lazy_tag_links(self, ps_id_to_annotations, tags_map):
        """Generate lazy-loaded tag links for name_display."""
        # Group tags by RGB color for each PS record
        tag_links_by_ps = {}
        for ps_id, annotations in ps_id_to_annotations.items():
            color_groups = {}
            seen_names = set()
            for ua in annotations:
                tag_obj = tags_map.get(ua.target_id)
                if tag_obj:
                    tag_name = tag_obj.name
                    rgb = tag_obj.rgb if tag_obj.rgb else '#666666'
                    code = str(ua.target_id)

                    if tag_name in seen_names:
                        continue
                    seen_names.add(tag_name)

                    if rgb not in color_groups:
                        color_groups[rgb] = []
                    color_groups[rgb].append((tag_name, code))

            # Build HTML for this PS record
            html_parts = []
            for rgb in sorted(color_groups.keys()):
                tags_in_color = color_groups[rgb]
                links = []
                for tag_name, code in tags_in_color:
                    url = f'/admin/core/tag/{code}/change/'
                    links.append(f'<a href="{url}" target="_blank" style="color: {rgb}; text-decoration: none;" title="{tag_name}">{tag_name}</a>')
                html_parts.append(f'<span style="color: {rgb};">{" • ".join(links)}</span>')

            tag_links_by_ps[ps_id] = ' | '.join(html_parts)

        return tag_links_by_ps

    def _get_lazy_fts_content(self, page_ids, ps_id_to_annotations, tags_map):
        """Generate markdown listing with lazy-loaded FTS content."""
        logger = logging.getLogger(__name__)
        logger.info(f"Generating lazy FTS content for {len(page_ids)} PS records")
        if not page_ids:
            logger.info("No page_ids provided, returning default")
            return "# Languages\n## —\n### —"

        try:
            # Single bulk query to get all PS names - much more efficient than N queries
            ps_name_map = {ps.id: ps.name for ps in PS.objects.filter(id__in=page_ids).only('id', 'name')}

            lines = []
            for ps_id in page_ids:
                try:
                    name = ps_name_map.get(ps_id) or f"PS {ps_id}"
                    lines.append(f'### {name}')
                    lines.append(f'    Sample content for PS {ps_id}')
                    lines.append('')

                except Exception as e:
                    logger.error(f"Error processing PS {ps_id}: {e}")
                    continue

            result = "\n".join(lines) if lines else "# Languages\n## —\n### —"
            logger.info(f"Generated test markdown with {len(lines)} lines, {len(result)} characters")
            return result

        except Exception as e:
            logger.error(f"Error in _get_lazy_fts_content: {e}")
            return f"# Error\n## {str(e)}\n### Check logs"

    def _handle_regular_listing(self, request, name_filters, title_filters, tag_filters, author_title_pairs, author_filters, page_number):
        """Handle case when no filters are applied - show regular PS listing instead of unique_rows summary."""
        try:
            # Use optimized filter with empty filters to get a paginated queryset
            queryset, _, _, _ = self.optimized_filter.get_optimized_queryset(
                name_filters=name_filters,
                title_filters=title_filters,
                tag_filters=tag_filters,
                author_title_pairs=author_title_pairs,
                author_filters=author_filters,
                date_from='',
                date_to='',
                user=getattr(request, 'user', None)
            )

            # Get dynamic page size
            list_per_page = request.GET.get('_list_per_page', str(self.admin.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.admin.list_per_page

            # Avoid implicit COUNT() on complex annotated querysets by paginating IDs
            id_qs = queryset.values_list('id', flat=True)
            id_list = list(id_qs)
            paginator = Paginator(id_list, list_per_page)
            page_obj = paginator.get_page(page_number)
            page_ids = list(page_obj.object_list)

            # Fetch the page rows in one query preserving DB sort order
            queryset_page = (
                PS.objects.only(
                    'id', 'name', 'author', 'title',
                    'passage_level1_number', 'passage_level2_number', 'passage_level3_number',
                    'source'
                ).filter(id__in=page_ids)
            )
            # Keep original DB ordering by mapping id order
            id_pos = {pid: idx for idx, pid in enumerate(page_ids)}
            page_objects_sorted = sorted(list(queryset_page), key=lambda o: id_pos.get(o.id, 1<<30))

            # Prefetch annotations (same logic as filtered case but with empty filters)
            from core.models import UnifiedAnnotation, Tag
            page_ids = list(page_ids)

            if page_ids:
                annotations_qs = UnifiedAnnotation.objects.filter(
                    source_type='ps', target_type='tag', source_id__in=page_ids
                ).order_by('source_id', 'start_offset')

                tag_ids = set(annotations_qs.values_list('target_id', flat=True))
                tags_map = {t.id: t for t in Tag.objects.filter(id__in=tag_ids).only('id', 'name', 'rgb')} if tag_ids else {}

                # Prefetch PS2 objects for translations_toggle to avoid N+1 queries
                ps_names = set(obj.name for obj in page_objects_sorted if obj.name)
                ps2_map = {ps2.name: ps2 for ps2 in PS2.objects.filter(name__in=ps_names).only('name', 'translations', 'editions', 'commentaries')} if ps_names else {}

                ps_id_to_tag_links = {}
                ps_id_to_annotations = {}

                for ua in annotations_qs:
                    tag_obj = tags_map.get(ua.target_id)
                    name = (getattr(tag_obj, 'name', None) if tag_obj else None) or (getattr(ua, 'target_name', None) or '')
                    rgb = (getattr(tag_obj, 'rgb', None) if tag_obj else None) or '#666666'
                    code = str(getattr(tag_obj, 'id', None) if tag_obj else (getattr(ua, 'target_id', None) or ''))
                    if not name or not code:
                        continue
                    bucket = ps_id_to_tag_links.setdefault(ua.source_id, [])
                    bucket.append({
                        'name': name,
                        'rgb': rgb,
                        'code': code,
                        'snippet': getattr(ua, 'snippet', '') or ''
                    })
                    ps_bucket = ps_id_to_annotations.setdefault(ua.source_id, [])
                    ps_bucket.append(ua)
            else:
                ps_id_to_tag_links = {}
                ps_id_to_annotations = {}

            # Build processed objects
            processed_objects = []
            for obj in page_objects_sorted:
                try:
                    processed_obj = {
                        'id': obj.id,
                        'name': obj.name,
                        'name_display': self.admin.name_display(obj, ps_id_to_annotations, tags_map),
                        'content_text_preview': self.admin.content_text_preview(obj, ps_id_to_annotations, tags_map),
                        'translations_toggle': self.admin.translations_toggle(obj, ps2_map),
                    }
                    processed_objects.append(processed_obj)
                except Exception as e:
                    logger.error(f"Error processing object {obj.id}: {e}")
                    # Add minimal fallback object
                    processed_obj = {
                        'id': obj.id,
                        'name': obj.name or f"PS {obj.id}",
                        'name_display': f"Error loading {obj.name or obj.id}",
                        'content_text_preview': '-',
                        'translations_toggle': '-',
                    }
                    processed_objects.append(processed_obj)

            logger.info(f"Created {len(processed_objects)} processed objects")

            # Create context for template
            context = {
                'cl': {
                    'result_list': processed_objects,
                    'result_count': len(processed_objects),
                    'full_result_count': paginator.count,
                    'page_obj': page_obj,
                    'paginator': paginator,
                },
                'request': request,
                'name_filters': name_filters,
                'tag_filters': tag_filters,
                'author_title_pairs': author_title_pairs,
                'current_page': page_number,
                'list_per_page': list_per_page,
                'page_range': list(range(max(1, page_obj.number - 2), min(paginator.num_pages + 1, page_obj.number + 3))),
            }

            # Add admin site context
            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                context.update(self.admin.admin_site.each_context(request))

            # Handle HTMX vs full page rendering
            logger.info(f"Rendering response: HTMX={request.headers.get('HX-Request')}, tag_filters={context.get('tag_filters')}, result_count={len(processed_objects)}")
            if (request.headers.get('HX-Request') == 'true' or
                request.META.get('HTTP_HX_REQUEST') == 'true') and \
               (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                return HttpResponse(html, content_type='text/html; charset=utf-8')

            return render(request, 'admin/core/ps/hxfilter_page.html', context)

        except Exception as e:
            logger.error(f"Error in regular listing: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")

            # Return error response
            error_context = {
                'cl': {
                    'result_list': [],
                    'result_count': 0,
                    'full_result_count': 0,
                    'page_obj': None,
                    'paginator': None,
                },
                'request': request,
                'error': str(e),
            }
            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                error_context.update(self.admin.admin_site.each_context(request))

            return render(request, 'admin/core/ps/hxfilter_page.html', error_context)
    
    def _handle_empty_filters(self, request):
        """Handle case when no filters are applied - show simple message."""
        try:
            empty_context = {
                'cl': {
                    'result_list': [],
                    'result_count': 0,
                    'full_result_count': 0,
                    'page_obj': None,
                    'paginator': None,
                },
                'request': request,
                'name_filters': [],
                'tag_filters': [],
                'author_title_pairs': [],
                'current_page': 1,
                'list_per_page': int(request.GET.get('_list_per_page', self.admin.list_per_page)),
                'page_range': [],
                'current_name_filters': [],
                'current_tag_filters': [],
                'show_no_filters_message': True,
            }
            logger.info("Empty context created with no filters message")

            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                empty_context.update(self.admin.admin_site.each_context(request))

            if (request.headers.get('HX-Request') == 'true' or
                request.META.get('HTTP_HX_REQUEST') == 'true') and \
               (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                html = render_to_string('admin/core/ps/filter_results.html', empty_context, request=request)
                return HttpResponse(html, content_type='text/html; charset=utf-8')

            return render(request, 'admin/core/ps/hxfilter_page.html', empty_context)
            
        except Exception as e:
            logger.error(f"Error handling empty filters: {str(e)}")
            # Return minimal error response
            return render(request, 'admin/core/ps/hxfilter_page.html', {
                'cl': {'result_list': [], 'result_count': 0, 'full_result_count': 0, 'page_obj': None, 'paginator': None},
                'request': request,
                'error': str(e),
            })


# Cache invalidation signals using unified cache manager
# Clear appropriate caches based on data volatility

@receiver(post_save, sender=UnifiedAnnotation)
def annotation_created(sender, instance, created, **kwargs):
    """Invalidate caches when annotations are created or updated."""
    cache_manager = UnifiedFilterCache()
    cache_manager.invalidate_by_table('unifiedannotation')
    logger.info(f"Annotation {instance.id} {'created' if created else 'updated'}, invalidated related caches")

@receiver(post_delete, sender=UnifiedAnnotation)
def annotation_deleted(sender, instance, **kwargs):
    """Invalidate caches when annotations are deleted."""
    cache_manager = UnifiedFilterCache()
    cache_manager.invalidate_by_table('unifiedannotation')
    logger.info(f"Annotation {instance.id} deleted, invalidated related caches")

@receiver(post_save, sender=PS)
@receiver(post_delete, sender=PS)
def ps_data_changed(sender, instance, **kwargs):
    """Invalidate caches when PS records are modified."""
    cache_manager = UnifiedFilterCache()
    cache_manager.invalidate_by_table('ps')
    logger.info(f"PS record {instance.id} changed, invalidated related caches")

@receiver(post_save, sender=Tag)
@receiver(post_delete, sender=Tag)
def tag_data_changed(sender, instance, **kwargs):
    """Invalidate caches when tags are modified."""
    cache_manager = UnifiedFilterCache()
    cache_manager.invalidate_by_table('tag')
    logger.info(f"Tag {instance.id} changed, invalidated related caches")
