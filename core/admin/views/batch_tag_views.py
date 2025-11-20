from django.shortcuts import render, redirect
from django.db import models
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.utils import timezone
from core.models import PS, Tag, UnifiedAnnotation
from core.services.batch_tag_service import BatchTagService
from core.services.tag_service import TagService
import uuid
import logging
import unicodedata

logger = logging.getLogger(__name__)
def _normalize_query_term(s: str) -> str:
    return unicodedata.normalize('NFC', s or '').strip()

def _common_prefix(a: str, b: str) -> str:
    m = min(len(a), len(b))
    i = 0
    while i < m and a[i] == b[i]:
        i += 1
    return a[:i]

def _build_prefix_set(snippets, min_prefix: int = 3, max_prefix: int = 24):
    terms = sorted({ _normalize_query_term(s) for s in (snippets or []) if s and s.strip() })
    if not terms:
        return set()
    prefixes = set()
    group = [terms[0]]

    def flush_group(g):
        if not g:
            return
        if len(g) == 1:
            t = g[0]
            if len(t) >= min_prefix:
                prefixes.add(t[:max_prefix])
            return
        p = g[0]
        for t in g[1:]:
            p = _common_prefix(p, t)
            if not p:
                break
        p = p[:max_prefix]
        if len(p) >= min_prefix:
            prefixes.add(p)
        else:
            for t in g:
                if len(t) >= min_prefix:
                    prefixes.add(t[:max_prefix])

    for prev, cur in zip(terms, terms[1:]):
        cp = _common_prefix(prev, cur)
        if len(cp) >= min_prefix:
            group.append(cur)
        else:
            flush_group(group)
            group = [cur]
    flush_group(group)
    # Prune: keep only longest unique prefixes. If a prefix is a strict prefix of another included prefix, drop the shorter one.
    longest = set(prefixes)
    for p in list(prefixes):
        for q in prefixes:
            if p != q and q.startswith(p):
                if len(q) > len(p):
                    if p in longest:
                        longest.discard(p)
                        break
    # Also drop 3-length prefixes when a longer prefix of the same base exists
    return longest

def _sqlite_fts_ready():
    from django.db import connection
    if connection.vendor != 'sqlite':
        return False
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ps_fts'")
            return c.fetchone() is not None
    except Exception:
        return False

def _build_match_from_prefixes(prefixes):
    parts = []
    for p in prefixes:
        if not p:
            continue
        # Use explicit prefix operator to leverage FTS5 prefix indexes
        # Avoid quoting to keep prefix operator effective; escape internal quotes if any
        parts.append(f"{p}*")
    return ' OR '.join(parts)

def _swap_acute_grave(term: str) -> str:
    s = unicodedata.normalize('NFD', term)
    swapped = []
    for ch in s:
        code = ord(ch)
        if code == 0x0301:  # acute
            swapped.append('\u0300')
        elif code == 0x0300:  # grave
            swapped.append('\u0301')
        else:
            swapped.append(ch)
    return unicodedata.normalize('NFC', ''.join(swapped))

def _relaxed_diacritic_equal(a: str, b: str) -> bool:
    if a == b:
        return True
    na = unicodedata.normalize('NFD', a)
    nb = unicodedata.normalize('NFD', b)
    # Compare character by character collapsing acute/grave equivalence
    ia = ib = 0
    while ia < len(na) and ib < len(nb):
        cha = na[ia]
        chb = nb[ib]
        # If base letters differ, fail
        if unicodedata.combining(cha) == 0 and unicodedata.combining(chb) == 0:
            if cha != chb:
                return False
            ia += 1
            ib += 1
            # Consume combining marks for both and compare sets with acute~grave collapsed
            marks_a = []
            while ia < len(na) and unicodedata.combining(na[ia]) != 0:
                marks_a.append(na[ia])
                ia += 1
            marks_b = []
            while ib < len(nb) and unicodedata.combining(nb[ib]) != 0:
                marks_b.append(nb[ib])
                ib += 1
            def norm_marks(ms):
                return sorted('G' if m == '\u0300' else 'A' if m == '\u0301' else m for m in ms)
            if norm_marks(marks_a) != norm_marks(marks_b):
                return False
        else:
            # Unexpected combining at different positions
            return False
    return ia == len(na) and ib == len(nb)


@staff_member_required
def batch_tag_view(request):
    """Main batch tagging view - supports both auto and semi endpoints"""
    batch_tag_service = BatchTagService()
    tag_service = TagService()
    
    # Get available tags
    available_tags = Tag.objects.all().order_by('name')
    
    # Get batch tag history
    history = batch_tag_service.get_batch_tag_history(limit=10)
    
    # Get statistics
    total_ps_records = PS.objects.count()
    total_tags = Tag.objects.count()
    # Count PS records that have any UnifiedAnnotation entries
    try:
        annotated_records = UnifiedAnnotation.objects.filter(source_type='ps').values('source_id').distinct().count()
    except Exception:
        annotated_records = 0
    
    from django.utils.timezone import localtime
    import json

    # Get tag hierarchy for the frontend
    tag_hierarchy = tag_service.get_tag_hierarchy()
    tag_hierarchy_json = json.dumps(tag_hierarchy)

    context = {
        'available_tags': available_tags,
        'history': history,
        'total_ps_records': total_ps_records,
        'total_tags': total_tags,
        'tagged_records': annotated_records,  # Updated to use annotations
        'current_date': localtime(timezone.now()),
        'tag_hierarchy_json': tag_hierarchy_json,
        'title': 'Batch Tagging'
    }
    
    # Render the auto tagging template (semi tagging has been removed)
    context['title'] = 'Batch Annotation'
    return render(request, 'admin/batch_tag.html', context)


