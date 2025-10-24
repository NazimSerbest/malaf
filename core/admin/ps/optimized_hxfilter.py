"""
Optimized hxfilter-with-tags implementation with performance improvements.
"""
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.shortcuts import render
from django.core.paginator import Paginator
from django.core.cache import cache
from core.admin.ps.optimized_filter import OptimizedTagFilter
from core.models import PS
import logging
import time

logger = logging.getLogger(__name__)


class OptimizedHXFilter:
    """Optimized HTMX filter with performance improvements."""
    
    def __init__(self, admin_instance):
        self.admin = admin_instance
        self.optimized_filter = OptimizedTagFilter()
    
    def hxfilter_ps_with_tags_optimized(self, request):
        """Optimized version of hxfilter_ps_with_tags with performance improvements."""
        logger.info(f"Optimized HTMX filter called with params: {request.GET}")
        
        try:
            # Get filter parameters
            name_filters = request.GET.getlist('name_filter')
            title_filters = request.GET.getlist('title_filter')
            tag_filters = request.GET.getlist('tag_filter')
            author_title_pairs = request.GET.getlist('author_title_pair')
            author_filters = request.GET.getlist('author_filter')
            page_number = request.GET.get('p', 1)
            date_from = request.GET.get('date_from', '')
            date_to = request.GET.get('date_to', '')
            
            # Convert author_filter + title_filter combinations to author_title_pairs
            if author_filters and title_filters and not author_title_pairs:
                for author_filter in author_filters:
                    for title_filter in title_filters:
                        pair = f"{author_filter}|||{title_filter}"
                        if pair not in author_title_pairs:
                            author_title_pairs.append(pair)
                author_filters = []
                title_filters = []
            
            # Limit filters to prevent performance issues
            if len(tag_filters) > 15:
                tag_filters = tag_filters[:15]
                logger.warning(f"Tag filters limited to 15. Original count: {len(tag_filters)}")
            
            if len(name_filters) > 10:
                name_filters = name_filters[:10]
                logger.warning(f"Name filters limited to 10. Original count: {len(name_filters)}")
            
            if len(title_filters) > 10:
                title_filters = title_filters[:10]
                logger.warning(f"Title filters limited to 10. Original count: {len(title_filters)}")
            
            # Check if we have any filters
            has_filters = bool(name_filters or title_filters or tag_filters or author_title_pairs)
            
            if not has_filters:
                return self._handle_empty_filters(request)
            
            # Use optimized filter to get queryset
            start_time = time.time()
            queryset = self.optimized_filter.get_optimized_queryset(
                name_filters=name_filters,
                title_filters=title_filters,
                tag_filters=tag_filters,
                author_title_pairs=author_title_pairs,
                date_from=date_from,
                date_to=date_to,
                user=request.user
            )
            filter_time = time.time() - start_time
            
            # Get dynamic page size
            list_per_page = request.GET.get('_list_per_page', str(self.admin.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.admin.list_per_page
            
            logger.info(f"Filtering took {filter_time:.3f}s, using page size: {list_per_page}")
            
            # Avoid implicit COUNT() on complex annotated querysets by paginating IDs
            # Materialize IDs to avoid DB COUNT(); capped upstream to 1000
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
            
            # Prefetch UnifiedAnnotation + Tag data in bulk to avoid N+1 in name_display
            from core.models import UnifiedAnnotation, Tag
            page_ids = list(page_ids)
            annotations_qs = UnifiedAnnotation.objects.filter(
                source_type='ps', target_type='tag', source_id__in=page_ids
            )
            # Build map: ps_id -> list of dicts with tag info and snippet
            ps_id_to_tag_links = {}
            # Also keep full annotations grouped by ps for content preview building
            ps_id_to_annotations = {}
            # Fetch all referenced tags in one query
            tag_ids = set(annotations_qs.values_list('target_id', flat=True))
            tags_map = {t.id: t for t in Tag.objects.filter(id__in=tag_ids)} if tag_ids else {}
            for ua in annotations_qs:
                tag_obj = tags_map.get(ua.target_id)
                # Use graceful fallback when Tag row is missing from tags_map
                name = (getattr(tag_obj, 'name', None) if tag_obj else None) or (getattr(ua, 'target_name', None) or '')
                rgb = (getattr(tag_obj, 'rgb', None) if tag_obj else None) or '#666666'
                code = str(getattr(tag_obj, 'id', None) if tag_obj else (getattr(ua, 'target_id', None) or ''))
                if not name or not code:
                    # Skip only if we truly have no identifiable data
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

            # Prefetch PS2 by name for translations_toggle (isolated)
            try:
                from core.models import PS2
                page_names = [obj.name for obj in page_obj.object_list if obj.name]
                ps2_map = {p.name: p for p in PS2.objects.filter(name__in=page_names).only('name', 'translations')}
            except Exception:
                ps2_map = {}

            # Also fetch clean text from ps_fts for visibility and performance (isolated)
            ps_id_to_clean_text = {}
            try:
                from django.db import connection
                if page_ids:
                    # Use parameterized IN clause
                    placeholders = ','.join(['?'] * len(page_ids)) if connection.vendor == 'sqlite' else ','.join(['%s'] * len(page_ids))
                    sql = f"SELECT rowid, content_text FROM ps_fts WHERE rowid IN ({placeholders})"
                    with connection.cursor() as cursor:
                        cursor.execute(sql, page_ids)
                        for rowid, content_text in cursor.fetchall():
                            ps_id_to_clean_text[int(rowid)] = content_text or ''
            except Exception:
                ps_id_to_clean_text = {}

            # Process objects to add computed properties using prefetched data
            processed_objects = []
            for obj in page_objects_sorted:
                # Build name_display HTML here using same structure as admin.name_display
                # but using prefetched tag links to avoid per-row queries
                from django.utils.safestring import mark_safe
                from django.utils.html import escape

                name = obj.name or f"PS {obj.pk}"
                author_text = obj.author or ''
                title_text = obj.title or ''
                number_parts = []
                if obj.passage_level1_number:
                    number_parts.append(obj.passage_level1_number)
                if obj.passage_level2_number:
                    number_parts.append(obj.passage_level2_number)
                if obj.passage_level3_number:
                    number_parts.append(obj.passage_level3_number)
                numbers_text = '.'.join(number_parts)
                line1 = escape(author_text) if author_text else ''
                second_line_segments = []
                if title_text:
                    second_line_segments.append(f"<i>{escape(title_text)}</i>")
                if numbers_text:
                    if second_line_segments:
                        second_line_segments.append(f" {escape(numbers_text)}")
                    else:
                        second_line_segments.append(escape(numbers_text))
                line2 = ''.join(second_line_segments)

                # Use prefetched tag links
                names_html = ''
                tag_links = ps_id_to_tag_links.get(obj.id, [])
                if tag_links:
                    # Group by rgb and dedupe by name
                    color_groups = {}
                    seen_names = set()
                    for link in tag_links:
                        tag_name = link['name']
                        if tag_name in seen_names:
                            continue
                        seen_names.add(tag_name)
                        rgb = link['rgb']
                        code = link['code']
                        url = ''
                        try:
                            from django.urls import reverse
                            url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={code}'
                        except Exception:
                            url = '#'
                        color_groups.setdefault(rgb, []).append({
                            'name': tag_name,
                            'rgb': rgb,
                            'url': url,
                            'code': code,
                            'snippet': link['snippet']
                        })

                    color_lines = []
                    for rgb, objects in color_groups.items():
                        color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                            f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    names_html = ''.join(color_lines)

                display_html = f"<div style=\"line-height: 1.2;\">{line1}<br/>{line2}</div>"
                buttons_html = f'''
                    <div class="name-cell-with-controls">
                        <div>
                            <a href="/admin/core/ps/{obj.id}/change/" target="_blank" class="ps-name-hover" data-ps-name="{escape(name)}" style="font-weight: bold; color: #007cba; text-decoration: none;">{display_html}</a>
                            <button class="annotation-remove-btn" style="background: #dc3545; color: white; border: none; padding: 2px 6px; border-radius: 2px; cursor: pointer; font-size: 10px; margin-left: 8px;">-</button>
                            <button class="annotation-add-btn" style="background: #007cba; color: white; border: none; padding: 2px 6px; border-radius: 2px; cursor: pointer; font-size: 10px;">+</button>
                        </div>
                        <div class="linked-names-below" style="font-size: 11px; margin-top: 4px;">{names_html}</div>
                    </div>
                '''

                # Build content_text_preview using prefetched annotations (avoid get_target_object per ann)
                # FTS always covers content_text
                text = ps_id_to_clean_text.get(obj.id)
                if not text:
                    # Fallback: fetch content_text from PS if FTS content is unavailable
                    try:
                        text = PS.objects.only('id', 'content_text').get(id=obj.id).content_text or ''
                    except Exception:
                        text = ''
                
                if not text:
                    content_text_preview = '-'
                else:
                    anns = ps_id_to_annotations.get(obj.id, [])
                    if not anns:
                        content_text_preview = text
                    else:
                        boundaries = []
                        for ua in anns:
                            boundaries.append((ua.start_offset, 'start', ua))
                            boundaries.append((ua.end_offset, 'end', ua))
                        boundaries.sort(key=lambda x: x[0])
                        html_parts = []
                        current = set()
                        last_pos = 0
                        for pos, btype, ua in boundaries:
                            if pos > last_pos:
                                segment = escape(text[last_pos:pos])
                                if current:
                                    tag_codes = [str(u.target_id) for u in current if u.target_id]
                                    tag_names = [tags_map[u.target_id].name for u in current if u.target_id in tags_map]
                                    annotation_ids = [str(u.id) for u in current]
                                    span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{segment}</span>'
                                    html_parts.append(span_html)
                                else:
                                    html_parts.append(segment)
                            if btype == 'start':
                                # Only add if the instance has a primary key (is saved)
                                if ua.pk is not None:
                                    current.add(ua)
                            else:
                                # Only discard if the instance has a primary key (is saved)
                                if ua.pk is not None:
                                    current.discard(ua)
                            last_pos = pos
                        if last_pos < len(text):
                            segment = escape(text[last_pos:])
                            if current:
                                tag_codes = [str(u.target_id) for u in current if u.target_id]
                                tag_names = [tags_map[u.target_id].name for u in current if u.target_id in tags_map]
                                annotation_ids = [str(u.id) for u in current]
                                span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{segment}</span>'
                                html_parts.append(span_html)
                            else:
                                html_parts.append(segment)
                        content_text_preview = ''.join(html_parts)

                # Ensure visibility regardless of external CSS (e.g., post-cap styles)
                if content_text_preview and content_text_preview != '-':
                    content_text_preview = f'<div style="white-space: pre-wrap; color: initial; display: block;">{content_text_preview}</div>'

                # Build translations_toggle using prefetched PS2
                translations_html = '-'
                try:
                    ps2 = ps2_map.get(obj.name)
                    translations_text = ps2.translations if ps2 and getattr(ps2, 'translations', None) else ''
                    translations_html = self.admin._render_toggle_column(translations_text, obj.id, 'translations', obj=obj) if translations_text else '-'
                except Exception:
                    translations_html = '-'

                processed_obj = {
                    'id': obj.id,
                    'name': obj.name,
                    'name_display': mark_safe(buttons_html),
                    'content_text_preview': content_text_preview,
                    'translations_toggle': translations_html,
                }
                processed_objects.append(processed_obj)
            
            # Build context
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
                'current_page': int(page_number) if page_number and page_number != 'NaN' else 1,
                'list_per_page': list_per_page,
                'page_range': paginator.get_elided_page_range(
                    number=int(page_number) if page_number and page_number != 'NaN' else 1, 
                    on_each_side=2, 
                    on_ends=1
                ),
                'current_name_filters': name_filters,
                'current_tag_filters': tag_filters,
                'filter_time': filter_time,
            }
            
            # Add admin site context
            if hasattr(self.admin, 'admin_site') and self.admin.admin_site:
                context.update(self.admin.admin_site.each_context(request))
            
            # Handle HTMX requests
            if (request.headers.get('HX-Request') == 'true' or 
                request.META.get('HTTP_HX_REQUEST') == 'true') and \
               (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                return HttpResponse(html, content_type='text/html; charset=utf-8')
            
            return render(request, 'admin/core/ps/hxfilter_page.html', context)
            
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
    
    def _handle_empty_filters(self, request):
        """Handle case when no filters are applied."""
        try:
            # Get sort parameters
            sort_by = request.GET.get('sort', 'author')
            sort_order = request.GET.get('order', 'asc')
            
            if sort_by not in ['author', 'date']:
                sort_by = 'author'
            if sort_order not in ['asc', 'desc']:
                sort_order = 'asc'
            
            # Try to get cached unique rows
            cache_key = f'ps_unique_rows_table_{sort_by}_{sort_order}'
            unique_rows = cache.get(cache_key)
            
            if unique_rows is None:
                # Build unique rows with optimized query
                sort_prefix = '' if sort_order == 'asc' else '-'
                
                unique_qs = (
                    PS.objects
                    .filter(lang__isnull=False).exclude(lang='')
                    .filter(author__isnull=False).exclude(author='')
                    .filter(title__isnull=False).exclude(title='')
                    .values('lang', 'author', 'title', 'date', 'source')
                    .order_by(f'{sort_prefix}{sort_by}', 'lang', 'title', 'source')
                    .distinct()
                )
                
                # Safety cap
                unique_rows = list(unique_qs[:5000])
                logger.info(f"Found {len(unique_rows)} unique rows for empty filters")
                cache.set(cache_key, unique_rows, 86400)  # 24 hours
            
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
                'unique_rows': unique_rows,
                'current_sort': sort_by,
                'current_order': sort_order,
            }
            logger.info(f"Empty context created with {len(unique_rows)} unique rows")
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
