import re
import logging
import time
from typing import List, Dict, Any, Optional
from django.db import transaction
from django.db.models import Q
from django.core.cache import cache
from django.utils import timezone
from core.models import PS, Tag, QU, IndividualTagLog, BatchTagCommandLog, BatchTagLog, UnifiedAnnotation
from collections import defaultdict

logger = logging.getLogger(__name__)


class BatchTagService:
    """Service for handling batch tagging operations with the new standoff annotation system"""

    def __init__(self):
        self.chunk_size = 1000  # Process records in chunks of 1000
        self.progress_cache_timeout = 300  # 5 minutes

    
    def _update_progress(self, operation_id: str, current: int, total: int, status: str = 'processing', message: str = ''):
        """Update progress for a batch operation"""
        progress_data = {
            'current': current,
            'total': total,
            'percentage': int((current / total) * 100) if total > 0 else 0,
            'status': status,
            'message': message,
            'timestamp': time.time()
        }
        cache.set(f'batch_progress_{operation_id}', progress_data, self.progress_cache_timeout)
        logger.info(f"Progress update for {operation_id}: {current}/{total} ({progress_data['percentage']}%) - {status}")
    
    def _get_progress(self, operation_id: str) -> Dict[str, Any]:
        """Get current progress for a batch operation"""
        return cache.get(f'batch_progress_{operation_id}', {
            'current': 0,
            'total': 0,
            'percentage': 0,
            'status': 'not_started',
            'message': '',
            'timestamp': time.time()
        })

    def request_cancellation(self, operation_id: str) -> None:
        """Signal cancellation for the given operation."""
        try:
            cache.set(f'batch_cancel_{operation_id}', True, self.progress_cache_timeout)
        except Exception:
            pass

    def is_cancellation_requested(self, operation_id: str) -> bool:
        """Check if cancellation was requested for the given operation."""
        try:
            return bool(cache.get(f'batch_cancel_{operation_id}', False))
        except Exception:
            return False

    def clear_cancellation(self, operation_id: str) -> None:
        """Clear cancellation flag for the given operation."""
        try:
            cache.delete(f'batch_cancel_{operation_id}')
        except Exception:
            pass
    
    def _process_in_chunks(self, queryset, chunk_size: int = None):
        """Process queryset in chunks to avoid memory issues"""
        if chunk_size is None:
            chunk_size = self.chunk_size
        
        total_count = queryset.count()
        processed = 0
        
        while processed < total_count:
            chunk = queryset[processed:processed + chunk_size]
            yield chunk, processed, total_count
            processed += chunk_size
    
    def preview_batch_tag_optimized(self, model_name: str, search_criteria: Dict[str, Any],
                                   tag_code: str, action: str = 'add', operation_id: str = None,
                                   preview_limit: int = 500, snippet_lang_mode: str = 'auto') -> Dict[str, Any]:
        """Optimized preview method with database-level filtering and efficient processing"""
        try:
            if model_name not in ['ps', 'qu']:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = PS if model_name == 'ps' else QU
            
            # Verify tag exists
            try:
                tag = Tag.objects.get(id=tag_code)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with code "{tag_code}" not found'
                }
            
            # OPTIMIZATION: Use database-level filtering to find records containing snippets
            snippets = search_criteria.get('snippets', [])
            text_filters = search_criteria.get('text_filters', [])
            case_sensitive = search_criteria.get('case_sensitive', False)
            
            if not snippets:
                return {
                    'success': True,
                    'preview_data': [],
                    'skipped_data': [],
                    'total_actions': 0,
                    'skipped_count': 0
                }
            
            # Build efficient database query with chunked processing to avoid expression tree overflow
            chunk_size = 50  # Process snippets in chunks to avoid database limits
            
            # Apply text filters first to reduce the dataset
            if text_filters:
                text_filter_query = Q()
                for filter_name in text_filters:
                    text_filter_query |= Q(lang__icontains=filter_name) | Q(author__icontains=filter_name) | Q(title__icontains=filter_name)
                base_queryset = model.objects.filter(text_filter_query)
            else:
                base_queryset = model.objects.all()
            
            # Process snippets in chunks to avoid expression tree overflow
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
            queryset = model.objects.filter(id__in=ps_ids)
            
            # Limit results for performance
            queryset = queryset[:preview_limit]
            
            if not queryset.exists():
                return {
                    'success': True,
                    'preview_data': [],
                    'skipped_data': [],
                    'total_actions': 0,
                    'skipped_count': 0
                }
            
            # Pre-fetch existing annotations to avoid N+1 queries
            ps_ids = list(queryset.values_list('id', flat=True))
            existing_annotations = {}
            
            if ps_ids:
                annotations_qs = UnifiedAnnotation.objects.filter(
                    source_type=model_name,
                    target_type='tag',
                    target_id=tag.id,
                    source_id__in=ps_ids
                ).values('source_id', 'start_offset', 'end_offset')
                
                for ann in annotations_qs:
                    if ann['source_id'] not in existing_annotations:
                        existing_annotations[ann['source_id']] = set()
                    existing_annotations[ann['source_id']].add((ann['start_offset'], ann['end_offset']))
            
            # Process records efficiently
            preview_data = []
            skipped_data = []
            total_actions = 0
            skipped_count = 0
            
            for record in queryset:
                text = getattr(record, 'content_text' if model_name == 'ps' else 'answer') or ''
                if not text:
                    continue
                
                # Find snippet positions efficiently
                for snippet in snippets:
                    word_positions = self._find_whole_word_positions(text, snippet, case_sensitive)
                    
                    for start_pos, end_pos in word_positions:
                        # Check if annotation already exists
                        existing_positions = existing_annotations.get(record.id, set())
                        is_annotated = (start_pos, end_pos) in existing_positions
                        
                        # Get context for display
                        context_start = max(0, start_pos - 150)
                        context_end = min(len(text), end_pos + 150)
                        context_before = text[context_start:start_pos]
                        context_after = text[end_pos:context_end]
                        
                        if action == 'add':
                            if is_annotated:
                                # Skip existing annotations
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': context_start > 0,
                                    'is_after_truncated': context_end < len(text),
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotation_already_exists',
                                    'details': f'Annotation for tag "{tag.name}" already exists for snippet "{snippet}" at position {start_pos}-{end_pos}'
                                })
                                skipped_count += 1
                            else:
                                # Add to preview data
                                preview_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': context_start > 0,
                                    'is_after_truncated': context_end < len(text),
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': action,
                                    'new_annotation': f"Add annotation: {tag.name} (ID: {tag.id}) at position {start_pos}-{end_pos}",
                                    'existing_annotation': '',
                                    'start_pos': start_pos,
                                    'end_pos': end_pos
                                })
                                total_actions += 1
                        elif action == 'remove':
                            if not is_annotated:
                                # Skip if no annotation exists
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': context_start > 0,
                                    'is_after_truncated': context_end < len(text),
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotation_not_found',
                                    'details': f'Annotation for tag "{tag.name}" not found for snippet "{snippet}" at position {start_pos}-{end_pos}'
                                })
                                skipped_count += 1
                            else:
                                # Add to preview data for removal
                                preview_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': context_start > 0,
                                    'is_after_truncated': context_end < len(text),
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': action,
                                    'new_annotation': '',
                                    'existing_annotation': f"Remove annotation: {tag.name} (ID: {tag.id}) at position {start_pos}-{end_pos}",
                                    'start_pos': start_pos,
                                    'end_pos': end_pos
                                })
                                total_actions += 1
                        
                        # Early termination for performance
                        if len(preview_data) >= preview_limit:
                            break
                    
                    if len(preview_data) >= preview_limit:
                        break
                
                if len(preview_data) >= preview_limit:
                    break
            
            return {
                'success': True,
                'preview_data': preview_data,
                'skipped_data': skipped_data,
                'total_actions': total_actions,
                'skipped_count': skipped_count,
                'tag_code': tag_code,
                'action': action
            }
            
        except Exception as e:
            logger.error(f"Error in optimized preview: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def preview_batch_tag_remove_direct(self, model_name: str, search_criteria: Dict[str, Any], 
                                       tag_code: str, operation_id: str = None,
                                       preview_limit: int = 100) -> Dict[str, Any]:
        """Preview batch tag removal by working directly with UnifiedAnnotation table"""
        try:
            if model_name not in ['ps', 'qu']:
                raise ValueError(f"Unsupported model: {model_name}")
            
            # Verify tag exists
            try:
                tag = Tag.objects.get(id=tag_code)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with code "{tag_code}" not found'
                }
            
            # Start with all annotations for this tag
            annotations_query = UnifiedAnnotation.objects.filter(
                source_type=model_name,
                target_type='tag',
                target_id=tag.id
            )
            
            # Apply snippet filters if provided
            snippets = search_criteria.get('snippets', [])
            if snippets:
                # Filter annotations by snippet content
                snippet_query = Q()
                for snippet in snippets:
                    if search_criteria.get('case_sensitive', False):
                        snippet_query = snippet_query | Q(snippet__contains=snippet)
                    else:
                        snippet_query = snippet_query | Q(snippet__icontains=snippet)
                annotations_query = annotations_query.filter(snippet_query)
            
            # Apply text filters if provided
            text_filters = search_criteria.get('text_filters', [])
            if text_filters:
                # Get PS/QU records that match text filters
                model = PS if model_name == 'ps' else QU
                text_filter_queryset = self._build_text_filter_query(model, text_filters)
                matching_record_ids = text_filter_queryset.values_list('id', flat=True)
                annotations_query = annotations_query.filter(source_id__in=matching_record_ids)
            
            # Get the annotations
            annotations = annotations_query.select_related('created_by', 'updated_by')[:preview_limit]
            
            # Build preview data
            preview_data = []
            skipped_data = []
            
            for annotation in annotations:
                # Get the source record
                try:
                    if model_name == 'ps':
                        source_record = PS.objects.get(id=annotation.source_id)
                        record_name = source_record.name
                        text_content = source_record.content_text or ''
                    else:  # QU
                        source_record = QU.objects.get(id=annotation.source_id)
                        record_name = source_record.name
                        text_content = source_record.answer or ''
                except (PS.DoesNotExist, QU.DoesNotExist):
                    # Skip if source record doesn't exist
                    skipped_data.append({
                        'annotation_id': annotation.id,
                        'ps_id': annotation.source_id,
                        'ps_name': f'Record {annotation.source_id} (not found)',
                        'snippet': annotation.snippet,
                        'action': 'skip',
                        'reason': 'source_record_not_found',
                        'details': f'Source {model_name} record {annotation.source_id} not found'
                    })
                    continue
                
                # Get context around the annotation
                context_before, context_after, is_before_truncated, is_after_truncated = self._get_annotation_context(
                    text_content, annotation.start_offset, annotation.end_offset
                )
                
                preview_data.append({
                    'annotation_id': annotation.id,
                    'ps_id': annotation.source_id,
                    'ps_name': record_name,
                    'snippet': annotation.snippet,
                    'context_before': context_before,
                    'context_after': context_after,
                    'is_before_truncated': is_before_truncated,
                    'is_after_truncated': is_after_truncated,
                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                    'action': 'remove',
                    'start_offset': annotation.start_offset,
                    'end_offset': annotation.end_offset,
                    'annotation_type': annotation.annotation_type,
                    'created_at': annotation.created_at,
                    'created_by': annotation.created_by.username if annotation.created_by else 'Unknown'
                })
            
            return {
                'success': True,
                'preview_data': preview_data,
                'skipped_data': skipped_data,
                'total_actions': len(preview_data),
                'skipped_count': len(skipped_data),
                'tag_code': tag_code,
                'action': 'remove'
            }
            
        except Exception as e:
            logger.error(f"Batch tag remove preview failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def execute_batch_tag_remove_direct(self, model_name: str, search_criteria: Dict[str, Any], 
                                       tag_code: str, user=None, operation_id: str = None) -> Dict[str, Any]:
        """Execute batch tag removal by working directly with UnifiedAnnotation table"""
        try:
            if model_name not in ['ps', 'qu']:
                raise ValueError(f"Unsupported model: {model_name}")
            
            # Verify tag exists
            try:
                tag = Tag.objects.get(id=tag_code)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with code "{tag_code}" not found'
                }
            
            # Start with all annotations for this tag
            annotations_query = UnifiedAnnotation.objects.filter(
                source_type=model_name,
                target_type='tag',
                target_id=tag.id
            )
            
            # Apply snippet filters if provided
            snippets = search_criteria.get('snippets', [])
            if snippets:
                # Filter annotations by snippet content
                snippet_query = Q()
                for snippet in snippets:
                    if search_criteria.get('case_sensitive', False):
                        snippet_query = snippet_query | Q(snippet__contains=snippet)
                    else:
                        snippet_query = snippet_query | Q(snippet__icontains=snippet)
                annotations_query = annotations_query.filter(snippet_query)
            
            # Apply text filters if provided
            text_filters = search_criteria.get('text_filters', [])
            if text_filters:
                # Get PS/QU records that match text filters
                model = PS if model_name == 'ps' else QU
                text_filter_queryset = self._build_text_filter_query(model, text_filters)
                matching_record_ids = text_filter_queryset.values_list('id', flat=True)
                annotations_query = annotations_query.filter(source_id__in=matching_record_ids)
            
            # Short-circuit if nothing to remove
            import time as _t
            _t0 = _t.time()
            exists_flag = annotations_query.exists()
            logger.info(f"[semi-remove] exists() took {(_t.time()-_t0):.3f}s")
            if not exists_flag:
                return {
                    'success': True,
                    'removed': 0,
                    'skipped': 0,
                    'message': 'No annotations found to remove'
                }
            
            # Prefetch minimal undo data once, then perform a single bulk delete
            _t1 = _t.time()
            undo_rows = list(annotations_query.values(
                'source_type', 'source_id', 'start_offset', 'end_offset', 'target_id', 'snippet', 'annotation_type'
            ))
            logger.info(f"[semi-remove] values(list) fetched {len(undo_rows)} rows in {(_t.time()-_t1):.3f}s")

            total_to_remove = len(undo_rows)
            if operation_id:
                self._update_progress(
                    operation_id, 0, total_to_remove, 'starting',
                    f'Starting removal of {total_to_remove} annotations...'
                )

            # Execute one bulk delete
            _t2 = _t.time()
            removed_tuple = annotations_query.delete()
            logger.info(f"[semi-remove] bulk delete took {(_t.time()-_t2):.3f}s")
            # Django returns (num_deleted, {"app.Model": count, ...})
            removed_count = int(removed_tuple[0] if isinstance(removed_tuple, tuple) else removed_tuple or 0)

            # Prepare and cache undo data (once)
            if operation_id:
                undo_data = {
                    'annotations_removed': undo_rows,
                    'operation_type': 'remove',
                    'tag_id': tag.id,
                    'tag_name': tag.name,
                    'timestamp': timezone.now().isoformat()
                }
                _t3 = _t.time()
                cache.set(f'undo_data_{operation_id}', undo_data, timeout=3600)
                logger.info(f"[semi-remove] caching undo data took {(_t.time()-_t3):.3f}s")

                # Finalize progress in one go
                self._update_progress(
                    operation_id, removed_count, total_to_remove or removed_count, 'removing',
                    f'Removed {removed_count}/{total_to_remove or removed_count} annotations (100%)'
                )

            logger.info(f"[semi-remove] total service time: exists+values+delete+cache={( _t.time()-_t0):.3f}s")

            return {
                'success': True,
                'removed': removed_count,
                'skipped': 0,
                'message': f'Successfully removed {removed_count} annotations for tag "{tag.name}"'
            }
            
        except Exception as e:
            logger.error(f"Batch tag remove execution failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def preview_batch_tag(self, model_name: str, search_criteria: Dict[str, Any], 
                         tag_code: str, action: str = 'add', operation_id: str = None,
                         preview_limit: int = 100) -> Dict[str, Any]:
        """Preview batch tagging operation without executing it"""
        try:
            if model_name not in ['ps', 'qu']:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = PS if model_name == 'ps' else QU
            
            # Verify tag exists
            try:
                tag = Tag.objects.get(id=tag_code)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with code "{tag_code}" not found'
                }
            
            # Build query based on search criteria
            logger.info(f"Search criteria: {search_criteria}")
            
            if 'text_filters' in search_criteria and 'snippets' in search_criteria:
                # Handle combined text filters and snippets
                text_filter_queryset = self._build_text_filter_query(model, search_criteria['text_filters'])
                # For combined mode, we need to process each PS record that matches text filters
                # and then find snippets within those records
                # Optimize: filter to records that actually contain the snippets
                snippet_query = Q()
                for snippet in search_criteria['snippets']:
                    if model == PS:
                        snippet_query = snippet_query | Q(content_text__icontains=snippet)
                    elif model == QU:
                        snippet_query = snippet_query | Q(answer__icontains=snippet)
                queryset = text_filter_queryset.filter(snippet_query)
                logger.info(f"Using combined mode - text filters: {search_criteria['text_filters']}, snippets: {search_criteria['snippets']}")
            elif 'text_filters' in search_criteria:
                # Handle text filter-based search only
                queryset = self._build_text_filter_query(model, search_criteria['text_filters'])
                logger.info(f"Using text filters only mode - text filters: {search_criteria['text_filters']}")
            else:
                # Handle snippet-based search (existing logic)
                queryset = self._build_search_query(model, search_criteria)
                logger.info(f"Using snippets only mode - search_criteria: {search_criteria}")
            
            if not queryset.exists():
                return {
                    'success': True,
                    'preview': {
                        'records_found': 0,
                        'records_to_modify': 0,
                        'tag_code': tag_code,
                        'action': action,
                        'sample_records': []
                    },
                    'preview_data': [],
                    'skipped_data': [],
                    'total_actions': 0,
                    'skipped_count': 0,
                    'tag_code': tag_code,
                    'action': action
                }
            
            # Note: Don't limit queryset here - we need to process all records to get accurate skipped counts
            # The preview limit will be applied to the final results
            
            # Generate preview data for the new annotation system
            preview_data = []
            skipped_data = []
            skipped_count = 0
            total_records = queryset.count()
            case_sensitive = bool(search_criteria.get('case_sensitive', False))
            
            # Pre-fetch existing annotations to avoid N+1 queries
            # Note: For snippet-based searches, we still need to check individual positions
            existing_annotations = self._get_existing_annotations_bulk(queryset, tag, model_name)
            
            # Process in chunks for better performance
            for chunk, processed, total in self._process_in_chunks(queryset):
                if operation_id:
                    self._update_progress(operation_id, processed, total, 'previewing', 
                                        f'Processing chunk {processed//self.chunk_size + 1}')
                
                for record in chunk:
                    # Get the text field based on model - use content_text for PS
                    if model_name == 'ps':
                        text_field = 'content_text'
                    else:  # QU model
                        text_field = 'answer'
                    
                    text = getattr(record, text_field) or ''
                    if not text:
                        continue
                    
                    # Handle different filter types
                    if 'text_filters' in search_criteria and 'snippets' in search_criteria and search_criteria['text_filters'] and search_criteria['snippets']:
                        # Combined mode: text filters + snippets
                        # Find snippets within PS records that match text filters
                        for snippet in search_criteria['snippets']:
                            # Find all whole word positions for this snippet
                            word_positions = self._find_whole_word_positions(text, snippet, case_sensitive)
                            
                            for start_pos, end_pos in word_positions:
                                
                                # Get context (150 characters before and after)
                                context_start = max(0, start_pos - 150)
                                context_end = min(len(text), end_pos + 150)
                                context_before = text[context_start:start_pos]
                                context_after = text[end_pos:context_end]
                                
                                # Determine if context is truncated
                                is_before_truncated = context_start > 0
                                is_after_truncated = context_end < len(text)
                                
                                # Check if this specific snippet is already annotated with this tag
                                # For snippet-based searches, we need to check individual positions
                                key = (record.id, start_pos, end_pos)
                                is_annotated = key in existing_annotations
                                
                                if action == 'add':
                                    if is_annotated:
                                        # Skip if adding and annotation already exists for this snippet
                                        skipped_data.append({
                                            'ps_id': record.id,
                                            'ps_name': record.name,
                                            'snippet': snippet,
                                            'context_before': context_before,
                                            'context_after': context_after,
                                            'is_before_truncated': is_before_truncated,
                                            'is_after_truncated': is_after_truncated,
                                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                            'action': 'skip',
                                            'reason': 'annotation_already_exists',
                                            'details': f'Annotation for tag "{tag_code}" already exists for snippet "{snippet}" at position {start_pos}-{end_pos} in PS record "{record.name}" (matched by text filter)'
                                        })
                                        skipped_count += 1
                                        continue
                                elif action == 'remove':
                                    if not is_annotated:
                                        # Skip if removing and annotation doesn't exist for this snippet
                                        skipped_data.append({
                                            'ps_id': record.id,
                                            'ps_name': record.name,
                                            'snippet': snippet,
                                            'context_before': context_before,
                                            'context_after': context_after,
                                            'is_before_truncated': is_before_truncated,
                                            'is_after_truncated': is_after_truncated,
                                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                            'action': 'skip',
                                            'reason': 'annotation_not_found',
                                            'details': f'Annotation for tag "{tag_code}" not found for snippet "{snippet}" at this position in PS record "{record.name}" (matched by text filter)'
                                        })
                                        skipped_count += 1
                                        continue
                                
                                # Add to preview data for combined mode
                                preview_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': is_before_truncated,
                                    'is_after_truncated': is_after_truncated,
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': action,
                                    'new_hyperlink': f"{tag_code}",
                                    'existing_hyperlink': self._get_annotation_text_at_position(record, tag, start_pos, end_pos, model_name) if action == 'remove' else '',
                                    'start_pos': start_pos,
                                    'end_pos': end_pos
                                })
                    elif 'text_filters' in search_criteria and search_criteria['text_filters']:
                        # This is a text filter-based request - apply tag to entire PS record
                        # Check if this PS record already has annotations for this tag
                        record_annotations = [a for key, anns in existing_annotations.items() if key[0] == record.id for a in anns]
                        existing_annotation_count = len(record_annotations)
                        
                        if action == 'add':
                            if existing_annotation_count > 0:
                                # Skip if adding and annotations already exist
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': f"PS record '{record.name}'",
                                    'context_before': text[:200] + '...' if len(text) > 200 else text,
                                    'context_after': '',
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotations_already_exist',
                                    'details': f'Annotations for tag "{tag_code}" already exist in PS record "{record.name}"'
                                })
                                skipped_count += 1
                                continue
                        elif action == 'remove':
                            if existing_annotation_count == 0:
                                # Skip if removing and annotations don't exist
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': f"PS record '{record.name}'",
                                    'context_before': text[:200] + '...' if len(text) > 200 else text,
                                    'context_after': '',
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotations_not_found',
                                    'details': f'Annotations for tag "{tag_code}" not found in PS record "{record.name}"'
                                })
                                skipped_count += 1
                                continue
                        
                        # Add to preview data for text filter-based operations
                        preview_data.append({
                            'ps_id': record.id,
                            'ps_name': record.name,
                            'snippet': f"PS record '{record.name}'",
                            'context_before': text[:200] + '...' if len(text) > 200 else text,
                            'context_after': '',
                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                            'action': action,
                            'new_annotation': f"Add annotation: {tag.name} ({tag_code}) to entire PS record",
                            'existing_annotation': f"Remove all annotations for {tag.name} ({tag_code})" if action == 'remove' else '',
                            'start_pos': 0,
                            'end_pos': len(text) if text else 0
                        })
                    elif 'snippets' in search_criteria and search_criteria['snippets']:
                        # This is an AJAX request with snippets
                        # Remove duplicate snippets from search criteria
                        unique_snippets = list(dict.fromkeys(search_criteria['snippets']))  # Preserves order
                        for snippet in unique_snippets:
                            # Find all whole word positions for this snippet
                            word_positions = self._find_whole_word_positions(text, snippet, case_sensitive)
                            
                            for start_pos, end_pos in word_positions:
                                
                                # Get context (150 characters before and after)
                                context_start = max(0, start_pos - 150)
                                context_end = min(len(text), end_pos + 150)
                                context_before = text[context_start:start_pos]
                                context_after = text[end_pos:context_end]
                                
                                # Determine if context is truncated
                                is_before_truncated = context_start > 0
                                is_after_truncated = context_end < len(text)
                                
                                # Check if this specific snippet is already annotated with this tag
                                # For snippet-based searches, we need to check individual positions
                                key = (record.id, start_pos, end_pos)
                                is_annotated = key in existing_annotations
                                
                                if action == 'add':
                                    if is_annotated:
                                        # Skip if adding and annotation already exists for this snippet
                                        skipped_data.append({
                                            'ps_id': record.id,
                                            'ps_name': record.name,
                                            'snippet': snippet,
                                            'context_before': context_before,
                                            'context_after': context_after,
                                            'is_before_truncated': is_before_truncated,
                                            'is_after_truncated': is_after_truncated,
                                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                            'action': 'skip',
                                            'reason': 'annotation_already_exists',
                                            'details': f'Annotation for tag "{tag_code}" already exists for snippet "{snippet}" at position {start_pos}-{end_pos} in this record'
                                        })
                                        skipped_count += 1
                                        continue
                                elif action == 'remove':
                                    if not is_annotated:
                                        # For remove operations, show all matching snippets but mark those without tags as skipped
                                        skipped_data.append({
                                            'ps_id': record.id,
                                            'ps_name': record.name,
                                            'snippet': snippet,
                                            'context_before': context_before,
                                            'context_after': context_after,
                                            'is_before_truncated': is_before_truncated,
                                            'is_after_truncated': is_after_truncated,
                                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                            'action': 'skip',
                                            'reason': 'annotation_not_found',
                                            'details': f'Annotation for tag "{tag_code}" not found for snippet "{snippet}" at this position - no tag to remove'
                                        })
                                        skipped_count += 1
                                        continue
                                
                                # Add to preview data
                                preview_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': snippet,
                                    'context_before': context_before,
                                    'context_after': context_after,
                                    'is_before_truncated': is_before_truncated,
                                    'is_after_truncated': is_after_truncated,
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': action,
                                    'new_annotation': f"Add annotation: {tag.name} (ID: {tag.id}) at position {start_pos}-{end_pos}",
                                    'existing_annotation': self._get_annotation_text_at_position(record, tag, start_pos, end_pos, model_name) if action == 'remove' else '',
                                    'start_pos': start_pos,
                                    'end_pos': end_pos
                                })
                    else:
                        # This is a form-based request or general search
                        # For the new annotation system, we need to check if annotations exist
                        record_annotations = [a for key, anns in existing_annotations.items() if key[0] == record.id for a in anns]
                        existing_annotation_count = len(record_annotations)
                        
                        if existing_annotation_count > 0:
                            if action == 'add':
                                # Skip if adding and annotations already exist
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': tag_code,
                                    'context_before': text[:200] + '...' if len(text) > 200 else text,
                                    'context_after': '',
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotations_already_exist',
                                    'details': f'Annotations for tag "{tag_code}" already exist in record'
                                })
                                skipped_count += 1
                                continue
                        else:
                            if action == 'remove':
                                # Skip if removing and annotations don't exist
                                skipped_data.append({
                                    'ps_id': record.id,
                                    'ps_name': record.name,
                                    'snippet': tag_code,
                                    'context_before': text[:200] + '...' if len(text) > 200 else text,
                                    'context_after': '',
                                    'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                                    'action': 'skip',
                                    'reason': 'annotations_not_found',
                                    'details': f'Annotations for tag "{tag_code}" not found in record'
                                })
                                skipped_count += 1
                                continue
                        
                        # Add to preview data
                        preview_data.append({
                            'ps_id': record.id,
                            'ps_name': record.name,
                            'snippet': tag_code,
                            'context_before': text[:200] + '...' if len(text) > 200 else text,
                            'context_after': '',
                            'tags': [{'id': tag.id, 'name': tag.name, 'rgb': tag.rgb or '#666666'}],
                            'action': action,
                            'new_annotation': f"Add annotation: {tag.name} ({tag_code}) to record",
                            'existing_annotation': f"Remove all annotations for {tag.name} ({tag_code})" if action == 'remove' else ''
                        })
            
            # Update final progress
            if operation_id:
                self._update_progress(operation_id, total_records, total_records, 'completed', 
                                    f'Preview completed: {len(preview_data)} actions, {skipped_count} skipped')
            
            return {
                'success': True,
                'preview': {
                    'records_found': len(preview_data) + len(skipped_data),
                    'records_to_modify': len(preview_data),
                    'tag_code': tag_code,
                    'action': action,
                    'sample_records': preview_data[:5]  # First 5 records as sample
                },
                'preview_data': preview_data,  # Show ALL actions, no limit
                'skipped_data': skipped_data,  # Show ALL skipped data
                'total_actions': len(preview_data),  # Total actions (could be thousands)
                'skipped_count': skipped_count,
                'tag_code': tag_code,
                'action': action
            }
            
        except Exception as e:
            logger.error(f"Batch tag preview failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def execute_batch_tag(self, model_name: str, search_criteria: Dict[str, Any], 
                         tag_code: str, action: str = 'add', user=None) -> Dict[str, Any]:
        """Execute batch tagging operation with the new annotation system"""
        try:
            if model_name not in ['ps', 'qu']:
                raise ValueError(f"Unsupported model: {model_name}")
            
            model = PS if model_name == 'ps' else QU
            
            # Verify tag exists
            try:
                tag = Tag.objects.get(id=tag_code)
            except Tag.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Tag with code "{tag_code}" not found'
                }
            
            # Build query based on search criteria
            queryset = self._build_search_query(model, search_criteria)
            
            if not queryset.exists():
                return {
                    'success': True,
                    'result': {
                        'records_found': 0,
                        'records_modified': 0,
                        'tag_code': tag_code,
                        'action': action
                    }
                }
            
            records_modified = 0
            
            with transaction.atomic():
                # Log the batch operation
                batch_log = BatchTagLog.objects.create(
                    action=action,
                    tag_name=tag_code,
                    snippet=f"Batch operation on {model_name}",
                    ps_name=f"{queryset.count()} records",
                    details=f"Search criteria: {search_criteria}",
                    user=user
                )
                
                # Generate Morpheus data for snippets if available
                morpheus_data = None
                snippets = search_criteria.get('snippets', None)
                if snippets and action == 'add':
                    try:
                        from core.services.morpheus_service import MorpheusService
                        morpheus_service = MorpheusService()

                        # Determine language based on user selection
                        if snippet_lang_mode == 'auto':
                            # Will be determined per snippet later in _add_annotations_to_record
                            language = None
                        elif snippet_lang_mode in ['greek', 'latin']:
                            # Use user's explicit choice for all snippets
                            language = snippet_lang_mode
                        else:
                            # Fallback to Greek for invalid values
                            language = 'greek'

                        # Generate Morpheus analysis for all unique snippets
                        formatted_data = {}

                        for snippet in snippets:
                            if snippet:  # Skip empty snippets
                                try:
                                    if language == 'latin':
                                        # Analyze as Latin
                                        morpheus_result = morpheus_service._run_morpheus_analysis(snippet, language='latin')
                                        if morpheus_result:
                                            _, analysis = morpheus_service._parse_morpheus_output(morpheus_result, language='latin')
                                            formatted_morphology = morpheus_service._format_morphological_analysis(analysis, language='latin')
                                            if formatted_morphology:
                                                formatted_data[snippet] = formatted_morphology
                                    else:
                                        # Analyze as Greek
                                        result = morpheus_service.analyze_greek_form(snippet)
                                        if result['success']:
                                            formatted_morphology = result.get('formatted_morphology', '')
                                            if formatted_morphology:
                                                formatted_data[snippet] = formatted_morphology
                                            
                                except Exception as e:
                                    logger.warning(f"Failed to analyze snippet '{snippet}' with Morpheus: {e}")
                        
                        # Create morpheus_data structure with formatted strings
                        if formatted_data:
                            morpheus_data = {
                                'formatted': formatted_data
                            }
                            
                    except Exception as e:
                        logger.warning(f"Failed to generate Morpheus data: {e}")
                
                # Process each record
                for record in queryset:
                    modified = False
                    
                    if action == 'add':
                        # For add action, we need to add annotations to the record
                        # Pass snippets and morpheus_data if available
                        modified = self._add_annotations_to_record(record, tag, model_name, user, snippets, morpheus_data=morpheus_data, language=language, snippet_lang_mode=snippet_lang_mode)
                    elif action == 'remove':
                        modified = self._remove_annotations_from_record(record, tag, model_name)
                    
                    if modified:
                        records_modified += 1
                
                # Update batch log with final count
                batch_log.records_modified = records_modified
                batch_log.save()
            
            logger.info(f"Batch tag operation completed: {action} tag {tag_code} to {records_modified} {model_name} records")
            
            return {
                'success': True,
                'result': {
                    'records_found': queryset.count(),
                    'records_modified': records_modified,
                    'tag_code': tag_code,
                    'action': action,
                    'batch_log_id': batch_log.id
                }
            }
            
        except Exception as e:
            logger.error(f"Batch tag execution failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def tokenize_text(self, text: str) -> List[str]:
        """Tokenize text for batch tagging"""
        if not text:
            return []
        
        # Split by common delimiters and clean up
        tokens = re.split(r'[,\s;]+', text)
        tokens = [token.strip() for token in tokens if token.strip()]
        
        # Remove duplicates while preserving order
        seen = set()
        unique_tokens = []
        for token in tokens:
            if token not in seen:
                seen.add(token)
                unique_tokens.append(token)
        
        return unique_tokens
    
    def get_batch_tag_history(self, limit: int = 50) -> List[BatchTagLog]:
        """Get batch tagging history"""
        return BatchTagLog.objects.all().order_by('-timestamp')[:limit]
    
    def re_execute_batch_tag(self, batch_log_id: int, user=None) -> Dict[str, Any]:
        """Re-execute a previous batch tagging operation"""
        try:
            batch_log = BatchTagLog.objects.get(id=batch_log_id)
            
            # Parse search criteria from details
            import ast
            try:
                details = batch_log.details or ""
                if "Search criteria:" in details:
                    search_criteria_str = details.split("Search criteria:")[1].strip()
                    search_criteria = ast.literal_eval(search_criteria_str)
                else:
                    search_criteria = {}
            except:
                search_criteria = {}
            
            # Execute the batch operation
            result = self.execute_batch_tag(
                model_name='ps',  # Default to PS since we don't store model_name
                search_criteria=search_criteria,
                tag_code=batch_log.tag_name,
                action=batch_log.action,
                user=user
            )
            
            if result['success']:
                # Log the re-execution
                BatchTagCommandLog.objects.create(
                    command_type=batch_log.action,
                    tag_codes=[batch_log.tag_name] if batch_log.tag_name else [],
                    tag_names=[batch_log.tag_name] if batch_log.tag_name else [],
                    snippets=[batch_log.snippet] if batch_log.snippet else [],
                    total_ps_processed=result.get('result', {}).get('records_modified', 0),
                    total_tags_added=result.get('result', {}).get('records_modified', 0) if batch_log.action == 'add' else 0,
                    total_tags_removed=result.get('result', {}).get('records_modified', 0) if batch_log.action == 'remove' else 0,
                    details=f"Re-execution of batch log {batch_log_id}",
                    user=user
                )
            
            return result
            
        except BatchTagLog.DoesNotExist:
            return {
                'success': False,
                'error': f'Batch tag log with ID {batch_log_id} not found'
            }
        except Exception as e:
            logger.error(f"Re-execute batch tag failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _build_search_query(self, model, search_criteria: Dict[str, Any]):
        """Build Django query based on search criteria"""
        queryset = model.objects.all()
        
        # Handle name search
        if 'name' in search_criteria and search_criteria['name']:
            name_query = Q()
            for name in search_criteria['name']:
                name_query = name_query | Q(name__icontains=name)
            queryset = queryset.filter(name_query)
        
        # Handle snippets search - this is the key fix!
        if 'snippets' in search_criteria and search_criteria['snippets']:
            snippet_query = Q()
            for snippet in search_criteria['snippets']:
                if model == PS:
                    snippet_query = snippet_query | Q(content_text__icontains=snippet)
                elif model == QU:
                    snippet_query = snippet_query | Q(answer__icontains=snippet)
            queryset = queryset.filter(snippet_query)
        
        # Handle text field searches based on model - always use content_text for PS
        if model == PS:
            text_fields = ['content_text']  # Only use content_text, not content_text
        elif model == QU:
            text_fields = ['answer']
        else:
            text_fields = []
            
        for field in text_fields:
            if field in search_criteria and search_criteria[field]:
                queryset = queryset.filter(**{f'{field}__icontains': search_criteria[field]})
        
        # Handle ID range
        if 'id_min' in search_criteria and search_criteria['id_min']:
            queryset = queryset.filter(id__gte=search_criteria['id_min'])
        
        if 'id_max' in search_criteria and search_criteria['id_max']:
            queryset = queryset.filter(id__lte=search_criteria['id_max'])
        
        return queryset
    
    def _build_text_filter_query(self, model, text_filters: List[str]):
        """Build Django Q query based on language filters (PS.lang)"""
        if not text_filters:
            return model.objects.none()
        
        # Interpret filters as language labels (lowercased)
        lang_query = Q()
        normalized = [tf.lower() for tf in text_filters]
        for lang in normalized:
            lang_query = lang_query | Q(lang__iexact=lang)
        
        return model.objects.filter(lang_query)
    
    def _get_annotation_model(self, model_name: str):
        """Get the appropriate annotation model for the given model name"""
        # All annotations now use the unified model
        return UnifiedAnnotation
    
    def _get_existing_annotations_bulk(self, records, tag, model_name):
        """Get all existing annotations for multiple records in one query to avoid N+1"""
        annotation_model = self._get_annotation_model(model_name)
        record_ids = [record.id for record in records]
        
        # Build query for unified annotation system (generic source fields)
        source_type = 'ps' if model_name == 'ps' else 'qu'
        annotations = annotation_model.objects.filter(
            source_type=source_type,
            source_id__in=record_ids,
            target_type='tag',
            target_id=tag.id
        )
        
        # Group by record_id and position for quick lookup
        annotation_map = {}
        for ann in annotations:
            record_id = ann.source_id
                
            key = (record_id, ann.start_offset, ann.end_offset)
            if key not in annotation_map:
                annotation_map[key] = []
            annotation_map[key].append(ann)
        
        return annotation_map
    
    def _get_annotation_context(self, text: str, start_offset: int, end_offset: int, context_length: int = 50) -> tuple:
        """Get context around an annotation position"""
        if not text or start_offset < 0 or end_offset > len(text):
            return "", "", False, False
        
        # Get context before
        context_start = max(0, start_offset - context_length)
        context_before = text[context_start:start_offset]
        is_before_truncated = context_start > 0
        
        # Get context after
        context_end = min(len(text), end_offset + context_length)
        context_after = text[end_offset:context_end]
        is_after_truncated = context_end < len(text)
        
        return context_before, context_after, is_before_truncated, is_after_truncated
    
    def _add_annotations_to_record_optimized(self, record, tag_or_tags, model_name: str, user=None, snippets=None, return_counts=False, annotation_type='Manual', case_sensitive: bool = False, morpheus_data: Dict = None, language: str = None):
        """
        Optimized version that processes morphological analysis per snippet batch.
        Creates annotations without morphological data first, then updates them in batches.
        """
        annotation_model = self._get_annotation_model(model_name)
        
        if model_name == 'ps':
            text_field = 'content_text'
        elif model_name == 'qu':
            text_field = 'answer'
        else:
            return False if not return_counts else (0, 0)
        
        text = getattr(record, text_field) or ''
        if not text:
            return False if not return_counts else (0, 0)
        
        # Handle both single tag and multiple tags
        if isinstance(tag_or_tags, list):
            tags = tag_or_tags
        else:
            tags = [tag_or_tags]
        
        total_annotations_created = 0
        total_skipped_positions = 0
        
        for tag in tags:
            annotations_created = 0
            skipped_positions = 0
            existing_ranges = []
            
            # Get existing annotations for this tag to avoid duplicates
            existing_annotations = annotation_model.objects.filter(
                source_type='ps' if model_name == 'ps' else 'qu',
                source_id=record.id,
                target_type='tag',
                target_id=tag.id
            ).values('start_offset', 'end_offset')
            
            for start_pos, end_pos in existing_annotations:
                existing_ranges.append((start_pos, end_pos))
            
            for snippet in snippets:
                if not snippet or not snippet.strip():
                    continue
                
                snippet_text = snippet.strip()
                if case_sensitive:
                    start_pos = text.find(snippet_text)
                else:
                    start_pos = text.lower().find(snippet_text.lower())
                
                if start_pos == -1:
                    continue
                
                end_pos = start_pos + len(snippet_text)
                
                # Check for duplicates
                if (start_pos, end_pos) in existing_ranges:
                    skipped_positions += 1
                    continue
                
                # Create annotation without morphological data first
                annotation = annotation_model.objects.create(
                    source_type='ps' if model_name == 'ps' else 'qu',
                    source_id=record.id,
                    source_name=record.name,
                    target_type='tag',
                    target_id=tag.id,
                    target_name=tag.name,
                    start_offset=start_pos,
                    end_offset=end_pos,
                    snippet=snippet_text,
                    annotation_type=annotation_type,
                    created_by=user,
                    language=language,  # Add language field
                    # Morphological fields will be updated later in batch
                    parsing_options=None,
                    overriding_parse=None,
                    morphological_analysis=None
                )
                annotations_created += 1
                existing_ranges.append((start_pos, end_pos))
            
            total_annotations_created += annotations_created
            total_skipped_positions += skipped_positions
        
        return (total_annotations_created, total_skipped_positions) if return_counts else total_annotations_created > 0

    def _update_morphological_data_batch(self, annotations, morpheus_data: Dict = None, language: str = None):
        """
        Update morphological analysis and ambi_lemma fields for a batch of annotations.
        This is much more efficient than processing each annotation individually.
        """
        if not morpheus_data or not annotations:
            return
        
        from core.services.morpheus_service import MorpheusService
        morpheus_service = MorpheusService()
        
        # Group annotations by snippet for batch processing
        snippet_groups = {}
        for annotation in annotations:
            snippet = annotation.snippet
            if snippet not in snippet_groups:
                snippet_groups[snippet] = []
            snippet_groups[snippet].append(annotation)
        
        # Process each unique snippet once
        for snippet_text, snippet_annotations in snippet_groups.items():
            # Get formatted morphology for this snippet
            # This contains: "lemma POS: morphology | lemma POS: morphology | ..."
            formatted = morpheus_data.get('formatted', {})
            if snippet_text in formatted:
                ambiguity_text = formatted[snippet_text]
            else:
                ambiguity_text = None
            
            # Update all annotations for this snippet
            for annotation in snippet_annotations:
                annotation.language = language  # Set language
                annotation.parsing_options = ambiguity_text  # Store full morphological analysis
                annotation.overriding_parse = None  # Not used anymore
                annotation.morphological_analysis = ambiguity_text  # Store full morphological analysis

        # Bulk update all annotations
        annotation_model = annotations[0].__class__
        annotation_model.objects.bulk_update(
            annotations,
            ['language', 'parsing_options', 'overriding_parse', 'morphological_analysis'],  # Include language
            batch_size=1000
        )

    def _add_annotations_to_record(self, record, tag_or_tags, model_name: str, user=None, snippets=None, return_counts=False, annotation_type='Manual', case_sensitive: bool = False, morpheus_data: Dict = None, language: str = None, snippet_lang_mode: str = 'auto'):
        """
        Add annotations to a record for the new annotation system.
        
        Args:
            record: The record to annotate
            tag_or_tags: Single Tag object or list of Tag objects
            model_name: Model name ('ps' or 'qu')
            user: User creating the annotations
            snippets: List of text snippets to search for
            return_counts: If True, return (added_count, skipped_count); if False, return boolean
            annotation_type: Type of annotation ('Auto', 'Semi-Auto', 'Manual')
            case_sensitive: Whether to perform case-sensitive search
            morpheus_data: Dict containing Morpheus analysis data with keys:
                - 'formatted': Dict mapping forms to formatted morphology strings 
                  (format: "lemma POS: morphology | lemma POS: morphology | ...")
            
        Returns:
            Boolean success or tuple of (added_count, skipped_count) depending on return_counts
        """
        annotation_model = self._get_annotation_model(model_name)
        
        if model_name == 'ps':
            text_field = 'content_text'
        elif model_name == 'qu':
            text_field = 'answer'
        else:
            return False if not return_counts else (0, 0)
        
        text = getattr(record, text_field) or ''
        if not text:
            return False if not return_counts else (0, 0)
        
        # Handle both single tag and multiple tags
        if isinstance(tag_or_tags, list):
            tags = tag_or_tags
        else:
            tags = [tag_or_tags]
        
        total_annotations_created = 0
        total_skipped_positions = 0
        
        # Pre-fetch all existing annotations for this record and all tags in one query (avoid N+1)
        source_type = 'ps' if model_name == 'ps' else 'qu'
        existing_annotations = annotation_model.objects.filter(
            source_type=source_type,
            source_id=record.id,
            target_type='tag',
            target_id__in=[tag.id for tag in tags]
        ).values_list('target_id', 'start_offset', 'end_offset')
        
        # Build a set of existing positions for fast lookup
        existing_positions = set()
        for tag_id, start, end in existing_annotations:
            existing_positions.add((tag_id, start, end))
        
        # Pre-compute morpheus data for all unique snippets (avoid repeated analysis)
        snippet_morphology_cache = {}
        if morpheus_data:
            snippet_morphology_cache = morpheus_data.get('formatted', {})
        
        for tag in tags:
            annotations_created = 0
            skipped_positions = 0
            
            # If snippets are provided, use them; otherwise, use the tag name
            search_terms = snippets if snippets else [tag.name]
            
            for snippet in search_terms:
                # Get morphology for this snippet once (not per annotation)
                if snippet not in snippet_morphology_cache and morpheus_data is None:
                    # Only analyze if not already in cache and morpheus_data wasn't provided
                    try:
                        from core.services.morpheus_service import MorpheusService
                        morpheus_service = MorpheusService()
                        # Determine language and use appropriate analysis method
                        if any(char in snippet for char in 'aeiouAEIOU') and len(snippet) > 2:
                            # Simple heuristic: if it looks like Latin, try Latin analysis
                            form_result = morpheus_service.analyze_latin_lemma(snippet)
                            if not form_result['success']:
                                # Fallback to Greek analysis
                                form_result = morpheus_service.analyze_greek_form(snippet)
                        else:
                            form_result = morpheus_service.analyze_greek_form(snippet)
                        
                        if form_result['success']:
                            # Use the pre-formatted morphology string
                            if form_result.get('formatted_morphology'):
                                snippet_morphology_cache[snippet] = form_result['formatted_morphology']
                    except Exception as e:
                        logger.warning(f"Failed to analyze snippet '{snippet}' with Morpheus: {e}")
                
                # Find all occurrences of the snippet in the text
                snippet_positions = self._find_whole_word_positions(text, snippet, case_sensitive)
                
                for start_pos, end_pos in snippet_positions:
                    # Check if annotation already exists for this position using the pre-fetched set
                    # Check for exact match first
                    if (tag.id, start_pos, end_pos) in existing_positions:
                        skipped_positions += 1
                        continue
                    
                    # Check for overlapping annotations (more expensive, but only if exact match fails)
                    overlaps = False
                    for existing_tag_id, existing_start, existing_end in existing_positions:
                        if existing_tag_id == tag.id:
                            # Two ranges overlap if: start1 < end2 AND start2 < end1
                            if start_pos < existing_end and end_pos > existing_start:
                                overlaps = True
                                break
                    
                    if overlaps:
                        logger.debug(f"Skipping annotation for tag '{tag.id}' at position {start_pos}-{end_pos} in record {record.name} - overlapping annotation exists")
                        skipped_positions += 1
                        continue

                    # Get morphology from cache (already computed per snippet, not per annotation)
                    snippet_text = text[start_pos:end_pos]
                    ambiguity_text = snippet_morphology_cache.get(snippet)  # Use search term, not matched text

                    # Determine language for this snippet based on mode
                    if snippet_lang_mode == 'auto':
                        # Auto-detect language for this specific snippet
                        from core.models import UnifiedAnnotation
                        snippet_language = UnifiedAnnotation.detect_snippet_language(snippet_text)
                    else:
                        # Use the language determined for the batch (greek/latin)
                        snippet_language = language

                    # Create new annotation using UnifiedAnnotation model
                    annotation_model.objects.create(
                        source_type='ps' if model_name == 'ps' else 'qu',
                        source_id=record.id,
                        source_name=record.name,
                        target_type='tag',
                        target_id=tag.id,
                        target_name=tag.name,
                        start_offset=start_pos,
                        end_offset=end_pos,
                        snippet=snippet_text,
                        annotation_type=annotation_type,
                        created_by=user,
                        snippet_lang=snippet_language,  # Use determined language
                        # Morpheus disambiguation fields (populated from Morpheus analysis)
                        parsing_options=self._extract_unique_lemmas_from_formatted_morphology(ambiguity_text) if ambiguity_text else None,  # Extract only lemmas
                        overriding_parse=None,  # Not used anymore, will be deleted
                        morphological_analysis=ambiguity_text  # Store full morphological analysis
                    )
                    annotations_created += 1
                    logger.debug(f"Created annotation for tag '{tag.id}' at position {start_pos}-{end_pos} in record {record.name}")
            
            total_annotations_created += annotations_created
            total_skipped_positions += skipped_positions
            
            if skipped_positions > 0:
                logger.info(f"Skipped {skipped_positions} duplicate annotations for tag '{tag.id}' in record {record.name}")
        
        if return_counts:
            return total_annotations_created, total_skipped_positions
        else:
            return total_annotations_created > 0
    
    def _add_annotations_to_record_with_tracking(self, record, tag_or_tags, model_name: str, user=None, snippets=None, return_counts=False, annotation_type='Manual', case_sensitive: bool = False, morpheus_data: Dict = None, language: str = None, snippet_lang_mode: str = 'auto'):
        """
        Add annotations to a record and return the created annotations for undo tracking.
        
        Args:
            record: The record to annotate
            tag_or_tags: Single Tag object or list of Tag objects
            model_name: Model name ('ps' or 'qu')
            user: User creating the annotations
            snippets: List of text snippets to search for
            return_counts: If True, return (added_count, skipped_count, created_annotations); if False, return boolean
            annotation_type: Type of annotation ('Auto', 'Semi-Auto', 'Manual')
            case_sensitive: Whether to perform case-sensitive search
            morpheus_data: Dict containing Morpheus analysis data with keys:
                - 'disambiguation': Dict mapping forms to possible lemmas
                - 'analysis': Dict mapping forms to morphological analysis
            
        Returns:
            Boolean success or tuple of (added_count, skipped_count, created_annotations) depending on return_counts
        """
        annotation_model = self._get_annotation_model(model_name)
        
        if model_name == 'ps':
            text_field = 'content_text'
        elif model_name == 'qu':
            text_field = 'answer'
        else:
            return False if not return_counts else (0, 0, [])
        
        text = getattr(record, text_field) or ''
        if not text:
            return False if not return_counts else (0, 0, [])
        
        # Handle both single tag and multiple tags
        if isinstance(tag_or_tags, list):
            tags = tag_or_tags
        else:
            tags = [tag_or_tags]
        
        total_annotations_created = 0
        total_skipped_positions = 0
        created_annotations = []
        
        for tag in tags:
            annotations_created = 0
            skipped_positions = 0

            # Preload existing ranges for this record+tag to avoid N+1 existence checks
            existing_ranges = list(
                annotation_model.objects.filter(
                    source_type='ps' if model_name == 'ps' else 'qu',
                    source_id=record.id,
                    target_type='tag',
                    target_id=tag.id,
                ).values_list('start_offset', 'end_offset')
            )

            def overlaps_existing(start_pos: int, end_pos: int) -> bool:
                for s, e in existing_ranges:
                    # Skip if any value is None
                    if s is None or e is None:
                        continue
                    # Overlap if start1 < end2 and end1 > start2
                    if start_pos < e and end_pos > s:
                        return True
                return False

            # Pre-compute morpheus data for all unique snippets (avoid repeated analysis)
            snippet_morphology_cache = {}
            if morpheus_data:
                snippet_morphology_cache = morpheus_data.get('formatted', {})
            
            # If snippets are provided, use them; otherwise, use the tag name
            search_terms = snippets if snippets else [tag.name]

            for snippet in search_terms:
                # Get morphology for this snippet once (not per annotation)
                if snippet not in snippet_morphology_cache and morpheus_data is None:
                    # Only analyze if not already in cache and morpheus_data wasn't provided
                    try:
                        from core.services.morpheus_service import MorpheusService
                        morpheus_service = MorpheusService()
                        # Determine language and use appropriate analysis method
                        if any(char in snippet for char in 'aeiouAEIOU') and len(snippet) > 2:
                            # Simple heuristic: if it looks like Latin, try Latin analysis
                            form_result = morpheus_service.analyze_latin_lemma(snippet)
                            if not form_result['success']:
                                # Fallback to Greek analysis
                                form_result = morpheus_service.analyze_greek_form(snippet)
                        else:
                            form_result = morpheus_service.analyze_greek_form(snippet)
                        
                        if form_result['success']:
                            # Use the pre-formatted morphology string
                            if form_result.get('formatted_morphology'):
                                snippet_morphology_cache[snippet] = form_result['formatted_morphology']
                    except Exception as e:
                        logger.warning(f"Failed to analyze snippet '{snippet}' with Morpheus: {e}")
                
                # Find all occurrences of the snippet in the text
                snippet_positions = self._find_whole_word_positions(text, snippet, case_sensitive)

                for start_pos, end_pos in snippet_positions:
                    # Fast in-Python overlap check using preloaded ranges
                    if overlaps_existing(start_pos, end_pos):
                        skipped_positions += 1
                        continue

                    # Get morphology from cache (already computed per snippet, not per annotation)
                    snippet_text = text[start_pos:end_pos]
                    ambiguity_text = snippet_morphology_cache.get(snippet)  # Use search term, not matched text

                    # Determine language for this snippet based on mode
                    if snippet_lang_mode == 'auto':
                        # Auto-detect language for this specific snippet
                        from core.models import UnifiedAnnotation
                        snippet_language = UnifiedAnnotation.detect_snippet_language(snippet_text)
                    else:
                        # Use the language determined for the batch (greek/latin)
                        snippet_language = language

                    # Create new annotation using UnifiedAnnotation model
                    annotation = annotation_model.objects.create(
                        source_type='ps' if model_name == 'ps' else 'qu',
                        source_id=record.id,
                        source_name=record.name,
                        target_type='tag',
                        target_id=tag.id,
                        target_name=tag.name,
                        start_offset=start_pos,
                        end_offset=end_pos,
                        snippet=snippet_text,
                        annotation_type=annotation_type,
                        created_by=user,
                        snippet_lang=snippet_language,  # Use determined language
                        # Morpheus disambiguation fields (populated from Morpheus analysis)
                        parsing_options=self._extract_unique_lemmas_from_formatted_morphology(ambiguity_text) if ambiguity_text else None,  # Extract only lemmas
                        overriding_parse=None,  # Not used anymore, will be deleted
                        morphological_analysis=ambiguity_text  # Store full morphological analysis
                    )
                    created_annotations.append(annotation)
                    annotations_created += 1
                    # Update in-memory ranges to prevent duplicates within same record
                    existing_ranges.append((start_pos, end_pos))
            
            total_annotations_created += annotations_created
            total_skipped_positions += skipped_positions
            
            if skipped_positions > 0:
                logger.info(f"Skipped {skipped_positions} duplicate annotations for tag '{tag.id}' in record {record.name}")
        
        if return_counts:
            return total_annotations_created, total_skipped_positions, created_annotations
        else:
            return total_annotations_created > 0
    
    
    def _preview_annotations_for_record_multiple_tags(self, record, tags, snippets, model_name='ps'):
        """Preview annotations for a record for multiple tags and return (would_add_count, would_skip_count)"""
        annotation_model = self._get_annotation_model(model_name)
        
        if model_name == 'ps':
            text_field = 'content_text'
        elif model_name == 'qu':
            text_field = 'answer'
        else:
            return 0, 0
        
        text = getattr(record, text_field) or ''
        if not text:
            return 0, 0
        
        total_would_add = 0
        total_would_skip = 0
        
        for tag in tags:
            would_add = 0
            would_skip = 0
            
            # If snippets are provided, use them; otherwise, use the tag name
            search_terms = snippets if snippets else [tag.name]
            
            for snippet in search_terms:
                # Find all occurrences of the snippet in the text
                snippet_positions = self._find_whole_word_positions(text, snippet)
                
                for start_pos, end_pos in snippet_positions:
                    # Check if annotation already exists for this position
                    existing = annotation_model.objects.filter(
                        source_type='ps' if model_name == 'ps' else 'qu',
                        source_id=record.id,
                        start_offset=start_pos,
                        end_offset=end_pos,
                        target_type='tag',
                        target_id=tag.id
                    ).first()
                    
                    if existing:
                        # Would skip this position due to existing annotation
                        would_skip += 1
                        continue
                    
                    # Would add annotation here
                    would_add += 1
            
            total_would_add += would_add
            total_would_skip += would_skip
        
        return total_would_add, total_would_skip
    
    def _remove_annotations_from_record(self, record, tag_or_tags, model_name: str, user=None, snippets=None, return_counts=False) -> bool:
        """Remove annotations from a record for the new annotation system"""
        annotation_model = self._get_annotation_model(model_name)
        
        # Handle both single tag and multiple tags
        if isinstance(tag_or_tags, list):
            tags = tag_or_tags
        else:
            tags = [tag_or_tags]
        
        total_annotations_removed = 0
        total_skipped_positions = 0
        
        for tag in tags:
            # Build query for unified annotation system
            query_filters = {
                'source_type': 'ps' if model_name == 'ps' else 'qu',
                'source_id': record.id,
                'target_type': 'tag',
                'target_id': tag.id
            }
            
            # If snippets are provided, filter by position
            if snippets:
                # Find all occurrences of snippets and remove only those annotations
                text = getattr(record, 'content_text' if model_name == 'ps' else 'answer') or ''
                for snippet in snippets:
                    snippet_positions = self._find_whole_word_positions(text, snippet)
                    for start_pos, end_pos in snippet_positions:
                        position_query = query_filters.copy()
                        position_query.update({
                            'start_offset': start_pos,
                            'end_offset': end_pos
                        })
                        deleted_count = annotation_model.objects.filter(**position_query).delete()[0]
                        total_annotations_removed += deleted_count
            else:
                # Remove all annotations for this tag and record
                deleted_count = annotation_model.objects.filter(**query_filters).delete()[0]
                total_annotations_removed += deleted_count
        
        if return_counts:
            return total_annotations_removed, total_skipped_positions
        else:
            return total_annotations_removed > 0
    
    def _add_annotation_to_specific_position(self, record, tag: Tag, start_pos: int, end_pos: int, user=None, model_name='ps') -> bool:
        """Add annotation to a specific position in the text"""
        annotation_model = self._get_annotation_model(model_name)
        
        # Build query for unified annotation system
        query_filters = {
            'source_type': 'ps' if model_name == 'ps' else 'qu',
            'source_id': record.id,
            'start_offset': start_pos,
            'end_offset': end_pos,
            'target_type': 'tag',
            'target_id': tag.id
        }
        
        # Check if annotation already exists for this position
        existing = annotation_model.objects.filter(**query_filters).first()
        
        if existing:
            logger.debug(f"Skipping annotation for tag '{tag.id}' at position {start_pos}-{end_pos} in record {record.name} - annotation already exists")
            return False  # Annotation already exists
        
        # Create new annotation with unified system
        annotation_data = {
            'source_type': 'ps' if model_name == 'ps' else 'qu',
            'source_id': record.id,
            'source_name': record.name,
            'start_offset': start_pos,
            'end_offset': end_pos,
            'target_type': 'tag',
            'target_id': tag.id,
            'target_name': tag.name,
            'annotation_type': 'tag',
            'created_by': user
        }
            
        annotation_model.objects.create(**annotation_data)
        
        logger.debug(f"Created annotation for tag '{tag.id}' at position {start_pos}-{end_pos} in record {record.name}")
        return True
    
    def _remove_annotation_from_specific_position(self, record, tag: Tag, start_pos: int, end_pos: int, model_name='ps') -> bool:
        """Remove annotation from a specific position in the text"""
        annotation_model = self._get_annotation_model(model_name)
        
        # Build query for unified annotation system
        query_filters = {
            'source_type': 'ps' if model_name == 'ps' else 'qu',
            'source_id': record.id,
            'start_offset': start_pos,
            'end_offset': end_pos,
            'target_type': 'tag',
            'target_id': tag.id
        }
        
        deleted_count = annotation_model.objects.filter(**query_filters).delete()[0]
        
        return deleted_count > 0
    
    def _is_snippet_already_annotated(self, record, tag: Tag, start_pos: int, end_pos: int, model_name='ps') -> bool:
        """Check if a specific snippet is already annotated with the given tag at the specific position"""
        annotation_model = self._get_annotation_model(model_name)
        
        # Build query for unified annotation system
        query_filters = {
            'source_type': 'ps' if model_name == 'ps' else 'qu',
            'source_id': record.id,
            'start_offset': start_pos,
            'end_offset': end_pos,
            'target_type': 'tag',
            'target_id': tag.id
        }
        
        return annotation_model.objects.filter(**query_filters).exists()
    
    def _get_annotation_text_at_position(self, record, tag: Tag, start_pos: int, end_pos: int, model_name='ps') -> str:
        """Get the text that is currently annotated with the given tag at the specified position"""
        annotation_model = self._get_annotation_model(model_name)
        
        # Build query for unified annotation system
        query_filters = {
            'start_offset': start_pos,
            'end_offset': end_pos,
            'target_type': 'tag',
            'target_id': tag.id
        }
        
        if model_name == 'ps':
            query_filters['source_type'] = 'ps'
            query_filters['source_id'] = record.id
        elif model_name == 'qu':
            query_filters['source_type'] = 'qu'
            query_filters['source_id'] = record.id
        
        annotation = annotation_model.objects.filter(**query_filters).first()
        
        if annotation:
            # Get the text from the record's content_text or answer field
            if model_name == 'ps':
                text_field = 'content_text'
            else:
                text_field = 'answer'
            text = getattr(record, text_field) or ''
            return text[start_pos:end_pos]
        
        return ''
    
    def _count_records_with_tag(self, queryset, tag_code: str, model_name: str) -> int:
        """Count records that have the specified tag using UnifiedAnnotation."""
        try:
            tag = Tag.objects.get(id=tag_code)
        except Tag.DoesNotExist:
            return 0

        if model_name == 'ps':
            source_type = 'ps'
        elif model_name == 'qu':
            source_type = 'qu'
        else:
            return 0

        record_ids = list(queryset.values_list('id', flat=True))
        if not record_ids:
            return 0

        return UnifiedAnnotation.objects.filter(
            source_type=source_type,
            source_id__in=record_ids,
            target_type='tag',
            target_id=tag.id
        ).values('source_id').distinct().count()
    
    def _count_records_without_tag(self, queryset, tag_code: str, model_name: str) -> int:
        """Count records that don't have the specified tag using UnifiedAnnotation."""
        total = queryset.count()
        if total == 0:
            return 0

        try:
            tag = Tag.objects.get(id=tag_code)
        except Tag.DoesNotExist:
            return total

        if model_name == 'ps':
            source_type = 'ps'
        elif model_name == 'qu':
            source_type = 'qu'
        else:
            return total

        record_ids = list(queryset.values_list('id', flat=True))
        if not record_ids:
            return 0

        with_tag_count = UnifiedAnnotation.objects.filter(
            source_type=source_type,
            source_id__in=record_ids,
            target_type='tag',
            target_id=tag.id
        ).values('source_id').distinct().count()

        return max(total - with_tag_count, 0)
    
    def _is_whole_word_match(self, text: str, start_pos: int, end_pos: int, snippet: str) -> bool:
        """Check if the match is a whole word (not part of a larger word)"""
        # Get the character before and after the match
        char_before = text[start_pos - 1] if start_pos > 0 else ' '
        char_after = text[end_pos] if end_pos < len(text) else ' '
        
        # Check if the characters before and after are word boundaries
        # For Greek text, we need to be more careful about word boundaries
        word_boundary_pattern = r'[^\w\u0370-\u03FF\u1F00-\u1FFF]'  # Non-word chars and non-Greek
        
        is_word_start = start_pos == 0 or re.match(word_boundary_pattern, char_before)
        is_word_end = end_pos == len(text) or re.match(word_boundary_pattern, char_after)
        
        return is_word_start and is_word_end
    
    def _find_whole_word_positions(self, text: str, snippet: str, case_sensitive: bool = False) -> list:
        """Find whole-word positions using Unicode-aware boundary checks (incl. Greek).

        Strategy:
        - Find all substring occurrences (case-sensitive/insensitive as requested)
        - For each occurrence, verify boundaries with _is_whole_word_match which uses Greek ranges
        """
        positions = []
        if not text or not snippet:
            return positions

        flags = 0 if case_sensitive else re.IGNORECASE
        # Raw substring search without word boundaries
        for match in re.finditer(re.escape(snippet), text, flags):
            start_pos, end_pos = match.start(), match.end()
            if self._is_whole_word_match(text, start_pos, end_pos, snippet):
                positions.append((start_pos, end_pos))
        return positions
    
    def get_annotation_statistics(self, record) -> Dict[str, Any]:
        """Get statistics about annotations for a record"""
        # Determine the source type based on the record type
        if hasattr(record, 'content_text'):  # PS record
            source_type = 'ps'
        elif hasattr(record, 'answer'):  # QU record
            source_type = 'qu'
        else:
            return {'total_annotations': 0, 'annotations_by_type': {}}
            
        annotations = UnifiedAnnotation.objects.filter(
            source_type=source_type,
            source_id=record.id
        )
        
        stats = {
            'total_annotations': annotations.count(),
            'unique_tags': annotations.values('target_id').distinct().count(),
            'tag_breakdown': {}
        }
        
        # Get breakdown by tag
        for annotation in annotations:
            tag_name = annotation.target_name
            if tag_name not in stats['tag_breakdown']:
                stats['tag_breakdown'][tag_name] = 0
            stats['tag_breakdown'][tag_name] += 1
        
        return stats
    
    def get_batch_tag_statistics(self) -> Dict[str, Any]:
        """Get statistics about batch tag operations"""
        try:
            # Get recent batch tag logs
            recent_logs = BatchTagLog.objects.all().order_by('-timestamp')[:100]
            
            if not recent_logs:
                return {
                    'success': True,
                    'statistics': {
                        'total_operations': 0,
                        'add_operations': 0,
                        'remove_operations': 0,
                        'skip_operations': 0,
                        'most_used_tags': [],
                        'recent_activity': []
                    }
                }
            
            # Count operations by type
            add_count = sum(1 for log in recent_logs if log.action == 'add')
            remove_count = sum(1 for log in recent_logs if log.action == 'remove')
            skip_count = sum(1 for log in recent_logs if log.action == 'skip')
            
            # Get most used tags
            tag_counts = {}
            for log in recent_logs:
                if log.tag_name:
                    tag_counts[log.tag_name] = tag_counts.get(log.tag_name, 0) + 1
            
            most_used_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            
            # Get recent activity
            recent_activity = []
            for log in recent_logs[:10]:
                recent_activity.append({
                    'timestamp': log.timestamp.isoformat(),
                    'action': log.action,
                    'tag_name': log.tag_name,
                    'user': log.user.username if log.user else 'Unknown'
                })
            
            return {
                'success': True,
                'statistics': {
                    'total_operations': len(recent_logs),
                    'add_operations': add_count,
                    'remove_operations': remove_count,
                    'skip_operations': skip_count,
                    'most_used_tags': most_used_tags,
                    'recent_activity': recent_activity
                }
            }
            
        except Exception as e:
            logger.error(f"Batch tag statistics generation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def create_batch_log(self, command_log: BatchTagCommandLog, operation_data: Dict[str, Any], user=None) -> BatchTagLog:
        """Create a batch log entry for a completed batch operation"""
        try:
            batch_log = BatchTagLog.objects.create(
                user=user,
                operation_type=command_log.operation_type,
                tag_codes=operation_data.get('tag_codes', []),
                tag_names=operation_data.get('tag_names', []),
                snippets=operation_data.get('snippets', []),
                text_filters=operation_data.get('text_filters', []),
                total_ps_processed=operation_data.get('total_ps_processed', 0),
                total_tags_added=operation_data.get('total_tags_added', 0),
                total_tags_removed=operation_data.get('total_tags_removed', 0),
                total_skipped=operation_data.get('total_skipped', 0),
                execution_time_ms=operation_data.get('execution_time_ms'),
                details=operation_data.get('details', '')
            )
            logger.info(f"Created batch log {batch_log.id} for command {command_log.id}")
            return batch_log
        except Exception as e:
            logger.error(f"Failed to create batch log: {str(e)}")
            raise
    
    def undo_operation(self, undo_log_id: int, user=None) -> Dict[str, Any]:
        """Undo a batch operation"""
        try:
            undo_log = BatchTagLog.objects.get(id=undo_log_id)
            
            if not undo_log.can_undo():
                return {
                    'success': False,
                    'error': 'Operation cannot be undone (already undone or invalid)'
                }
            
            # Log the undo attempt
            logger.info(f"Attempting to undo operation {undo_log.id} of type {undo_log.operation_type}")
            
            with transaction.atomic():
                # Perform the undo operation based on the original operation type
                if undo_log.operation_type == 'add':
                    result = self._undo_add_operation(undo_log, user)
                elif undo_log.operation_type == 'remove':
                    result = self._undo_remove_operation(undo_log, user)
                else:
                    return {
                        'success': False,
                        'error': f'Unknown operation type: {undo_log.operation_type}'
                    }
                
                if result['success']:
                    # Mark as undone
                    undo_log.is_undone = True
                    undo_log.undone_at = timezone.now()
                    undo_log.undone_by = user
                    undo_log.save()
                    
                    logger.info(f"Successfully undone operation {undo_log.id}")
                else:
                    logger.error(f"Undo operation failed for {undo_log.id}: {result.get('error', 'Unknown error')}")
                
                return result
                
        except BatchTagLog.DoesNotExist:
            logger.error(f"Undo log with ID {undo_log_id} not found")
            return {
                'success': False,
                'error': f'Undo log with ID {undo_log_id} not found'
            }
        except Exception as e:
            logger.error(f"Undo operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _undo_add_operation(self, undo_log: BatchTagLog, user=None) -> Dict[str, Any]:
        """Undo an add operation by removing the annotations that were added"""
        try:
            undo_data = undo_log.undo_data
            annotations_removed = 0
            
            # Debug: Log the undo data structure
            logger.info(f"Undo data structure: {undo_data}")
            logger.info(f"Annotations to remove: {undo_data.get('annotations_added', [])}")
            
            # Get the annotation model
            annotation_model = self._get_annotation_model('ps')  # Default to PS
            
            # Remove annotations based on undo data
            logger.info(f"Attempting to remove {len(undo_data.get('annotations_added', []))} annotations")
            for annotation_data in undo_data.get('annotations_added', []):
                try:
                    # Find and remove the annotation
                    annotation = annotation_model.objects.get(
                        id=annotation_data['annotation_id']
                    )
                    logger.info(f"Removing annotation {annotation.id} for snippet: {annotation.snippet}")
                    annotation.delete()
                    annotations_removed += 1
                except annotation_model.DoesNotExist:
                    # Annotation already removed or doesn't exist
                    logger.warning(f"Annotation {annotation_data['annotation_id']} not found, may have been already removed")
                    continue
            
            # Log the undo operation
            tag_name = ''
            if undo_log.original_command_log and hasattr(undo_log.original_command_log, 'tag_names') and undo_log.original_command_log.tag_names:
                tag_name = undo_log.original_command_log.tag_names[0]
            elif undo_data.get('tag_names'):
                tag_name = undo_data['tag_names'][0]
            
            BatchTagLog.objects.create(
                user=user,
                action='undo_add',
                tag_name=tag_name,
                snippet=f"Undid add operation for {annotations_removed} annotations",
                ps_name=f"Undo of command {undo_log.original_command_log.id if undo_log.original_command_log else 'N/A'}",
                details=f"Undid add operation: removed {annotations_removed} annotations"
            )
            
            # Clear all relevant caches to ensure changes are visible
            from django.core.cache import cache
            cache.delete('tag_hierarchy_v1')
            cache.delete('tag_ps_relationships')
            # Clear any tag-specific relationship caches
            try:
                cache.delete_pattern('tag_ps_relationships_*')
                cache.delete_pattern('tag_hierarchy_*')
            except:
                pass  # delete_pattern might not be available in all cache backends
            
            return {
                'success': True,
                'message': f'Successfully undone add operation: removed {annotations_removed} annotations'
            }
            
        except Exception as e:
            logger.error(f"Undo add operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _undo_remove_operation(self, undo_log: BatchTagLog, user=None) -> Dict[str, Any]:
        """Undo a remove operation by re-adding the annotations that were removed"""
        try:
            undo_data = undo_log.undo_data
            annotations_restored = 0
            
            # Get the annotation model
            annotation_model = self._get_annotation_model('ps')  # Default to PS
            
            # Restore annotations based on undo data
            for annotation_data in undo_data.get('annotations_removed', []):
                try:
                    # Re-create the annotation
                    annotation_model.objects.create(
                        source_type=annotation_data.get('source_type'),
                        source_id=annotation_data.get('source_id'),
                        start_offset=annotation_data['start_offset'],
                        end_offset=annotation_data['end_offset'],
                        target_id=annotation_data['target_id'],
                        target_type='tag',
                        annotation_type=annotation_data.get('annotation_type', 'Manual'),
                        created_by=user
                    )
                    annotations_restored += 1
                except Exception as e:
                    logger.warning(f"Failed to restore annotation: {str(e)}")
                    continue
            
            # Log the undo operation
            tag_name = ''
            if undo_log.original_command_log and hasattr(undo_log.original_command_log, 'tag_names') and undo_log.original_command_log.tag_names:
                tag_name = undo_log.original_command_log.tag_names[0]
            elif undo_data.get('tag_names'):
                tag_name = undo_data['tag_names'][0]
            
            BatchTagLog.objects.create(
                user=user,
                action='undo_remove',
                tag_name=tag_name,
                snippet=f"Undid remove operation for {annotations_restored} annotations",
                ps_name=f"Undo of command {undo_log.original_command_log.id if undo_log.original_command_log else 'N/A'}",
                details=f"Undid remove operation: restored {annotations_restored} annotations"
            )
            
            # Clear all relevant caches to ensure changes are visible
            from django.core.cache import cache
            cache.delete('tag_hierarchy_v1')
            cache.delete('tag_ps_relationships')
            # Clear any tag-specific relationship caches
            try:
                cache.delete_pattern('tag_ps_relationships_*')
                cache.delete_pattern('tag_hierarchy_*')
            except:
                pass  # delete_pattern might not be available in all cache backends
            
            return {
                'success': True,
                'message': f'Successfully undone remove operation: restored {annotations_restored} annotations'
            }
            
        except Exception as e:
            logger.error(f"Undo remove operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def redo_operation(self, undo_log_id: int, user=None) -> Dict[str, Any]:
        """Redo a batch operation (restore an undone operation)"""
        try:
            undo_log = BatchTagLog.objects.get(id=undo_log_id)
            
            if not undo_log.is_undone:
                return {
                    'success': False,
                    'error': 'Operation is not undone, cannot redo'
                }
            
            with transaction.atomic():
                # Perform the redo operation based on the original operation type
                if undo_log.operation_type == 'add':
                    result = self._redo_add_operation(undo_log, user)
                elif undo_log.operation_type == 'remove':
                    result = self._redo_remove_operation(undo_log, user)
                else:
                    return {
                        'success': False,
                        'error': f'Unknown operation type: {undo_log.operation_type}'
                    }
                
                if result['success']:
                    # Mark as not undone (restore the operation)
                    undo_log.is_undone = False
                    undo_log.undone_at = None
                    undo_log.undone_by = None
                    undo_log.save()
                    
                    logger.info(f"Successfully redone operation {undo_log.id}")
                
                return result
                
        except BatchTagLog.DoesNotExist:
            return {
                'success': False,
                'error': f'Undo log with ID {undo_log_id} not found'
            }
        except Exception as e:
            logger.error(f"Redo operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _redo_add_operation(self, undo_log: BatchTagLog, user=None) -> Dict[str, Any]:
        """Redo an add operation by re-adding the annotations that were removed during undo"""
        try:
            undo_data = undo_log.undo_data
            annotations_restored = 0
            
            # Get the annotation model
            annotation_model = self._get_annotation_model('ps')  # Default to PS
            
            # Re-add annotations based on undo data
            for annotation_data in undo_data.get('annotations_added', []):
                try:
                    # Re-create the annotation
                    annotation_model.objects.create(
                        source_type=annotation_data.get('source_type'),
                        source_id=annotation_data.get('source_id'),
                        source_name=annotation_data.get('source_name'),
                        target_type='tag',
                        target_id=annotation_data.get('target_id'),
                        target_name=annotation_data.get('target_name'),
                        start_offset=annotation_data['start_offset'],
                        end_offset=annotation_data['end_offset'],
                        snippet=annotation_data.get('snippet', ''),
                        annotation_type=annotation_data.get('annotation_type', 'Manual'),
                        created_by=user
                    )
                    annotations_restored += 1
                except Exception as e:
                    logger.warning(f"Failed to restore annotation: {str(e)}")
                    continue
            
            # Log the redo operation
            BatchTagLog.objects.create(
                user=user,
                action='redo_add',
                tag_name=undo_log.original_command_log.tag_names[0] if undo_log.original_command_log.tag_names else '',
                snippet=f"Redid add operation for {annotations_restored} annotations",
                ps_name=f"Redo of command {undo_log.original_command_log.id}",
                details=f"Redid add operation: restored {annotations_restored} annotations"
            )
            
            return {
                'success': True,
                'message': f'Successfully redone add operation: restored {annotations_restored} annotations'
            }
            
        except Exception as e:
            logger.error(f"Redo add operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _redo_remove_operation(self, undo_log: BatchTagLog, user=None) -> Dict[str, Any]:
        """Redo a remove operation by removing the annotations that were restored during undo"""
        try:
            undo_data = undo_log.undo_data
            annotations_removed = 0
            
            # Get the annotation model
            annotation_model = self._get_annotation_model('ps')  # Default to PS
            
            # Remove annotations based on undo data
            for annotation_data in undo_data.get('annotations_removed', []):
                try:
                    # Find and remove the annotation
                    annotation = annotation_model.objects.filter(
                        source_type=annotation_data.get('source_type'),
                        source_id=annotation_data.get('source_id'),
                        target_type='tag',
                        target_id=annotation_data.get('target_id'),
                        start_offset=annotation_data['start_offset'],
                        end_offset=annotation_data['end_offset']
                    ).first()
                    
                    if annotation:
                        annotation.delete()
                        annotations_removed += 1
                except Exception as e:
                    logger.warning(f"Failed to remove annotation: {str(e)}")
                    continue
            
            # Log the redo operation
            BatchTagLog.objects.create(
                user=user,
                action='redo_remove',
                tag_name=undo_log.original_command_log.tag_names[0] if undo_log.original_command_log.tag_names else '',
                snippet=f"Redid remove operation for {annotations_removed} annotations",
                ps_name=f"Redo of command {undo_log.original_command_log.id}",
                details=f"Redid remove operation: removed {annotations_removed} annotations"
            )
            
            return {
                'success': True,
                'message': f'Successfully redone remove operation: removed {annotations_removed} annotations'
            }
            
        except Exception as e:
            logger.error(f"Redo remove operation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def get_undoable_operations(self, user=None, limit: int = 50) -> List[BatchTagLog]:
        """Get list of operations that can be undone"""
        queryset = BatchTagLog.objects.filter(is_undone=False).order_by('-timestamp')
        
        if user:
            queryset = queryset.filter(user=user)
        
        return queryset[:limit]

    OP_LOCK_KEY = 'batch_tag_operation_lock'
    OP_LOCK_TTL = 60 * 60  # 1 hour

    def rebuild_tag_ps_relationships_for(self, tag_ids: List[int]) -> None:
        """Rebuild cache entries in tag_ps_relationships only for the specified tag IDs."""
        try:
            tag_ids = list({int(tid) for tid in (tag_ids or []) if tid is not None})
            if not tag_ids:
                return
            tag_ps_cache = cache.get('tag_ps_relationships', {}) or {}
            for tag_id in tag_ids:
                ps_ids = list(
                    UnifiedAnnotation.objects.filter(
                        target_type='tag', target_id=tag_id, source_type='ps'
                    ).values_list('source_id', flat=True).distinct()
                )
                # Use string key for consistency with optimized filter
                tag_ps_cache[str(tag_id)] = ps_ids
            # Persist updated mapping (24h TTL similar to optimized filter)
            cache.set('tag_ps_relationships', tag_ps_cache, 86400)
            # Invalidate any per-request unions
            try:
                cache.delete_pattern('tag_ps_relationships_*')
            except Exception:
                pass
        except Exception:
            # Best effort; do not fail the main operation on cache rebuild issues
            pass

    def acquire_operation_lock(self, operation_id: str) -> bool:
        """Acquire a global lock to prevent concurrent batch operations."""
        return cache.add(self.OP_LOCK_KEY, operation_id, timeout=self.OP_LOCK_TTL)

    def release_operation_lock(self, operation_id: str) -> None:
        """Release the global lock if held by this operation."""
        current = cache.get(self.OP_LOCK_KEY)
        if current == operation_id:
            cache.delete(self.OP_LOCK_KEY)

    def _extract_unique_lemmas_from_formatted_morphology(self, formatted_morphology: str) -> str:
        """
        Extract unique lemmas from formatted morphological analysis string.

        Args:
            formatted_morphology: String like "lemma1 POS: morphology | lemma2 POS: morphology | lemma1 POS: morphology"

        Returns:
            Pipe-separated unique lemmas: "lemma1 | lemma2"
        """
        if not formatted_morphology:
            return ""

        # Split by " | " to get individual analyses
        analyses = formatted_morphology.split(" | ")
        unique_lemmas = set()

        for analysis in analyses:
            if analysis.strip():
                # Extract lemma (first word before space)
                lemma = analysis.split()[0].strip() if analysis.split() else ""
                if lemma:
                    unique_lemmas.add(lemma)

        return " | ".join(sorted(unique_lemmas))

    def get_current_locked_operation(self) -> str:
        """Return the operation id holding the lock, if any."""
        return cache.get(self.OP_LOCK_KEY)