@staff_member_required
def batch_tag_preview_view(request):
    """Optimized preview batch tagging operation with efficient snippet location"""
    from django.http import JsonResponse
    from django.template.loader import render_to_string
    from core.models import PS, Tag, UnifiedAnnotation
    from django.db.models import Q
    from django.core.cache import cache
    import json
    import time
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        from django.utils import timezone
        from django.utils import timezone
        start_time = time.time()
        start_time_iso = timezone.now().isoformat()
        start_time_iso = timezone.now().isoformat()
        data = json.loads(request.body)
        selected_tags = data.get('selected_tags', [])
        filter_data = data.get('filter_data', {})
        snippets = filter_data.get('snippets', [])
        text_filters = filter_data.get('text_filters', [])
        case_sensitive = bool(filter_data.get('case_sensitive', False))
        accent_sensitive = bool(filter_data.get('accent_sensitive', True))
        snippet_lang_mode = filter_data.get('snippet_lang_mode', 'auto')
        
        # OPTIMIZATION 5: Check cache for preview results to avoid repeated processing
        cache_key = f"preview_{hash(str(sorted(selected_tags)) + str(snippets) + str(text_filters) + str(case_sensitive) + str(snippet_lang_mode))}"
        cached_result = cache.get(cache_key)
        if cached_result:
            return JsonResponse({
                'success': True,
                'preview_html': cached_result['preview_html'],
                'total_records': cached_result['total_records'],
                'total_actions': cached_result['total_actions'],
                'total_skips': cached_result['total_skips'],
                'processing_time': 0.01,  # Very fast for cached results
                'processed_count': cached_result.get('processed_count', 0),
                'cached': True
            })
        
        if not selected_tags:
            return JsonResponse({'success': False, 'error': 'No tags selected. Please select at least one tag from the dropdown.'})
        
        if not snippets:
            return JsonResponse({'success': False, 'error': 'No snippets provided. Please enter at least one text snippet to search for.'})
        
        # Get tag objects
        tags = list(Tag.objects.filter(id__in=selected_tags))
        if len(tags) != len(selected_tags):
            missing_tags = set(selected_tags) - set(str(tag.id) for tag in tags)
            return JsonResponse({
                'success': False, 
                'error': f'Some tags not found: {", ".join(missing_tags)}. Please select valid tags from the dropdown.'
            })
        
        # Check for too many text filters and warn user
        if text_filters and len(text_filters) > 100:
            return JsonResponse({
                'success': False, 
                'error': f'Too many text filters selected ({len(text_filters)}). Please select fewer than 100 text filters for better performance.'
            })
        
        # OPTIMIZATION 1: Use database-level filtering with chunked queries to avoid expression tree overflow
        # Process snippets in chunks to prevent "Expression tree is too large" error
        chunk_size = 50  # Process snippets in chunks of 50 to avoid database expression tree limits
        preview_limit = 1000  # Reasonable limit for preview
        
        # Apply text filters first to reduce the dataset
        if text_filters:
            # Limit text filters to prevent database expression tree overflow
            max_text_filters = 100  # Limit to 100 text filters for performance
            if len(text_filters) > max_text_filters:
                # For very large text filter lists, sample them to avoid performance issues
                import random
                text_filters = random.sample(text_filters, max_text_filters)
                logger.warning(f"Text filters limited from {len(text_filters)} to {max_text_filters} for performance")
            
            # Process text filters in chunks to avoid expression tree overflow
            text_filter_chunk_size = 20  # Process text filters in chunks of 20
            ps_ids = set()
            
            for i in range(0, len(text_filters), text_filter_chunk_size):
                chunk_filters = text_filters[i:i + text_filter_chunk_size]
                text_filter_query = Q()
                for filter_name in chunk_filters:
                    text_filter_query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
                
                # Get PS IDs that match this chunk of text filters
                chunk_ps_ids = PS.objects.filter(text_filter_query).values_list('id', flat=True)
                ps_ids.update(chunk_ps_ids)
                
                # Early termination if we have enough results
                if len(ps_ids) >= preview_limit:
                    break
            
            # Convert to list and limit
            ps_ids = list(ps_ids)[:preview_limit]
            base_queryset = PS.objects.filter(id__in=ps_ids)
        else:
            base_queryset = PS.objects.all()
        
        # Prefer SQLite FTS with prefixes when available and case-insensitive
        use_fts = _sqlite_fts_ready() and not case_sensitive and accent_sensitive
        if use_fts:
            from django.db import connection
            prefixes = _build_prefix_set(snippets, min_prefix=3, max_prefix=24)
            match = _build_match_from_prefixes(prefixes) if prefixes else ''
            if not match:
                # fallback to direct terms
                terms = [unicodedata.normalize('NFC', s).strip() for s in (snippets or []) if s and s.strip()]
                match = ' OR '.join([f'"{t}"' for t in terms])
            where_extra = []
            params = []
            if text_filters:
                tf = []
                for name in text_filters:
                    tf.append("(core_ps.lang LIKE ? OR core_ps.author LIKE ? OR core_ps.title LIKE ?)")
                    like = f"%{name}%"
                    params.extend([like, like, like])
                where_extra.append("(" + " OR ".join(tf) + ")")
            extra_clause = ("WHERE " + " AND ".join(where_extra)) if where_extra else ""
            and_keyword = ("AND" if where_extra else "WHERE")
            escaped_match = match.replace("'", "''")  # Escape single quotes
            sql = f"""
                SELECT core_ps.id
                FROM core_ps
                JOIN ps_fts ON ps_fts.rowid = core_ps.id
                {extra_clause}
                {and_keyword} ps_fts MATCH '{escaped_match}'
                LIMIT {preview_limit}
            """
            try:
                with connection.cursor() as cursor:
                    cursor.execute(sql, params)
                    ps_ids = [row[0] for row in cursor.fetchall()]
                ps_records = PS.objects.filter(id__in=ps_ids)
            except Exception:
                ps_records = base_queryset[:preview_limit]
        elif len(snippets) > 200:
            # Use raw SQL for very large snippet lists to avoid Django ORM limitations
            from django.db import connection
            
            # Limit snippets to prevent query complexity
            max_snippets = 200
            if len(snippets) > max_snippets:
                # For extremely large lists, sample snippets to avoid performance issues
                import random
                snippets_to_use = random.sample(snippets, max_snippets)
            else:
                snippets_to_use = snippets
            
            # Build a more efficient query using raw SQL
            snippet_conditions = []
            params = []
            
            for snippet in snippets_to_use:
                if case_sensitive:
                    snippet_conditions.append("content_text LIKE %s")
                else:
                    snippet_conditions.append("LOWER(content_text) LIKE LOWER(%s)")
                params.append(f"%{snippet}%")
            
            # Apply text filters in raw SQL
            text_filter_conditions = []
            if text_filters:
                for filter_name in text_filters:
                    text_filter_conditions.append("(lang LIKE %s OR author LIKE %s OR title LIKE %s)")
                    params.extend([f"%{filter_name}%", f"%{filter_name}%", f"%{filter_name}%"])
            
            # Build the complete query
            where_clauses = []
            if snippet_conditions:
                where_clauses.append(f"({' OR '.join(snippet_conditions)})")
            if text_filter_conditions:
                where_clauses.append(f"({' OR '.join(text_filter_conditions)})")
            
            where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"
            
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"""
                        SELECT id FROM core_ps 
                        WHERE {where_clause}
                        LIMIT %s
                    """, params + [preview_limit])
                    
                    ps_ids = [row[0] for row in cursor.fetchall()]
                
                ps_records = PS.objects.filter(id__in=ps_ids)
            except Exception as e:
                # Fallback to simple approach if raw SQL fails
                logger.warning(f"Raw SQL query failed, falling back to simple approach: {e}")
                ps_records = base_queryset[:preview_limit]
        else:
            # Use chunked Django ORM queries for smaller snippet lists
            ps_ids = set()
            for i in range(0, len(snippets), chunk_size):
                chunk_snippets = snippets[i:i + chunk_size]
                snippet_query = Q()
                for snippet in chunk_snippets:
                    if case_sensitive:
                        snippet_query |= Q(content_text__contains=snippet)
                    else:
                        snippet_query |= Q(content_text__icontains=snippet)
                
                # Get PS IDs that match this chunk of snippets
                chunk_ps_ids = base_queryset.filter(snippet_query).values_list('id', flat=True)
                ps_ids.update(chunk_ps_ids)
                
                # Early termination if we have enough results
                if len(ps_ids) >= preview_limit:
                    break
            
            # Convert to list and limit
            ps_ids = list(ps_ids)[:preview_limit]
            ps_records = PS.objects.filter(id__in=ps_ids)
        
        # OPTIMIZATION 2: Limit the initial queryset to prevent processing too many records
        ps_records = ps_records[:preview_limit]
        
        if not ps_records.exists():
            return JsonResponse({
                'success': True,
                'preview_html': render_to_string('admin/batch_tag_preview.html', {
                    'preview_data': [],
                    'tags': tags,
                    'snippets': snippets,
                    'text_filters': text_filters,
                    'total_records': 0,
                    'total_actions': 0,
                    'total_skips': 0,
                    'skipped_count': 0,
                    'skipped_data': [],
                    'is_remove_operation': False
                }),
                'total_records': 0,
                'total_actions': 0,
                'total_skips': 0
            })
        
        # OPTIMIZATION 3: Pre-fetch existing annotations to avoid N+1 queries
        tag_ids = [tag.id for tag in tags]
        ps_ids = list(ps_records.values_list('id', flat=True))
        
        # Use bulk query to get all existing annotations
        existing_annotations = {}
        if ps_ids and tag_ids:
            annotations_qs = UnifiedAnnotation.objects.filter(
                source_type='ps',
                target_type='tag',
                target_id__in=tag_ids,
                source_id__in=ps_ids
            ).values('source_id', 'target_id', 'start_offset', 'end_offset')
            
            for ann in annotations_qs:
                key = (ann['source_id'], ann['target_id'])
                if key not in existing_annotations:
                    existing_annotations[key] = set()
                existing_annotations[key].add((ann['start_offset'], ann['end_offset']))
        
        # OPTIMIZATION 4: Use the new optimized preview method for each tag
        from core.services.batch_tag_service import BatchTagService
        batch_tag_service = BatchTagService()
        
        preview_data = []
        skipped_data = []
        total_actions = 0
        total_skips = 0
        processed_count = 0
        
        # Use the optimized preview method for each tag
        for tag in tags:
            # Build search criteria for this tag
            search_criteria = {
                'text_filters': text_filters,
                'snippets': snippets,
                'case_sensitive': case_sensitive
            }
            
            # Get optimized preview data for this tag
            tag_preview_result = batch_tag_service.preview_batch_tag_optimized(
                model_name='ps',
                search_criteria=search_criteria,
                tag_code=tag.id,
                action='add',
                preview_limit=500,  # Limit for performance
                snippet_lang_mode=snippet_lang_mode
            )
            
            if tag_preview_result.get('success'):
                # Add tag information to each preview item
                if tag_preview_result.get('preview_data'):
                    for item in tag_preview_result['preview_data']:
                        item['tags'] = [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}]
                        preview_data.append(item)
                    total_actions += len(tag_preview_result['preview_data'])
                
                # Collect skipped data
                if tag_preview_result.get('skipped_data'):
                    for item in tag_preview_result['skipped_data']:
                        item['tags'] = [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}]
                        skipped_data.append(item)
                    total_skips += len(tag_preview_result['skipped_data'])
            
            # Early termination if we have enough preview data
            if len(preview_data) >= 500:
                break
        
        processing_time = time.time() - start_time
        
        # Render preview HTML
        preview_html = render_to_string('admin/batch_tag_preview.html', {
            'preview_data': preview_data,
            'tags': tags,
            'snippets': snippets,
            'text_filters': text_filters,
            'total_records': len(preview_data),
            'total_actions': total_actions,
            'total_skips': total_skips,
            'skipped_count': total_skips,
            'skipped_data': skipped_data,
            'is_remove_operation': False,
            'processing_time': f"{processing_time:.2f}s",
            'processed_count': processed_count
        })
        
        # Cache the result for 5 minutes to avoid repeated processing
        cache_data = {
            'preview_html': preview_html,
            'total_records': len(preview_data),
            'total_actions': total_actions,
            'total_skips': total_skips,
            'processed_count': processed_count
        }
        cache.set(cache_key, cache_data, 300)  # 5 minutes cache
        
        return JsonResponse({
            'success': True,
            'preview_html': preview_html,
            'total_records': len(preview_data),
            'total_actions': total_actions,
            'total_skips': total_skips,
            'processing_time': processing_time,
            'processed_count': processed_count,
            'cached': False
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_add_view(request):
    """Execute batch tag add operation"""
    from django.http import JsonResponse
    from core.models import PS, Tag, BatchTagCommandLog, BatchTagLog, UserProfile
    from django.db.models import Q
    import json
    import time
    
    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False, 
            'error': 'You do not have permission to create annotations. Please contact an administrator.'
        }, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        selected_tags = data.get('selected_tags', [])
        selected_actions = data.get('selected_actions', [])
        
        # Handle selected_actions format (new annotation-based system)
        if selected_actions:
            return _handle_selected_actions(request, data, selected_actions, selected_tags)
        
        # Handle both old format (snippets at top level) and new format (snippets in filter_data)
        filter_data = data.get('filter_data', {})
        if filter_data:
            snippets = filter_data.get('snippets', [])
            text_filters = filter_data.get('text_filters', [])
            case_sensitive = bool(filter_data.get('case_sensitive', False))
            accent_sensitive = bool(filter_data.get('accent_sensitive', True))
        else:
            snippets = data.get('snippets', [])
            text_filters = data.get('text_filters', [])
            case_sensitive = False
            accent_sensitive = True
        
        if not selected_tags:
            return JsonResponse({'success': False, 'error': 'No tags selected. Please select at least one tag from the dropdown.'})
        
        if not snippets:
            return JsonResponse({'success': False, 'error': 'No snippets provided. Please enter at least one text snippet to search for.'})
        
        # Get tag objects
        tags = list(Tag.objects.filter(id__in=selected_tags))
        if len(tags) != len(selected_tags):
            missing_tags = set(selected_tags) - set(str(tag.id) for tag in tags)
            return JsonResponse({
                'success': False, 
                'error': f'Some tags not found: {", ".join(missing_tags)}. Please select valid tags from the dropdown.'
            })
        
        # Build PS candidates using FTS first when available, then intersect with text filters
        ps_records = PS.objects.all()
        try:
            if _sqlite_fts_ready() and snippets:
                from django.db import connection
                prefixes = _build_prefix_set(snippets, min_prefix=3, max_prefix=24)
                match = _build_match_from_prefixes(prefixes) if prefixes else ''
                if not match:
                    terms = [unicodedata.normalize('NFC', s).strip() for s in (snippets or []) if s and s.strip()]
                    match = ' OR '.join([f'"{t}"' for t in terms])
                # Build optional text filter clauses directly in SQL to reduce candidate ids early
                where_extra = []
                params = []
                if text_filters:
                    tf_clauses = []
                    for name in text_filters:
                        tf_clauses.append("(core_ps.lang LIKE ? OR core_ps.author LIKE ? OR core_ps.title LIKE ?)")
                        like = f"%{name}%"
                        params.extend([like, like, like])
                    where_extra.append("(" + " OR ".join(tf_clauses) + ")")
                extra_clause = ("WHERE " + " AND ".join(where_extra)) if where_extra else ""
                and_keyword = ("AND" if where_extra else "WHERE")
                escaped_match = match.replace("'", "''").replace('"', '""')
                sql = f"""
                    SELECT core_ps.id
                    FROM core_ps
                    JOIN ps_fts ON ps_fts.rowid = core_ps.id
                    {extra_clause}
                    {and_keyword} ps_fts MATCH '{escaped_match}'
                """
                with connection.cursor() as c:
                    c.execute(sql, params)
                    ids = [row[0] for row in c.fetchall()]
                ps_records = PS.objects.filter(id__in=ids)
            else:
                # Fall back to ORM filters if no FTS or no snippets
                if text_filters:
                    query = Q()
                    for filter_name in text_filters:
                        query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
                    ps_records = PS.objects.filter(query)
        except Exception:
            # On any FTS error, fall back to prior behavior
            if text_filters:
                query = Q()
                for filter_name in text_filters:
                    query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
                ps_records = PS.objects.filter(query)
        
        start_time = time.time()
        
        # Generate operation ID for progress tracking
        import uuid
        operation_id = str(uuid.uuid4())

        # Acquire global lock to prevent concurrent operations
        lock_acquired = False
        try:
            lock_acquired = batch_tag_service.acquire_operation_lock(operation_id)
            if not lock_acquired:
                locked = batch_tag_service.get_current_locked_operation()
                return JsonResponse({'success': False, 'error': f'Another batch operation is already running (id={locked}). Please wait until it completes.'}, status=409)
            
            # If possible, prefilter PS by FTS prefix matches to reduce workload
            try:
                if _sqlite_fts_ready() and snippets:
                    from django.db import connection
                    prefixes = _build_prefix_set(snippets, min_prefix=3, max_prefix=24)
                    match = _build_match_from_prefixes(prefixes) if prefixes else ''
                    if not match:
                        terms = [unicodedata.normalize('NFC', s).strip() for s in (snippets or []) if s and s.strip()]
                        match = ' OR '.join([f'"{t}"' for t in terms])
                    # Use Django ORM for text_filters, then FTS for snippets
                    if text_filters:
                        from django.db.models import Q
                        query = Q()
                        for name in text_filters:
                            query |= Q(lang__icontains=name) | Q(author__icontains=name) | Q(title__icontains=name)
                        ps_records = ps_records.filter(query)
                    
            # Apply FTS filtering (now redundant but kept for safety if ps_records came broader)
                    escaped_match = match.replace("'", "''")  # Escape single quotes
                    sql = f"""
                        SELECT core_ps.id
                        FROM core_ps
                        JOIN ps_fts ON ps_fts.rowid = core_ps.id
                        WHERE ps_fts MATCH '{escaped_match}'
                    """
                    with connection.cursor() as c:
                        try:
                            c.execute(sql)
                            fts_ids = [row[0] for row in c.fetchall()]
                        except Exception as exec_err:
                            logger.error(
                                f"FTS prefilter SQL error for action {i+1}: {exec_err}. match=<{match}>. SQL=\n{sql}"
                            )
                            raise
                    if fts_ids:
                        ps_records = ps_records.filter(id__in=fts_ids)
            except Exception:
                pass

            # Use batch tag service to add annotations
            batch_tag_service = BatchTagService()
            total_annotations_added = 0
            total_skipped = 0
            updated_count = 0
            created_annotations = []  # Track created annotations for undo
            
            # Determine annotation type based on endpoint
            annotation_type = 'Semi-Auto' if 'semi' in request.path else 'Auto'
            
            # Initialize progress tracking
            total_records = ps_records.count()
            batch_tag_service._update_progress(operation_id, 0, total_records, 'processing', 'Starting batch tag operation...')
            
            for i, ps in enumerate(ps_records):
                if not ps.content_text:
                    logger.info(f"Skipping PS {ps.id} - no content text")
                    continue
                
                logger.info(f"Processing PS {ps.id} ({i + 1}/{total_records})")
                
                try:
                    # Get annotations that will be created before actually creating them
                    added, skipped, annotations = batch_tag_service._add_annotations_to_record_with_tracking(
                        ps, tags, 'ps', request.user, snippets, True, annotation_type, case_sensitive, None, None, snippet_lang_mode
                    )
                    
                except Exception as e:
                    logger.error(f"Error processing PS {ps.id}: {e}")
                    continue
                
                total_annotations_added += added
                total_skipped += skipped
                created_annotations.extend(annotations)
                
                # Debug logging
                logger.info(f"PS {ps.id}: added={added}, skipped={skipped}, total_created={len(created_annotations)}")
                
                if added > 0 or skipped > 0:
                    updated_count += 1
                
                # Update progress
                batch_tag_service._update_progress(
                    operation_id, 
                    i + 1, 
                    total_records, 
                    'processing', 
                    f'Processing PS records... {i + 1}/{total_records}'
                )
            
            execution_time = int((time.time() - start_time) * 1000)

            # Send signals to properly invalidate caches at the end of the batch add operation
            try:
                from core.signals import invalidate_cache_signal, rebuild_search_indexes_signal
                invalidate_cache_signal.send(sender=None)
                rebuild_search_indexes_signal.send(sender=None)
            except Exception as e:
                logger.error(f"Error sending cache invalidation signals: {str(e)}")

            # Mark operation as completed
            batch_tag_service._update_progress(
                operation_id, 
                total_records, 
                total_records, 
                'completed', 
                f'Completed! Added {total_annotations_added} annotations, processed {updated_count} PS records.'
            )
            
            # Create command log entry
            command_log = BatchTagCommandLog.objects.create(
                user=request.user,
                command_type='add',
                tag_codes=selected_tags,
                tag_names=[tag.name for tag in tags],
                snippets=snippets,
                text_filters=text_filters,
                total_ps_processed=updated_count,
                total_tags_added=total_annotations_added,
                total_skipped=total_skipped,
                details='Single-batch add operation',
                execution_time_ms=execution_time
            )
            
            # Debug logging for undo data
            logger.info(f"Creating undo log with {len(created_annotations)} annotations")
            logger.info(f"Total annotations added: {total_annotations_added}")
            
            # Create undo log entry with modern annotation-based format
            undo_data = {
                'tag_codes': selected_tags,
                'tag_names': [tag.name for tag in tags],
                'selected_snippets': snippets,  # Log the selected snippets
                'text_filters': text_filters,
                'annotations_added': [
                    {
                        'annotation_id': ann.id,
                        'source_type': ann.source_type,
                        'source_id': ann.source_id,
                        'source_name': ann.source_name,
                        'target_id': ann.target_id,
                        'target_name': ann.target_name,
                        'start_offset': ann.start_offset,
                        'end_offset': ann.end_offset,
                        'snippet': ann.snippet,
                        'annotation_type': ann.annotation_type
                    }
                    for ann in created_annotations
                ],
                'annotations_count': total_annotations_added,
                'operation_type': 'Auto' if 'auto' in request.path else 'Semi'
            }
            
            logger.info(f"Created {len(undo_data['annotations_added'])} annotations")

            # Create batch log entry
            try:
                batch_log_data = {
                    'tag_codes': selected_tags,
                    'tag_names': [tag.name for tag in tags],
                    'snippets': snippets,
                    'text_filters': text_filters,
                    'total_ps_processed': updated_count,
                    'total_tags_added': total_annotations_added,
                    'total_tags_removed': 0,
                    'total_skipped': total_skipped,
                    'execution_time_ms': execution_time,
                    'details': f'Batch add operation ({len(undo_data["annotations_added"])} annotations added)'
                }
                batch_tag_service.create_batch_log(command_log, batch_log_data, request.user)
            except Exception as e:
                logger.error(f"Failed to create batch log: {str(e)}")
            
            return JsonResponse({
                'success': True,
                'message': f'Batch tagging completed successfully. Added {total_annotations_added} annotations, skipped {total_skipped} duplicates, processed {updated_count} PS records.',
                'total_annotations_added': total_annotations_added,
                'total_skipped': total_skipped,
                'updated_count': updated_count,
                'execution_time': execution_time,
                'operation_id': operation_id
            })
        finally:
            # Always release the lock
            try:
                if (lock_acquired):
                    batch_tag_service.release_operation_lock(operation_id)
            except Exception:
                pass
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_remove_preview_view(request):
    """Preview batch tag remove operation"""
    from django.http import JsonResponse
    from django.template.loader import render_to_string
    from core.models import PS, Tag, UserProfile
    from core.services.batch_tag_service import BatchTagService
    import json

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to modify annotations. Please contact an administrator.'
        }, status=403)

    try:
        data = json.loads(request.body)
        selected_tags = data.get('selected_tags', [])
        
        # Handle both old format (snippets at top level) and new format (snippets in filter_data)
        filter_data = data.get('filter_data', {})
        if filter_data:
            snippets = filter_data.get('snippets', [])
            text_filters = filter_data.get('text_filters', [])
        else:
            snippets = data.get('snippets', [])
            text_filters = data.get('text_filters', [])
        
        if not selected_tags:
            return JsonResponse({'success': False, 'error': 'No tags selected. Please select at least one tag from the dropdown.'})
        
        # For remove operations, snippets are optional - if empty, remove from all snippets
        # if not snippets:
        #     return JsonResponse({'success': False, 'error': 'No snippets provided'})
        
        # Get tag objects
        tags = list(Tag.objects.filter(id__in=selected_tags))
        if len(tags) != len(selected_tags):
            missing_tags = set(selected_tags) - set(str(tag.id) for tag in tags)
            return JsonResponse({
                'success': False, 
                'error': f'Some tags not found: {", ".join(missing_tags)}. Please select valid tags from the dropdown.'
            })
        
        # Use the batch tag service for proper preview data generation
        batch_tag_service = BatchTagService()
        
        # Use the comprehensive preview method for each tag
        preview_data = []
        skipped_data = []
        total_actions = 0
        total_skips = 0
        
        for tag in tags:
            # Build search criteria for this tag
            search_criteria = {
                'text_filters': text_filters,
                'snippets': snippets,
                'case_sensitive': True  # Default to case sensitive for remove operations
            }
            
            # Get detailed preview data for this tag using direct annotation approach
            tag_preview_result = batch_tag_service.preview_batch_tag_remove_direct(
                model_name='ps',
                search_criteria=search_criteria,
                tag_code=tag.id,
                preview_limit=1000  # Allow more items for better preview
            )
            
            if tag_preview_result.get('success'):
                # Add tag information to each preview item
                if tag_preview_result.get('preview_data'):
                    for item in tag_preview_result['preview_data']:
                        item['tag'] = {'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}
                        preview_data.append(item)
                    total_actions += len(tag_preview_result['preview_data'])
                
                # Collect skipped data
                if tag_preview_result.get('skipped_data'):
                    for item in tag_preview_result['skipped_data']:
                        item['tag'] = {'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}
                        skipped_data.append(item)
                    total_skips += len(tag_preview_result['skipped_data'])
        
        # Render preview HTML
        preview_html = render_to_string('admin/batch_tag_remove_preview.html', {
            'preview_data': preview_data,
            'tags': tags,
            'snippets': snippets,
            'text_filters': text_filters,
            'total_records': len(preview_data),
            'total_actions': total_actions,
            'total_skips': total_skips,
            'skipped_count': total_skips,  # Template expects this variable name
            'skipped_data': skipped_data,  # Now populated with actual skipped entries
            'is_remove_operation': True
        })
        
        return JsonResponse({
            'success': True,
            'preview_html': preview_html,
            'total_records': len(preview_data),
            'total_actions': total_actions,
            'total_skips': total_skips
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_remove_view(request):
    """Execute batch tag remove operation"""
    from django.http import JsonResponse
    from core.models import PS, Tag, BatchTagCommandLog, BatchTagLog, UserProfile
    from django.db.models import Q
    from django.core.cache import cache
    import json
    import time

    # Set flag to disable automatic cache invalidation during batch operation
    cache.set('batch_operation_in_progress', True, timeout=3600)  # 1 hour timeout

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to modify annotations. Please contact an administrator.'
        }, status=403)

    try:
        data = json.loads(request.body)
        selected_tags = data.get('selected_tags', [])
        
        # Handle both old format (snippets at top level) and new format (snippets in filter_data)
        filter_data = data.get('filter_data', {})
        if filter_data:
            snippets = filter_data.get('snippets', [])
            text_filters = filter_data.get('text_filters', [])
        else:
            snippets = data.get('snippets', [])
            text_filters = data.get('text_filters', [])
        
        if not selected_tags:
            return JsonResponse({'success': False, 'error': 'No tags selected. Please select at least one tag from the dropdown.'})
        
        # For remove operations, snippets are optional - if empty, remove from all snippets
        # if not snippets:
        #     return JsonResponse({'success': False, 'error': 'No snippets provided'})
        
        # Get tag objects
        tags = list(Tag.objects.filter(id__in=selected_tags))
        if len(tags) != len(selected_tags):
            missing_tags = set(selected_tags) - set(str(tag.id) for tag in tags)
            return JsonResponse({
                'success': False, 
                'error': f'Some tags not found: {", ".join(missing_tags)}. Please select valid tags from the dropdown.'
            })
        
        # Get PS records based on text filters
        if text_filters:
            query = Q()
            for filter_name in text_filters:
                # Filter by lang, author, or title fields
                query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
            ps_records = PS.objects.filter(query)
        else:
            ps_records = PS.objects.all()
        
        start_time = time.time()
        
        # Generate operation ID for progress tracking
        import uuid
        operation_id = str(uuid.uuid4())

        # Initialize batch tag service
        batch_tag_service = BatchTagService()

        # Acquire global lock to prevent concurrent operations
        lock_acquired = False
        try:
            lock_acquired = batch_tag_service.acquire_operation_lock(operation_id)
            if not lock_acquired:
                locked = batch_tag_service.get_current_locked_operation()
                return JsonResponse({'success': False, 'error': f'Another batch operation is already running (id={locked}). Please wait until it completes.'}, status=409)
            total_annotations_removed = 0
            total_skipped = 0
            updated_count = 0
            all_removed_annotations = []  # Track all removed annotations for undo
            
            # Process each tag separately using the direct annotation approach
            total_tags = len(tags)
            for tag_index, tag in enumerate(tags):
                # Update progress for tag processing
                batch_tag_service._update_progress(
                    operation_id, 
                    tag_index, 
                    total_tags, 
                    'processing', 
                    f'Processing tag "{tag.name}" ({tag_index + 1}/{total_tags})...'
                )
                
                # Build search criteria for this tag
                search_criteria = {
                    'text_filters': text_filters,
                    'snippets': snippets,
                    'case_sensitive': True  # Default to case sensitive for remove operations
                }
                
                # Execute removal for this tag
                result = batch_tag_service.execute_batch_tag_remove_direct(
                    model_name='ps',
                    search_criteria=search_criteria,
                    tag_code=tag.id,
                    user=request.user,
                    operation_id=operation_id
                )
                
                if result.get('success'):
                    total_annotations_removed += result.get('removed', 0)
                    total_skipped += result.get('skipped', 0)
                    if result.get('removed', 0) > 0:
                        updated_count += 1
                    
                    # Get undo data from cache (stored by the remove service)
                    from django.core.cache import cache
                    undo_data = cache.get(f'undo_data_{operation_id}', {})
                    if undo_data and 'annotations_removed' in undo_data:
                        all_removed_annotations.extend(undo_data['annotations_removed'])
            
            execution_time = int((time.time() - start_time) * 1000)
            
            # Calculate total records processed (based on results)
            total_records_processed = total_annotations_removed + total_skipped
            
            # Create ISO timestamps for logging
            from datetime import datetime
            start_time_iso = datetime.fromtimestamp(start_time).isoformat()
            end_time_iso = datetime.fromtimestamp(time.time()).isoformat()
            
            # Mark operation as completed
            batch_tag_service._update_progress(
                operation_id, 
                total_records_processed, 
                total_records_processed, 
                'completed', 
                f'Completed! Removed {total_annotations_removed} annotations, processed {updated_count} PS records.'
            )

            # Rebuild tag->PS cache for affected tags (this is still needed as it's not part of the signals)
            try:
                affected_tag_ids = [t.id for t in tags]
                batch_tag_service.rebuild_tag_ps_relationships_for(affected_tag_ids)
            except Exception as e:
                logger.error(f"Error rebuilding tag-PS relationships: {str(e)}")

            # Send signals to properly invalidate caches at the end of the batch remove operation
            try:
                from core.signals import invalidate_cache_signal, rebuild_search_indexes_signal
                invalidate_cache_signal.send(sender=None)
                rebuild_search_indexes_signal.send(sender=None)
            except Exception as e:
                logger.error(f"Error sending cache invalidation signals: {str(e)}")

            # Create command log entry
            command_log = BatchTagCommandLog.objects.create(
                user=request.user,
                command_type='remove',
                tag_codes=selected_tags,
                tag_names=[tag.name for tag in tags],
                snippets=snippets,
                text_filters=text_filters,
                total_ps_processed=updated_count,
                total_tags_removed=total_annotations_removed,
                total_skipped=total_skipped,
                details=f'Single-batch remove operation (start: {start_time_iso}, end: {end_time_iso})',
                execution_time_ms=execution_time
            )
            
            # Note: Tag hierarchy cache is only invalidated when core_tag changes,
            # not during batch operations that only create UnifiedAnnotation records
            
            # Batch log is already created by the service above
            
            return JsonResponse({
                'success': True,
                'message': f'Batch tag removal completed successfully. Removed {total_annotations_removed} annotations, skipped {total_skipped} duplicates, processed {updated_count} PS records.',
                'total_annotations_removed': total_annotations_removed,
                'total_skipped': total_skipped,
                'updated_count': updated_count,
                'execution_time': execution_time,
                'operation_id': operation_id
            })
        
        except Exception as e:
            # Handle any errors in the main processing
            logger.error(f"Error in batch tag remove operation: {e}")
            return JsonResponse({'success': False, 'error': str(e)}, status=500)
        finally:
            # Always release the lock
            if lock_acquired:
                try:
                    batch_tag_service.release_operation_lock(operation_id)
                except Exception:
                    pass
            # Always clear the batch operation flag
            cache.delete('batch_operation_in_progress')
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_tokenize_view(request):
    """Tokenize view using Morpheus morphological analysis engine"""
    from django.http import JsonResponse
    from core.services.morpheus_service import MorpheusService
    import json
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        lemma = data.get('lemma', '').strip()
        
        if not lemma:
            return JsonResponse({'success': False, 'error': 'No lemma provided'})
        
        # Use Morpheus service for Greek morphological analysis
        morpheus_service = MorpheusService()
        result = morpheus_service.analyze_greek_lemma(lemma)
        
        if result['success']:
            return JsonResponse({
                'success': True,
                'tokens': result['forms'],
                'count': result['count'],
                'disambiguation': result['disambiguation'],
                'analysis': result['analysis']
            })
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Morpheus analysis failed')
            })
            
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Unexpected error: {str(e)}'}, status=500)


@staff_member_required
def batch_tag_progress_view(request, operation_id):
    """Get progress of batch operation"""
    from django.http import JsonResponse
    from core.services.batch_tag_service import BatchTagService
    
    batch_tag_service = BatchTagService()
    
    if request.method == 'GET':
        # Support special operation_id='current' to resume after refresh
        if operation_id == 'current':
            locked = batch_tag_service.get_current_locked_operation()
            if locked:
                progress = batch_tag_service._get_progress(locked)
                return JsonResponse({'success': True, 'operation_id': locked, 'progress': progress})
            return JsonResponse({'success': True, 'operation_id': None, 'progress': batch_tag_service._get_progress('none')})
        try:
            progress = batch_tag_service._get_progress(operation_id)
            return JsonResponse({
                'success': True,
                'progress': progress
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'success': False, 'error': 'Only GET requests allowed'})


@staff_member_required
def batch_tag_progress_stream_view(request, operation_id):
    """Server-Sent Events stream for persistent batch progress tracking.
    Provides real-time updates with heartbeat and connection management.
    """
    from django.http import StreamingHttpResponse
    from django.utils.timezone import now
    import time
    import json

    batch_tag_service = BatchTagService()

    def event_stream():
        last_percentage_sent = None
        last_current_sent = None
        last_message_sent = None
        start_time = time.time()
        timeout_seconds = 60 * 30  # 30 minutes safety timeout
        heartbeat_interval = 5  # Send heartbeat every 5 seconds
        last_heartbeat = start_time

        # Send initial connection event
        yield f"event: connected\n"
        yield f"data: {json.dumps({'operation_id': operation_id, 'timestamp': time.time()})}\n\n"

        while True:
            current_time = time.time()
            
            # Check for timeout
            if current_time - start_time > timeout_seconds:
                yield f"event: timeout\n"
                yield f"data: {json.dumps({'error': 'Connection timeout', 'timestamp': current_time})}\n\n"
                break

            progress = batch_tag_service._get_progress(operation_id)
            status = progress.get('status', 'not_started')
            current = int(progress.get('current', 0) or 0)
            total = int(progress.get('total', 0) or 0)
            percentage = int(progress.get('percentage', 0) or 0)
            message = progress.get('message', '')

            # Emit progress updates when values change
            should_emit = False
            if (last_percentage_sent is None or percentage != last_percentage_sent or
                last_current_sent is None or current != last_current_sent or
                last_message_sent is None or message != last_message_sent):
                should_emit = True

            if should_emit:
                payload = {
                    'current': current,
                    'total': total,
                    'percentage': percentage,
                    'status': status,
                    'message': message,
                    'timestamp': progress.get('timestamp', time.time()),
                }
                yield f"event: progress\n"
                yield f"data: {json.dumps(payload)}\n\n"
                last_percentage_sent = percentage
                last_current_sent = current
                last_message_sent = message

            # Send heartbeat to keep connection alive
            if current_time - last_heartbeat >= heartbeat_interval:
                yield f"event: heartbeat\n"
                yield f"data: {json.dumps({'timestamp': current_time})}\n\n"
                last_heartbeat = current_time

            if status in ('completed', 'error', 'cancelled'):
                # Final event
                yield f"event: {status}\n"
                yield f"data: {json.dumps(progress)}\n\n"
                break

            time.sleep(0.5)  # Check every 500ms for more responsive updates

    response = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['Connection'] = 'keep-alive'
    response['X-Accel-Buffering'] = 'no'  # For proxies like Nginx
    return response


@staff_member_required
def batch_tag_stop_view(request):
    """Stop/cancel a running batch operation by operation_id."""
    from django.http import JsonResponse
    try:
        import json
        data = json.loads(request.body or '{}')
        operation_id = data.get('operation_id')
        if not operation_id:
            return JsonResponse({'success': False, 'error': 'operation_id is required'}, status=400)
        batch_tag_service = BatchTagService()
        current = batch_tag_service.get_current_locked_operation()
        if current and current != operation_id:
            # Another op is running; cannot cancel different op id
            return JsonResponse({'success': False, 'error': f'Another operation is running (id={current})'}, status=409)
        # Signal cancellation and release lock so worker loop can observe flag and stop
        batch_tag_service.request_cancellation(operation_id)
        # Do not release lock immediately here; the worker will release in finally
        return JsonResponse({'success': True, 'message': f'Requested cancellation for {operation_id}'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

@staff_member_required
def execute_preview_actions_view(request):
    """Execute selected actions directly from preview results - bypasses FTS processing"""
    from django.http import JsonResponse
    from core.models import PS, Tag, BatchTagCommandLog, UserProfile
    import json
    import uuid
    import threading

    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False,
            'error': 'You do not have permission to create annotations. Please contact an administrator.'
        }, status=403)

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)

    try:
        data = json.loads(request.body)
        selected_actions = data.get('selected_actions', [])
        preview_used = data.get('preview_used', False)

        logger.info(f"Received {len(selected_actions)} selected actions for preview execution")
        if selected_actions:
            logger.info(f"Sample action: {selected_actions[0]}")

        if not selected_actions:
            return JsonResponse({'success': False, 'error': 'No actions selected'})

        # Generate operation ID for tracking
        operation_id = str(uuid.uuid4())

        # Start the operation in a background thread
        def run_preview_execution():
            try:
                _execute_preview_actions(selected_actions, operation_id, request.user, preview_used)
            except Exception as e:
                logger.error(f"Error in preview execution {operation_id}: {str(e)}")
                from core.services.batch_tag_service import BatchTagService
                batch_tag_service = BatchTagService()
                batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Operation failed: {str(e)}')
            finally:
                # Always release lock
                try:
                    from core.services.batch_tag_service import BatchTagService
                    batch_tag_service = BatchTagService()
                    batch_tag_service.release_operation_lock(operation_id)
                except Exception:
                    pass

        # Start the background thread
        thread = threading.Thread(target=run_preview_execution)
        thread.daemon = True
        thread.start()

        # Return immediately with the operation ID
        return JsonResponse({
            'success': True,
            'message': f'Starting execution of {len(selected_actions)} selected preview actions',
            'operation_id': operation_id
        })

    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error starting preview execution: {str(e)}'}, status=500)


def _execute_preview_actions(selected_actions, operation_id, user, preview_used=False):
    """Execute the selected preview actions directly - no FTS processing needed"""
    from core.models import PS, Tag, BatchTagCommandLog, UnifiedAnnotation
    from django.utils import timezone
    from django.core.cache import cache
    import time

    # Set flag to disable automatic cache invalidation during batch operation
    cache.set('batch_operation_in_progress', True, timeout=3600)  # 1 hour timeout

    from core.services.batch_tag_service import BatchTagService
    batch_tag_service = BatchTagService()

    # Acquire operation lock
    if not batch_tag_service.acquire_operation_lock(operation_id):
        batch_tag_service._update_progress(operation_id, 0, 1, 'error', 'Another operation is already running')
        return

    try:
        total_actions = len(selected_actions)
        completed_actions = 0

        batch_tag_service._update_progress(operation_id, 0, total_actions, 'processing', f'Executing {total_actions} selected preview actions...')

        # Group actions by PS to minimize database queries
        ps_actions = {}
        for action in selected_actions:
            ps_id = action['ps_id']
            # Convert to int immediately for consistency
            try:
                ps_id_int = int(ps_id)
            except (ValueError, TypeError):
                logger.error(f"Invalid PS ID format in action: {ps_id}")
                continue

            if ps_id_int not in ps_actions:
                ps_actions[ps_id_int] = []
            ps_actions[ps_id_int].append(action)

        # Get all PS records at once - IDs are already integers
        ps_ids = list(ps_actions.keys())

        logger.info(f"Querying for {len(ps_ids)} PS records: {ps_ids[:10]}{'...' if len(ps_ids) > 10 else ''}")

        # Try the bulk query
        ps_records = PS.objects.filter(id__in=ps_ids).in_bulk()
        logger.info(f"Found {len(ps_records)} PS records in bulk query")

        # If bulk query didn't find all records, debug the issue
        if len(ps_records) < len(ps_ids):
            logger.warning(f"Bulk query found {len(ps_records)} but expected {len(ps_ids)}")
            missing_ids = [ps_id for ps_id in ps_ids if ps_id not in ps_records]
            logger.info(f"Missing PS IDs: {missing_ids[:10]}{'...' if len(missing_ids) > 10 else ''}")

            # Try individual queries for missing IDs
            for missing_id in missing_ids[:3]:  # Just check first 3
                exists = PS.objects.filter(id=missing_id).exists()
                logger.info(f"PS {missing_id} exists individually: {exists}")
                if exists:
                    ps_obj = PS.objects.get(id=missing_id)
                    logger.info(f"PS {missing_id} details: id={ps_obj.id}, name={ps_obj.name[:30]}...")

        # Collect all annotations to create in bulk
        annotations_to_create = []

        # Process each PS record
        for ps_id_int, actions in ps_actions.items():
            if ps_id_int not in ps_records:
                logger.warning(f"PS record {ps_id_int} not found, skipping {len(actions)} actions")
                # Debug: check if record exists at all
                if PS.objects.filter(id=ps_id_int).exists():
                    logger.warning(f"PS record {ps_id_int} exists but was not in bulk query result")
                else:
                    logger.warning(f"PS record {ps_id_int} does not exist in database")
                continue

            ps = ps_records[ps_id_int]

            # Process each action for this PS
            for action in actions:
                try:
                    snippet = action['snippet']
                    start_pos = int(action.get('start_pos', 0))
                    end_pos = int(action.get('end_pos', len(snippet)))
                    tag_id = int(action['tag_id'])
                    tag_name = action['tag_name']

                    # Create the annotation object (don't save yet)
                    annotation = UnifiedAnnotation(
                        source_type='ps',
                        source_id=ps.id,
                        source_name=ps.name,
                        target_type='tag',
                        target_id=tag_id,
                        target_name=tag_name,
                        start_offset=start_pos,
                        end_offset=end_pos,
                        snippet=snippet,
                        annotation_type='auto-previewed' if preview_used else 'Auto',
                        snippet_lang='greek',  # Default for preview actions
                        created_by=user,
                        parsing_options=None,
                        overriding_parse=None
                    )

                    annotations_to_create.append(annotation)
                    completed_actions += 1

                    batch_tag_service._update_progress(
                        operation_id,
                        completed_actions,
                        total_actions,
                        'processing',
                        f'Prepared {completed_actions}/{total_actions} preview actions'
                    )

                except Exception as e:
                    logger.error(f"Error processing preview action for PS {ps_id}: {str(e)}")
                    continue

        # Bulk create all annotations at once
        logger.info(f"Bulk creating {len(annotations_to_create)} annotations")
        if annotations_to_create:
            UnifiedAnnotation.objects.bulk_create(annotations_to_create, batch_size=1000)

            # Trigger cache invalidation once after bulk create
            try:
                from core.signals import invalidate_cache_signal, rebuild_search_indexes_signal
                invalidate_cache_signal.send(sender=None)
                rebuild_search_indexes_signal.send(sender=None)
                logger.info(f"Cache invalidation triggered after creating {len(annotations_to_create)} annotations")
            except Exception as e:
                logger.error(f"Error triggering cache invalidation: {str(e)}")

        # Update final progress
        batch_tag_service._update_progress(
            operation_id,
            total_actions,
            total_actions,
            'completed',
            f'Successfully created {len(annotations_to_create)} annotations from {total_actions} selected actions'
        )

        # Mark as completed
        batch_tag_service._update_progress(
            operation_id,
            total_actions,
            total_actions,
            'completed',
            f'Successfully executed {completed_actions} preview actions'
        )

        # Collect tag information from selected actions for logging
        tag_codes = []
        tag_names = []
        snippets = []
        unique_tags = set()
        unique_snippets = set()

        for action in selected_actions:
            tag_id = action.get('tag_id')
            tag_name = action.get('tag_name')
            snippet = action.get('snippet')

            if tag_id and tag_name:
                tag_key = (tag_id, tag_name)
                if tag_key not in unique_tags:
                    unique_tags.add(tag_key)
                    tag_codes.append(str(tag_id))
                    tag_names.append(tag_name)

            if snippet and snippet not in unique_snippets:
                unique_snippets.add(snippet)
                snippets.append(snippet)

        # Create command log entry
        BatchTagCommandLog.objects.create(
            user=user,
            command_type='add',
            tag_codes=tag_codes,
            tag_names=tag_names,
            snippets=list(unique_snippets),
            text_filters=[],
            total_ps_processed=len(ps_actions),
            total_tags_added=len(annotations_to_create),
            total_skipped=0,
            details=f'Preview execution: {len(annotations_to_create)} annotations created from {total_actions} selected actions',
            execution_time_ms=int((time.time() - time.time()) * 1000)  # Placeholder
        )

    except Exception as e:
        logger.error(f"Error in preview execution {operation_id}: {str(e)}")
        batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Operation failed: {str(e)}')
    finally:
        # Always clear the batch operation flag
        cache.delete('batch_operation_in_progress')


@staff_member_required
def batch_tag_multiple_batch_view(request):
    """Handle multiple-batch tag operations - multiple batch-tag-actions in a single operation"""
    from django.http import JsonResponse
    from core.models import PS, Tag, BatchTagCommandLog, BatchTagLog, UserProfile
    import json
    import uuid
    import threading
    
    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False, 
            'error': 'You do not have permission to create annotations. Please contact an administrator.'
        }, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        batch_actions = data.get('batch_actions', [])
        preview_used = data.get('preview_used', False)
        from_preview_execution = data.get('from_preview_execution', False)
        
        if not batch_actions:
            return JsonResponse({'success': False, 'error': 'No batch actions provided'})
        
        # Generate operation ID for tracking
        operation_id = str(uuid.uuid4())
        
        # Initialize batch tag service
        from core.services.batch_tag_service import BatchTagService
        batch_tag_service = BatchTagService()
        
        # Acquire global lock to prevent concurrent operations
        if not batch_tag_service.acquire_operation_lock(operation_id):
            # If another operation is running, return its ID so the UI can resume tracking
            locked = batch_tag_service.get_current_locked_operation()
            progress = batch_tag_service._get_progress(locked) if locked else {}
            return JsonResponse({
                'success': True,
                'message': 'Operation already running, resuming progress tracking',
                'operation_id': locked,
                'progress': progress,
                'resumed': True
            })

        # Start the operation in a background thread
        def run_multiple_batch_operation():
            try:
                _execute_multiple_batch_operation(batch_actions, operation_id, request.user, batch_tag_service, preview_used, from_preview_execution)
                
            except Exception as e:
                logger.error(f"Error in multiple-batch operation {operation_id}: {str(e)}")
                batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Operation failed: {str(e)}')
            finally:
                # Always release lock
                try:
                    batch_tag_service.release_operation_lock(operation_id)
                except Exception:
                    pass
        
        # Start the background thread
        thread = threading.Thread(target=run_multiple_batch_operation)
        thread.daemon = True
        thread.start()
        
        # Return immediately with the operation ID
        return JsonResponse({
            'success': True,
            'message': 'Multiple-batch operation started',
            'operation_id': operation_id
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Error starting multiple-batch operation: {str(e)}'}, status=500)


def _execute_multiple_batch_operation(batch_actions, operation_id, user, batch_tag_service, preview_used=False, from_preview_execution=False):
    """Execute the multiple-batch operation in the background"""
    from core.models import PS, Tag, BatchTagCommandLog, BatchTagLog
    from django.utils import timezone
    from django.core.cache import cache
    import time
    
    # Set flag to disable automatic cache invalidation during batch operation
    cache.set('batch_operation_in_progress', True, timeout=3600)  # 1 hour timeout
    
    try:
        # Track results for summary log
        total_actions_processed = 0
        total_annotations_added = 0
        total_ps_processed = 0
        total_skipped = 0
        total_tags_removed = 0  # Should be 0 for add operations

        # Collect unique values for summary log
        all_tag_codes = set()
        all_tag_names = set()
        all_snippets = set()
        all_text_filters = set()

        # Track operation start time for execution time calculation
        operation_start_time = time.time()
        
        # Calculate total PS records across all actions for accurate progress tracking
        # Use a set to avoid counting the same PS record multiple times
        unique_ps_ids = set()
        # Keep per-action id lists so we do not recompute later
        per_action_ps_id_lists = []
        # Emit a starting progress so UI won't sit at 0%
        try:
            batch_tag_service._update_progress(operation_id, 0, 1, 'processing', 'Starting batch operation...')
        except Exception:
            pass
        
        # Phase 1: FTS Prefiltering with detailed progress
        total_actions = len(batch_actions)
        fts_progress_interval = max(1, total_actions // 10)  # Update every 10% of actions
        
        for i, action in enumerate(batch_actions):
            if batch_tag_service.is_cancellation_requested(operation_id):
                batch_tag_service._update_progress(operation_id, 0, 1, 'cancelled', 'Operation cancelled by user')
                return
            text_filters = action.get('text_filters', [])
            snippets = action.get('snippets', [])

            # Collect data for summary log
            all_text_filters.update(text_filters)
            all_snippets.update(snippets)
            
            # Build candidate PS using FTS first (alone), then apply text filters via ORM
            ps_records = PS.objects.none()
            try:
                if _sqlite_fts_ready() and snippets:
                    from django.db import connection
                    prefixes = _build_prefix_set(snippets, min_prefix=3, max_prefix=24)
                    match = _build_match_from_prefixes(prefixes) if prefixes else ''
                    if not match:
                        terms = [unicodedata.normalize('NFC', s).strip() for s in (snippets or []) if s and s.strip()]
                        match = ' OR '.join([f'"{t}"' for t in terms])
                    escaped_match = match.replace("'", "''").replace('"', '""')
                    sql = f"""
                        SELECT rowid
                        FROM ps_fts
                        WHERE ps_fts MATCH '{escaped_match}'
                    """
                    with connection.cursor() as c:
                        c.execute(sql)
                        fts_ids = [row[0] for row in c.fetchall()]
                    try:
                        logger.info(f"Action {i+1}: FTS returned {len(fts_ids)} ids for match='{match[:64]}...'")
                    except Exception:
                        pass
                    # FTS prefiltering progress update
                    try:
                        fts_progress = i + 1
                        fts_percentage = int((fts_progress / total_actions) * 100)
                        batch_tag_service._update_progress(
                            operation_id, 
                            fts_progress, 
                            total_actions, 
                            'processing', 
                            f'FTS Prefiltering: {fts_progress}/{total_actions} actions ({fts_percentage}%) - Found {len(fts_ids)} candidates for action {i+1}'
                        )
                    except Exception:
                        pass
                    if fts_ids:
                        base_qs = PS.objects.filter(id__in=fts_ids)
                        if text_filters:
                            from django.db.models import Q
                            query = Q()
                            for filter_name in text_filters:
                                query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
                            ps_records = base_qs.filter(query)
                            try:
                                logger.info(f"Action {i+1}: After text_filters, {ps_records.count()} candidates remain")
                            except Exception:
                                pass
                        else:
                            ps_records = base_qs
                    else:
                        ps_records = PS.objects.none()
                else:
                    if text_filters:
                        from django.db.models import Q
                        query = Q()
                        for filter_name in text_filters:
                            query |= Q(lang__iexact=str(filter_name).lower()) | Q(lang__iexact=str(filter_name))
                        ps_records = PS.objects.filter(query)
            except Exception:
                if text_filters:
                    from django.db.models import Q
                    query = Q()
                    for filter_name in text_filters:
                        query |= Q(lang__iexact=str(filter_name).lower()) | Q(lang__iexact=str(filter_name))
                    ps_records = PS.objects.filter(query)
            
            # (Removed redundant second FTS prefilter block; FTS already applied above)
            
            # Add unique PS IDs to the set in chunks to avoid large materialization stalls
            # Materialize ids for this action (in chunks) and store
            action_ids = []
            try:
                for _id in ps_records.values_list('id', flat=True).iterator(chunk_size=5000):
                    action_ids.append(_id)
                    unique_ps_ids.add(_id)
            except Exception:
                action_ids = list(ps_records.values_list('id', flat=True))
                unique_ps_ids.update(action_ids)
            per_action_ps_id_lists.append(action_ids)
        
        total_ps_records = len(unique_ps_ids)
        
        # Calculate progress tracking parameters
        progress_update_interval = 100000
        max_segments = (total_ps_records // progress_update_interval) + 1
        
        # Initialize progress tracking
        total_actions = len(batch_actions)
        batch_tag_service._update_progress(operation_id, 0, max_segments, 'processing', 'Starting multiple-batch operation...')
        
        # Process each batch action and create separate log entries
        processed_ps_ids = set()  # Track which PS records have been processed to avoid duplicates
        processed_snippets_total = 0  # Track total snippets processed across all actions
        
        for i, action in enumerate(batch_actions):
            action_started_at = time.time()
            action_start_time_iso = timezone.now().isoformat()
            try:
                # Get snippets for this action to calculate snippet-based progress
                snippets = action.get('snippets', [])
                action_snippets = len(snippets)
                
                # Get tag objects for this action
                tag_codes = action.get('selected_tags', [])
                # Ensure we pass a concrete list of Tag objects (not a QuerySet)
                tags = list(Tag.objects.filter(id__in=tag_codes))
                
                if len(tags) != len(tag_codes):
                    batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Batch action {i+1}: Some tags not found')
                    return

                # Collect tag data for summary log
                all_tag_codes.update(tag_codes)
                all_tag_names.update(tag.name for tag in tags)
                
                # Use precomputed per-action ids to avoid rescanning core_ps
                action_ids = per_action_ps_id_lists[i] if i < len(per_action_ps_id_lists) else []
                if not action_ids:
                    logger.info(f"No candidates for action {i+1}, skipping")
                    continue
                ps_records = PS.objects.filter(id__in=action_ids)
                
                # Get snippets for this action
                snippets = action.get('snippets', [])
                action_snippets = len(snippets)
                
                # Calculate PS count for this action
                ps_count = ps_records.count()
                
                # Update progress for this action
                batch_tag_service._update_progress(
                    operation_id, 
                    0, 
                    max_segments, 
                    'processing', 
                    f'Processing batch action {i+1} of {total_actions}: Starting to process {action_snippets} snippets across {ps_count:,} PS records...'
                )
                
                # Process this batch action
                annotations_added = 0
                skipped_count = 0
                processed_ps = 0
                created_annotations = []  # Track created annotations for undo
                
                # Process PS records in chunks to avoid memory issues
                # Use smaller chunks for better progress tracking and memory management
                chunk_size = 10000  # Reduced from 100,000 to 10,000 for better progress tracking
                processed_ps_count = 0
                progress_update_interval = 10000  # Update progress every 10,000 PS records
                
                for chunk_start in range(0, ps_count, chunk_size):
                    if batch_tag_service.is_cancellation_requested(operation_id):
                        batch_tag_service._update_progress(operation_id, processed_ps_count, max_segments, 'cancelled', 'Operation cancelled by user')
                        return
                    chunk_end = min(chunk_start + chunk_size, ps_count)
                    ps_chunk = ps_records[chunk_start:chunk_end]
                    
                    # Prefetch existing annotations for duplicate pre-check (per chunk)
                    from core.models import UnifiedAnnotation
                    tag_id_list = [t.id for t in tags]
                    ps_id_list = list(ps_chunk.values_list('id', flat=True))
                    existing_qs = UnifiedAnnotation.objects.filter(
                        source_type='ps',
                        target_type='tag',
                        target_id__in=tag_id_list,
                        source_id__in=ps_id_list
                    ).values('source_id', 'target_id', 'start_offset', 'end_offset')
                    existing_map = {}
                    for row in existing_qs:
                        key = (row['source_id'], row['target_id'])
                        existing_map.setdefault(key, set()).add((row['start_offset'], row['end_offset']))

                    # Build new annotations in-memory and bulk create per chunk
                    annotation_model = batch_tag_service._get_annotation_model('ps')
                    new_annotations = []
                    snippet_batch = {}  # Collect unique snippets for batch Morpheus analysis
                    
                    # PRE-COMPUTE morphological data for all unique snippets BEFORE creating annotations
                    morpheus_cache = {}  # Cache morphological data per snippet
                    
                    # Determine language based on user's selection
                    snippet_lang_mode = action.get('snippet_lang_mode', 'auto')
                    if snippet_lang_mode == 'auto':
                        # Will be determined per snippet later
                        language = None
                    elif snippet_lang_mode in ['greek', 'latin']:
                        # Use user's explicit choice
                        language = snippet_lang_mode
                    else:
                        # Fallback to Greek
                        language = 'greek'
                    
                    # First pass: collect all unique snippets
                    unique_snippets_in_chunk = set()
                    for ps in ps_chunk:
                        if not ps.content_text:
                            continue
                        if ps.id in processed_ps_ids:
                            continue
                        for tag in tags:
                            if not snippets:
                                continue
                            for snippet in snippets:
                                positions = batch_tag_service._find_whole_word_positions(ps.content_text or '', snippet, False)
                                for start_pos, end_pos in positions:
                                    snippet_text = (ps.content_text or '')[start_pos:end_pos]
                                    unique_snippets_in_chunk.add(snippet_text)
                    
                    # Analyze all unique snippets with Morpheus ONCE
                    if unique_snippets_in_chunk:
                        try:
                            from core.services.morpheus_service import MorpheusService
                            morpheus_service = MorpheusService()
                            
                            for snippet_text in unique_snippets_in_chunk:
                                try:
                                    ambiguity_text = None
                                    if language == 'latin':
                                        morpheus_result = morpheus_service._run_morpheus_analysis(snippet_text, language='latin')
                                        if morpheus_result:
                                            _, analysis = morpheus_service._parse_morpheus_output(morpheus_result, language='latin')
                                            ambiguity_text = morpheus_service._format_morphological_analysis(analysis, language='latin')
                                    else:
                                        form_result = morpheus_service.analyze_greek_form(snippet_text)
                                        if form_result['success']:
                                            ambiguity_text = form_result.get('formatted_morphology', '')
                                    morpheus_cache[snippet_text] = ambiguity_text
                                except Exception as e:
                                    logger.warning(f"Morpheus analysis failed for snippet '{snippet_text}': {str(e)}")
                                    morpheus_cache[snippet_text] = None
                        except Exception as e:
                            logger.warning(f"Batch Morpheus pre-analysis failed: {str(e)}")

                    # Second pass: create annotations WITH morphological data
                    for ps in ps_chunk:
                        if not ps.content_text:
                            continue
                        if ps.id in processed_ps_ids:
                            continue
                        processed_ps_ids.add(ps.id)
                        processed_ps += 1
                        processed_ps_count += 1

                        for tag in tags:
                            # Use snippets if available, otherwise skip this tag
                            if not snippets:
                                continue
                                
                            existing_set = existing_map.setdefault((ps.id, tag.id), set())
                            for snippet in snippets:
                                # Use case-insensitive search to match the preview logic
                                positions = batch_tag_service._find_whole_word_positions(ps.content_text or '', snippet, False)
                                for start_pos, end_pos in positions:
                                    # Relaxed diacritic check: allow acute~grave equivalence on same char
                                    found = (ps.content_text or '')[start_pos:end_pos]
                                    if not _relaxed_diacritic_equal(found, snippet):
                                        # Skip and continue, but count as skipped
                                        skipped_count += 1
                                        continue
                                    if (start_pos, end_pos) in existing_set:
                                        skipped_count += 1
                                        continue
                                    # Get snippet text and its morphological data from cache
                                    snippet_text = (ps.content_text or '')[start_pos:end_pos]
                                    ambi_lemma_value = morpheus_cache.get(snippet_text, None)
                                    
                                    # Determine annotation type based on whether preview was used
                                    annotation_type = 'auto-previewed' if preview_used else 'Auto'

                                    # Create annotation WITH morphological data
                                    annotation = annotation_model(
                                        source_type='ps',
                                        source_id=ps.id,
                                        source_name=ps.name,
                                        target_type='tag',
                                        target_id=tag.id,
                                        target_name=tag.name,
                                        start_offset=start_pos,
                                        end_offset=end_pos,
                                        snippet=snippet_text,
                                        annotation_type=annotation_type,
                                        snippet_lang=language if language else 'greek',  # Set language based on user's selection
                                        created_by=user,
                                        # Set morphological data directly
                                        parsing_options=ambi_lemma_value,
                                        overriding_parse=None
                                    )
                                    new_annotations.append(annotation)
                                    existing_set.add((start_pos, end_pos))
                                    annotations_added += 1

                    # Bulk create annotations WITH morphological data
                    if new_annotations:
                        annotation_model.objects.bulk_create(new_annotations, batch_size=5000)

                    # Emit progress update per 10,000 PS processed within this action
                    progress_segments = max(1, processed_ps_count // progress_update_interval)
                    max_segments = (ps_count // progress_update_interval) + 1
                    progress_percentage = min(int((progress_segments / max_segments) * 100), 90)
                    
                    # Add memory usage tracking
                    import psutil
                    memory_usage = psutil.Process().memory_info().rss / 1024 / 1024  # MB
                    
                    batch_tag_service._update_progress(
                        operation_id,
                        progress_segments,
                        max_segments,
                        'processing',
                        f'Processing batch action {i+1}: {processed_ps_count:,}/{ps_count:,} PS records processed ({progress_percentage}%), {annotations_added} annotations added, Memory: {memory_usage:.1f}MB...'
                    )
                    
                    # Force garbage collection every 50,000 records to manage memory
                    if processed_ps_count % 50000 == 0:
                        import gc
                        gc.collect()
                    
                
                # Calculate execution time for this individual action
                action_execution_time = int((time.time() - action_started_at) * 1000)

                # Create separate command log entry for this individual action
                command_log = BatchTagCommandLog.objects.create(
                    user=user,
                    command_type='add',
                    tag_codes=tag_codes,
                    tag_names=[tag.name for tag in tags],
                    snippets=snippets,
                    text_filters=text_filters,
                    total_ps_processed=ps_records.count(),
                    total_tags_added=annotations_added,
                    total_skipped=skipped_count,
                    details=f'Multiple-batch operation {operation_id} - Action {i+1} of {len(batch_actions)}',
                    execution_time_ms=action_execution_time
                )
                
                # Individual action logs are not created for multiple batch operations
                # The summary log at the end covers all actions
                
                total_actions_processed += 1
                total_annotations_added += annotations_added
                total_skipped += skipped_count
                total_ps_processed += ps_records.count()
                
                # Update progress after each action completion
                max_segments = (ps_count // progress_update_interval) + 1
                batch_tag_service._update_progress(
                    operation_id, 
                    max_segments, 
                    max_segments, 
                    'processing', 
                    f'Completed batch action {i+1} of {total_actions}: Processed {processed_ps_count:,} PS records, added {annotations_added} annotations.'
                )
                
            except Exception as e:
                logger.error(f"Error in batch action {i+1}: {str(e)}")
                batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Error in batch action {i+1}: {str(e)}')
                return
        
        # Mark operation as completed
        batch_tag_service._update_progress(
            operation_id, 
            1, 
            1, 
            'completed', 
            f'Completed! Processed {total_actions_processed} actions, added {total_annotations_added} annotations total.'
        )
        
        # Send signals to properly invalidate caches at the end of all batch operations
        try:
            from core.signals import invalidate_cache_signal, rebuild_search_indexes_signal
            invalidate_cache_signal.send(sender=None)
            rebuild_search_indexes_signal.send(sender=None)
        except Exception as e:
            logger.error(f"Error sending cache invalidation signals: {str(e)}")


        # Rebuild tag->PS cache only for affected tags (this is still needed as it's not part of the signals)
        try:
            affected_tag_ids = set()
            for action in batch_actions:
                for tid in action.get('selected_tags', []) or []:
                    affected_tag_ids.add(int(tid))
            if affected_tag_ids:
                batch_tag_service.rebuild_tag_ps_relationships_for(list(affected_tag_ids))
        except Exception as e:
            logger.error(f"Error rebuilding tag-PS relationships: {str(e)}")
        
        # Note: Tag hierarchy cache is only invalidated when core_tag changes,
        # not during batch operations that only create UnifiedAnnotation records
        
    except Exception as e:
        logger.error(f"Error in multiple-batch operation {operation_id}: {str(e)}")
        batch_tag_service._update_progress(operation_id, 0, 1, 'error', f'Operation failed: {str(e)}')
    finally:
        # Create summary BatchTagLog entry for the entire operation
        operation_execution_time = int((time.time() - operation_start_time) * 1000)
        logger.info(f"Creating summary BatchTagLog for operation {operation_id}: actions={total_actions_processed}, annotations={total_annotations_added}, skipped={total_skipped}, tag_codes={len(all_tag_codes)}, tag_names={len(all_tag_names)}, snippets={len(all_snippets)}")
        try:
            summary_log = BatchTagLog.objects.create(
                user=user,
                operation_type='add',
                tag_codes=list(all_tag_codes),
                tag_names=list(all_tag_names),
                snippets=list(all_snippets),
                text_filters=list(all_text_filters),
                total_ps_processed=total_ps_processed,
                total_tags_added=total_annotations_added,
                total_tags_removed=total_tags_removed,
                total_skipped=total_skipped,
                details=f'Multiple-batch operation completed: {total_actions_processed} actions, {total_annotations_added} annotations added, {total_skipped} skipped',
                execution_time_ms=operation_execution_time
            )
            logger.info(f"Successfully created summary BatchTagLog {summary_log.id} for operation {operation_id}")
        except Exception as e:
            logger.error(f"Error creating summary BatchTagLog for operation {operation_id}: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())

        # Always clear the batch operation flag
        cache.delete('batch_operation_in_progress')


@staff_member_required
def batch_tag_text_filters_view(request):
    """Return only hardcoded language filters with counts of PS per language"""
    from django.http import JsonResponse
    from core.models import PS
    
    if request.method != 'GET':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        # Hardcoded language list from tag-hierarchy-slider
        languages = ['greek', 'latin', 'arabic', 'chinese', 'persian', 'sanskrit']
        
        # Build counts by PS.lang (case-insensitive match against the labels above)
        from django.db.models.functions import Lower
        lang_counts = dict(PS.objects.exclude(lang__isnull=True)
                          .values_list(Lower('lang'))
                          .order_by()
                          .annotate(count=models.Count('id')))
        
        # Prepare response restricted to known languages
        response_langs = {}
        for lang in languages:
            response_langs[lang] = int(lang_counts.get(lang, 0))
        
        return JsonResponse({
            'success': True,
            'languages': response_langs
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_undo_list_view(request):
    """Get list of recent undoable operations"""
    from django.http import JsonResponse
    from core.models import BatchTagLog
    
    if request.method != 'GET':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        # Get recent undo logs
        undo_logs = BatchTagLog.objects.select_related('original_command_log').order_by('-id')[:10]
        
        undo_list = []
        for log in undo_logs:
            undo_list.append({
                'id': log.id,
                'command_id': log.original_command_log.id,
                'operation_type': log.original_command_log.operation_type,
                'tag_names': log.original_command_log.tag_names,
                'timestamp': log.original_command_log.timestamp.isoformat(),
                'details': log.original_command_log.details
            })
        
        return JsonResponse({
            'success': True,
            'undo_list': undo_list
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_undo_view(request):
    """Undo a batch operation"""
    from django.http import JsonResponse
    from core.models import BatchTagLog
    import json
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        undo_log_id = data.get('undo_log_id')
        
        if not undo_log_id:
            return JsonResponse({'success': False, 'error': 'No undo log ID provided'})
        
        # Get the undo log
        undo_log = BatchTagLog.objects.get(id=undo_log_id)
        
        # Use batch tag service to undo the operation
        from core.services.batch_tag_service import BatchTagService
        batch_tag_service = BatchTagService()
        
        result = batch_tag_service.undo_operation(undo_log.id, request.user)
        
        if result.get('success'):
            return JsonResponse({
                'success': True,
                'message': result.get('message', 'Operation undone successfully')
            })
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Failed to undo operation')
            })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except BatchTagLog.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Undo log not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@staff_member_required
def batch_tag_redo_view(request):
    """Redo a batch operation (restore an undone operation)"""
    from django.http import JsonResponse
    from core.models import BatchTagLog
    import json
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=405)
    
    try:
        data = json.loads(request.body)
        undo_log_id = data.get('undo_log_id')
        
        if not undo_log_id:
            return JsonResponse({'success': False, 'error': 'No undo log ID provided'})
        
        # Get the undo log
        undo_log = BatchTagLog.objects.get(id=undo_log_id)
        
        # Check if the operation is actually undone
        if not undo_log.is_undone:
            return JsonResponse({
                'success': False,
                'error': 'Operation is not undone, cannot redo'
            })
        
        # Use batch tag service to redo the operation
        from core.services.batch_tag_service import BatchTagService
        batch_tag_service = BatchTagService()
        
        result = batch_tag_service.redo_operation(undo_log.id, request.user)
        
        if result.get('success'):
            return JsonResponse({
                'success': True,
                'message': result.get('message', 'Operation redone successfully')
            })
        else:
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Failed to redo operation')
            })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except BatchTagLog.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Undo log not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def _handle_selected_actions(request, data, selected_actions, selected_tags):
    """Handle selected_actions format using the new annotation system"""
    from django.http import JsonResponse
    from core.models import PS, Tag, UnifiedAnnotation, BatchTagLog, BatchTagCommandLog, UserProfile
    import time
    
    # Check annotation permission
    if not UserProfile.can_user_annotate(request.user):
        return JsonResponse({
            'success': False, 
            'error': 'You do not have permission to create annotations. Please contact an administrator.'
        }, status=403)
    
    if not selected_actions:
        return JsonResponse({'success': False, 'error': 'No actions selected'})
    
    if not selected_tags:
        return JsonResponse({'success': False, 'error': 'No tags selected'})
    
    # Process each selected action using the new annotation system
    annotations_created = 0
    annotations_skipped = 0
    updated_count = 0
    
    for action in selected_actions:
        ps_id = action.get('ps_id')
        snippet = action.get('snippet')
        action_type = action.get('action')
        start_pos = action.get('start_pos')
        end_pos = action.get('end_pos')
        
        # Handle case where ps_id is 0 (find all PS records containing the snippet)
        if ps_id == 0:
            # Prefer FTS prefix when available and accent sensitive
            if _sqlite_fts_ready() and True:  # accent sensitivity enforced by default here
                from django.db import connection
                prefixes = _build_prefix_set([snippet], min_prefix=3, max_prefix=24)
                match = _build_match_from_prefixes(prefixes) if prefixes else f'"{_normalize_query_term(snippet)}"'
                try:
                    with connection.cursor() as c:
                        c.execute(
                            """
                            SELECT core_ps.id
                            FROM core_ps
                            JOIN ps_fts ON ps_fts.rowid = core_ps.id
                            WHERE ps_fts MATCH ?
                            LIMIT 10000
                            """,
                            [match],
                        )
                        ids = [row[0] for row in c.fetchall()]
                    ps_records = PS.objects.filter(id__in=ids)
                except Exception:
                    from django.db.models import Q
                    ps_records = PS.objects.filter(content_text__icontains=snippet)
            else:
                from django.db.models import Q
                ps_records = PS.objects.filter(content_text__icontains=snippet)
        else:
            try:
                ps_records = [PS.objects.get(id=ps_id)]
            except PS.DoesNotExist:
                continue
        
        for ps in ps_records:
            if not ps.content_text:
                continue
            
            # Process each selected tag
            for tag_id in selected_tags:
                try:
                    tag = Tag.objects.get(id=tag_id)
                except Tag.DoesNotExist:
                    continue
                
                if action_type == 'add':
                    # Use provided positions or find snippet positions
                    if start_pos is not None and end_pos is not None:
                        positions = [(start_pos, end_pos)]
                    else:
                        # Find all positions of the snippet in the text
                        positions = []
                        text = ps.content_text
                        start = 0
                        while True:
                            pos = text.find(snippet, start)
                            if pos == -1:
                                break
                            positions.append((pos, pos + len(snippet)))
                            start = pos + 1
                    
                    # Create annotations for each position
                    for pos_start, pos_end in positions:
                        # Check if annotation already exists
                        existing = UnifiedAnnotation.objects.filter(
                            source_type='ps',
                            source_id=ps.id,
                            start_offset=pos_start,
                            end_offset=pos_end,
                            target_type='tag',
                            target_id=tag.id
                        ).first()
                        
                        if existing:
                            annotations_skipped += 1
                            continue
                        
                        # Extract Morpheus data from action if available
                        morpheus_data = action.get('morpheus_data')
                        ambiguity_text = None
                        overriding_parse = None
                        
                        if morpheus_data:
                            # Get formatted disambiguation data for this snippet
                            formatted_disambiguation = morpheus_data.get('formatted_disambiguation', {})
                            if snippet in formatted_disambiguation:
                                formatted_lemmas = formatted_disambiguation[snippet]
                                if formatted_lemmas and '|' in formatted_lemmas:
                                    # Multiple lemmas - store as pipe-separated string
                                    ambiguity_text = formatted_lemmas
                                elif formatted_lemmas:
                                    # Single lemma - no ambiguity
                                    overriding_parse = formatted_lemmas
                            else:
                                # Fallback to raw disambiguation data - format it properly
                                disambiguation = morpheus_data.get('disambiguation', {})
                                if snippet in disambiguation:
                                    possible_lemmas = disambiguation[snippet]
                                    if len(possible_lemmas) > 1:
                                        # Multiple lemmas - store as pipe-separated string
                                        ambiguity_text = ' | '.join(possible_lemmas)
                                    elif possible_lemmas:
                                        # Single lemma - no ambiguity
                                        overriding_parse = possible_lemmas[0]
                            
                            # Get formatted morphological analysis for this snippet
                            formatted_morphology = morpheus_data.get('formatted_morphology', {})
                            if snippet in formatted_morphology:
                                ambiguity_text = formatted_morphology[snippet]
                            else:
                                # Fallback to raw analysis data - format it properly
                                analysis = morpheus_data.get('analysis', {})
                                if snippet in analysis:
                                    # Use the Morpheus service's formatting method for Unicode conversion
                                    from core.services.morpheus_service import MorpheusService
                                    morpheus_service = MorpheusService()
                                    ambiguity_text = morpheus_service._format_morphological_analysis(analysis[snippet])
                        else:
                            # No Morpheus data provided - analyze the snippet directly
                            try:
                                from core.services.morpheus_service import MorpheusService
                                morpheus_service = MorpheusService()
                                # Determine language and use appropriate analysis method
                                # For now, assume Greek unless we have a way to detect Latin
                                if any(char in snippet for char in 'aeiouAEIOU') and len(snippet) > 2:
                                    # Simple heuristic: if it looks like Latin, try Latin analysis
                                    form_result = morpheus_service.analyze_latin_lemma(snippet)
                                    if not form_result['success']:
                                        # Fallback to Greek analysis
                                        form_result = morpheus_service.analyze_greek_form(snippet)
                                else:
                                    form_result = morpheus_service.analyze_greek_form(snippet)
                                
                                if form_result['success']:
                                    # Extract morphological analysis and format as pipe-separated string
                                    if form_result.get('formatted_morphology'):
                                        # Use pre-formatted morphology if available (from Latin analysis)
                                        ambiguity_text = form_result['formatted_morphology']
                                    elif form_result.get('analysis'):
                                        # Use the Morpheus service's formatting method for Unicode conversion
                                        ambiguity_text = morpheus_service._format_morphological_analysis(form_result['analysis'])

                                    # Extract disambiguation data
                                    if form_result.get('formatted_disambiguation') and snippet in form_result['formatted_disambiguation']:
                                        # Use pre-formatted disambiguation if available (from Latin analysis)
                                        if not ambiguity_text:  # Don't overwrite if we already have morphology
                                            ambiguity_text = form_result['formatted_disambiguation'][snippet]
                                    elif form_result.get('disambiguation') and snippet in form_result['disambiguation']:
                                        # Process disambiguation data
                                        possible_lemmas = form_result['disambiguation'][snippet]
                                        if len(possible_lemmas) > 1:
                                            # Multiple lemmas - store as pipe-separated string
                                            ambiguity_text = ' | '.join(possible_lemmas)
                                        else:
                                            # Single lemma - no ambiguity
                                            overriding_parse = possible_lemmas[0] if possible_lemmas else None
                                    
                                    # If no ambiguity but we have forms, set overriding_parse to the lemma
                                    if not ambiguity_text and not overriding_parse and form_result.get('forms'):
                                        # For Latin analysis, the lemma is usually the first form or we can use the original snippet
                                        overriding_parse = snippet
                            except Exception as e:
                                logger.warning(f"Failed to analyze snippet '{snippet}' with Morpheus: {e}")
                        
                        # Determine snippet language based on content (Greek detection)
                        snippet_lang = UnifiedAnnotation.detect_snippet_language(snippet).lower()

                        # Create new annotation
                        UnifiedAnnotation.objects.create(
                            source_type='ps',
                            source_id=ps.id,
                            source_name=ps.name,
                            start_offset=pos_start,
                            end_offset=pos_end,
                            target_type='tag',
                            target_id=tag.id,
                            target_name=tag.name,
                            snippet=snippet,
                            annotation_type='Manual',
                            snippet_lang=snippet_lang,
                            created_by=request.user,
                            # Morpheus disambiguation fields (populated from Morpheus analysis)
                            parsing_options=ambiguity_text,
                            overriding_parse=overriding_parse
                        )
                        annotations_created += 1
                        
                        # Log the annotation creation
                        IndividualTagLog.objects.create(
                            user=request.user,
                            action='add',
                            tag_name=tag.name,
                            snippet=snippet,
                            ps_name=ps.name,
                            details=f'Created annotation at position {pos_start}-{pos_end}'
                        )
                
                elif action_type == 'remove':
                    # Remove existing annotations for this tag and snippet
                    annotations_to_remove = UnifiedAnnotation.objects.filter(
                        source_type='ps',
                        source_id=ps.id,
                        target_type='tag',
                        target_id=tag.id,
                        snippet=snippet
                    )
                    
                    removed_count = annotations_to_remove.count()
                    annotations_to_remove.delete()
                    
                    if removed_count > 0:
                        IndividualTagLog.objects.create(
                            user=request.user,
                            action='remove',
                            tag_name=tag.name,
                            snippet=snippet,
                            ps_name=ps.name,
                            details=f'Removed {removed_count} annotation(s)'
                        )
        
        updated_count += 1
    
    # Log the batch command
    start_time = time.time()
    
    # Collect tag and snippet information
    tag_codes = set()
    tag_names = set()
    snippets = set()
    
    for action in selected_actions:
        snippet = action.get('snippet', '')
        if snippet:
            snippets.add(snippet)
    
    # Get tag information from selected_tags
    for tag_id in selected_tags:
        try:
            tag = Tag.objects.get(id=tag_id)
            tag_codes.add(tag_id)
            tag_names.add(tag.name)
        except Tag.DoesNotExist:
            pass
    
    execution_time = int((time.time() - start_time) * 1000)
    
    # Create command log entry
    if tag_codes and snippets:
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='add',
            tag_codes=list(tag_codes),
            tag_names=list(tag_names),
            snippets=list(snippets),
            total_ps_processed=updated_count,
            total_tags_added=annotations_created,
            total_skipped=annotations_skipped,
            details=f'Batch tag addition command executed via selected_actions format with {annotations_created} annotations created',
            execution_time_ms=execution_time
        )
    
    return JsonResponse({
        'success': True,
        'message': f'Successfully created {annotations_created} annotations from {updated_count} selected actions.',
        'annotations_created': annotations_created,
        'annotations_skipped': annotations_skipped
    })
