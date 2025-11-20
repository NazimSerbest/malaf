from django.contrib import admin
from django.utils.html import format_html
from django.utils.dateparse import parse_datetime
from datetime import timedelta
from core.models import IndividualTagLog, BatchTagCommandLog, BatchTagLog
import re

class IndividualTagLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'formatted_timestamp', 'action', 'tag_name', 'ps_name', 'snippet_preview')
    readonly_fields = ('timestamp', 'user', 'action', 'tag_name', 'snippet', 'ps_name', 'details')
    search_fields = ('user__username', 'action', 'tag_name', 'ps_name', 'snippet', 'details')
    list_filter = ('action', 'user', 'tag_name', 'timestamp')
    ordering = ('-timestamp',)
    list_per_page = 50
    
    def formatted_timestamp(self, obj):
        """Format timestamp for display"""
        if obj.timestamp:
            return obj.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        return 'N/A'
    formatted_timestamp.short_description = 'Date & Time'
    formatted_timestamp.admin_order_field = 'timestamp'
    
    def snippet_preview(self, obj):
        """Show a truncated version of the snippet"""
        if obj.snippet and len(obj.snippet) > 50:
            return f"{obj.snippet[:50]}..."
        return obj.snippet or 'N/A'
    snippet_preview.short_description = 'Snippet'
    
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


class BatchTagCommandLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'formatted_timestamp', 'command_type', 'tag_names_preview', 'filters_preview', 'results_summary', 're_execute_button')
    readonly_fields = ('timestamp', 'user', 'command_type', 'tag_codes', 'tag_names', 'snippets', 'text_filters', 'total_ps_processed', 'total_tags_added', 'total_tags_removed', 'total_skipped', 'details', 'execution_time_ms')
    search_fields = ('user__username', 'command_type', 'tag_names', 'snippets', 'text_filters', 'details')
    list_filter = ('command_type', 'user', 'timestamp')
    ordering = ('-timestamp',)
    list_per_page = 25
    
    def formatted_timestamp(self, obj):
        """Format timestamp for display"""
        if obj.timestamp:
            return obj.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        return 'N/A'
    formatted_timestamp.short_description = 'Date & Time'
    formatted_timestamp.admin_order_field = 'timestamp'
    
    def tag_names_preview(self, obj):
        """Show a preview of tag names"""
        if not obj.tag_names:
            return "No tags"
        names_str = ', '.join(obj.tag_names[:3])
        if len(obj.tag_names) > 3:
            names_str += f' (+{len(obj.tag_names) - 3} more)'
        return names_str
    tag_names_preview.short_description = 'Tags'
    
    def snippets_preview(self, obj):
        """Show all snippets"""
        if not obj.snippets:
            return "No snippets"
        snippets_str = ", ".join(obj.snippets)
        # Add count for clarity
        return f"{len(obj.snippets)} snippets: {snippets_str}"
    snippets_preview.short_description = 'Snippets'
    
    def filters_preview(self, obj):
        """Show a preview of filters used (snippets or text filters)"""
        filter_parts = []
        
        if obj.text_filters and len(obj.text_filters) > 0:
            # Show more text filters (up to 50) for better visibility
            preview = ', '.join(obj.text_filters[:50])
            if len(obj.text_filters) > 50:
                preview += f'... (+{len(obj.text_filters) - 50} more)'
            filter_parts.append(f"{len(obj.text_filters)} text filters: {preview}")
        
        if obj.snippets and len(obj.snippets) > 0:
            # Show more snippets (up to 5) for better visibility
            preview = ', '.join(obj.snippets[:5])
            if len(obj.snippets) > 5:
                preview += f'... (+{len(obj.snippets) - 5} more)'
            filter_parts.append(f"{len(obj.snippets)} snippets: {preview}")
        
        if filter_parts:
            return ' | '.join(filter_parts)
        else:
            return 'No filters'
    filters_preview.short_description = 'Filters'
    
    def results_summary(self, obj):
        """Show a summary of results"""
        if obj.operation_type == 'add':
            return f"Added: {obj.total_tags_added}, Skipped: {obj.total_skipped}"
        else:
            return f"Removed: {obj.total_tags_removed}, Skipped: {obj.total_skipped}"
    results_summary.short_description = 'Results'
    
    def re_execute_button(self, obj):
        """Show re-execute button"""
        if obj.can_re_execute():
            return format_html(
                '<button onclick="previewReExecute({})" class="button" style="background: #28a745; color: white; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-size: 12px; font-weight: 500; border: 1px solid #1e7e34; display: inline-block; transition: all 0.2s ease; cursor: pointer;" onmouseover="this.style.background=\'#218838\'; this.style.transform=\'translateY(-1px)\';" onmouseout="this.style.background=\'#28a745\'; this.style.transform=\'translateY(0)\';">Preview & Re-execute</button>', 
                obj.id
            )
        else:
            missing_tags = obj.get_missing_tags()
            return format_html(
                '<span style="color: #dc3545; font-size: 12px; background: #f8d7da; padding: 4px 8px; border-radius: 3px; border: 1px solid #f5c6cb;">Cannot re-execute (missing tags: {})</span>', 
                ", ".join(missing_tags)
            )
    re_execute_button.short_description = 'Actions'
    
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('preview-re-execute/<int:command_id>/', self.preview_re_execute_view, name='preview_re_execute'),
            path('preview-with-filters/<int:command_id>/', self.preview_with_filters_view, name='preview_with_filters'),
            path('re-execute/<int:command_id>/', self.re_execute_view, name='re_execute'),
            path('re-execute-with-filters/<int:command_id>/', self.re_execute_with_filters_view, name='re_execute_with_filters'),
        ]
        return custom_urls + urls
    
    def preview_re_execute_view(self, request, command_id):
        """Generate preview of re-execution using standoff annotation system"""
        from django.http import JsonResponse
        from core.models import BatchTagCommandLog, Tag, PS, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        import re
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            preview_data = []
            
            # Use the BatchTagService for annotation operations
            batch_service = BatchTagService()
            
            # Build search criteria from command log
            search_criteria = {}
            
            # Handle snippets if available
            if command_log.snippets:
                search_criteria['snippets'] = command_log.snippets
            
            # Handle text filters if available
            if command_log.text_filters:
                search_criteria['text_filters'] = command_log.text_filters
            
            # Process each tag
            for tag_code in command_log.tag_codes:
                # Use the batch service to preview the operation
                result = batch_service.preview_batch_tag(
                    model_name='ps',
                    search_criteria=search_criteria,
                    tag_code=tag_code,
                    action=command_log.operation_type
                )
                
                if result['success']:
                    preview_data.extend(result.get('preview_data', []))
                else:
                    # Add error entry
                    preview_data.append({
                        'ps_name': 'System',
                        'action': 'skip',
                        'snippet': f'Error for tag {tag_code}',
                        'reason': result.get('error', 'Unknown error')
                    })
            
            # Add note if results were limited
            response_data = {
                'success': True,
                'preview_data': preview_data
            }
            
            if len(preview_data) >= 100:
                response_data['note'] = 'Preview limited to first 100 results for performance'
            
            return JsonResponse(response_data)
            
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    def preview_with_filters_view(self, request, command_id):
        """Generate preview of re-execution with filter configuration"""
        from django.http import JsonResponse
        from core.models import BatchTagCommandLog, Tag, PS, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        import json
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            
            if request.method == 'POST':
                data = json.loads(request.body)
                additional_filters = data.get('additional_filters', [])
                additional_snippets = data.get('additional_snippets', [])
                operation_mode = data.get('operation_mode', 'original')
                
                # Build search criteria based on operation mode
                search_criteria = {}
                
                if operation_mode == 'original':
                    # Use only original filters
                    if command_log.snippets:
                        search_criteria['snippets'] = command_log.snippets
                    if command_log.text_filters:
                        search_criteria['text_filters'] = command_log.text_filters
                elif operation_mode == 'combined':
                    # Combine original and additional filters
                    original_snippets = command_log.snippets or []
                    original_filters = command_log.text_filters or []
                    search_criteria['snippets'] = original_snippets + additional_snippets
                    search_criteria['text_filters'] = original_filters + additional_filters
                elif operation_mode == 'new':
                    # Use only additional filters, but always preserve original snippets
                    # Snippets determine what to annotate, filters determine which PS records to search
                    if command_log.snippets:
                        search_criteria['snippets'] = command_log.snippets
                    if additional_snippets:
                        # Combine original snippets with additional snippets
                        original_snippets = command_log.snippets or []
                        search_criteria['snippets'] = original_snippets + additional_snippets
                    if additional_filters:
                        search_criteria['text_filters'] = additional_filters
                    
                    # Debug logging
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.info(f"Preview New mode - original snippets: {command_log.snippets}")
                    logger.info(f"Preview New mode - additional snippets: {additional_snippets}")
                    logger.info(f"Preview New mode - additional filters: {additional_filters}")
                    logger.info(f"Preview New mode - final search_criteria: {search_criteria}")
                
                # Use the BatchTagService for annotation operations
                batch_service = BatchTagService()
                preview_data = []
                
                # Process each tag
                for tag_code in command_log.tag_codes:
                    # Use the batch service to preview the operation
                    result = batch_service.preview_batch_tag(
                        model_name='ps',
                        search_criteria=search_criteria,
                        tag_code=tag_code,
                        action=command_log.operation_type
                    )
                    
                    if result['success']:
                        preview_data.extend(result.get('preview_data', []))
                    else:
                        # Add error entry
                        preview_data.append({
                            'ps_name': 'System',
                            'action': 'skip',
                            'snippet': f'Error for tag {tag_code}',
                            'reason': result.get('error', 'Unknown error')
                        })
                
                # Add note if results were limited
                response_data = {
                    'success': True,
                    'preview_data': preview_data
                }
                
                if len(preview_data) >= 100:
                    response_data['note'] = 'Preview limited to first 100 results for performance'
                
                return JsonResponse(response_data)
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Only POST method allowed'
                })
                
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    def re_execute_view(self, request, command_id):
        """Handle re-execution of a command"""
        from django.http import JsonResponse
        from core.models import BatchTagCommandLog
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            if command_log.can_re_execute():
                # Re-execute the command
                success, message = self.re_execute_command(request, command_log)
                return JsonResponse({
                    'success': success,
                    'message': message
                })
            else:
                missing_tags = command_log.get_missing_tags()
                return JsonResponse({
                    'success': False,
                    'error': f'Cannot re-execute: missing tags {", ".join(missing_tags)}'
                })
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    def re_execute_with_filters_view(self, request, command_id):
        """Handle re-execution of a command with additional filters"""
        from django.http import JsonResponse
        from core.models import BatchTagCommandLog
        from core.services.batch_tag_service import BatchTagService
        import json
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            
            if request.method == 'POST':
                data = json.loads(request.body)
                additional_filters = data.get('additional_filters', [])
                additional_snippets = data.get('additional_snippets', [])
                operation_mode = data.get('operation_mode', 'original')
                
                # Build search criteria based on operation mode
                search_criteria = {}
                
                if operation_mode == 'original':
                    # Use only original filters
                    if command_log.snippets:
                        search_criteria['snippets'] = command_log.snippets
                    if command_log.text_filters:
                        search_criteria['text_filters'] = command_log.text_filters
                elif operation_mode == 'combined':
                    # Combine original and additional filters
                    original_snippets = command_log.snippets or []
                    original_filters = command_log.text_filters or []
                    search_criteria['snippets'] = original_snippets + additional_snippets
                    search_criteria['text_filters'] = original_filters + additional_filters
                elif operation_mode == 'new':
                    # Use only additional filters, but always preserve original snippets
                    # Snippets determine what to annotate, filters determine which PS records to search
                    if command_log.snippets:
                        search_criteria['snippets'] = command_log.snippets
                    if additional_snippets:
                        # Combine original snippets with additional snippets
                        original_snippets = command_log.snippets or []
                        search_criteria['snippets'] = original_snippets + additional_snippets
                    if additional_filters:
                        search_criteria['text_filters'] = additional_filters
                
                # Use the BatchTagService for annotation operations
                batch_service = BatchTagService()
                
                # Process each tag
                total_updated = 0
                total_annotations_added = 0
                total_skipped = 0
                
                for tag_code in command_log.tag_codes:
                    # Use the batch service to execute the operation
                    result = batch_service.execute_batch_tag(
                        model_name='ps',
                        search_criteria=search_criteria,
                        tag_code=tag_code,
                        action=command_log.operation_type,
                        user=request.user
                    )
                    
                    if result['success']:
                        records_modified = result.get('result', {}).get('records_modified', 0)
                        total_updated += records_modified
                        total_annotations_added += records_modified
                    else:
                        total_skipped += 1
                
                # Create new command log entry for the re-execution with filters
                from core.models import BatchTagCommandLog
                BatchTagCommandLog.objects.create(
                    user=request.user,
                    command_type=command_log.command_type,
                    tag_codes=command_log.tag_codes,
                    tag_names=command_log.tag_names,
                    snippets=search_criteria.get('snippets', []),
                    text_filters=search_criteria.get('text_filters', []),
                    total_ps_processed=total_updated,
                    total_tags_added=total_annotations_added if command_log.operation_type == 'add' else 0,
                    total_tags_removed=total_annotations_added if command_log.operation_type == 'remove' else 0,
                    total_skipped=total_skipped,
                    details=f'Re-execution of command {command_log.id} with additional filters using standoff annotation system',
                    execution_time_ms=0
                )
                
                if total_updated == 0 and total_annotations_added == 0:
                    message = f"Nothing to execute - all {total_skipped} operations were skipped (annotations already exist or no valid matches found)"
                else:
                    message = f"Updated {total_updated} PS records, {'added' if command_log.operation_type == 'add' else 'removed'} {total_annotations_added} annotations, skipped {total_skipped}"
                
                return JsonResponse({
                    'success': True,
                    'message': message
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Only POST method allowed'
                })
                
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    # Helper methods for batch tagging (copied from custom_site_old.py)
    def create_simple_pattern(self, snippet, case_sensitive=True):
        """Create a simple regex pattern for exact matching with case sensitivity option"""
        # Handle Greek polytonic characters - normalize grave and acute accents
        # This maps grave accents to acute accents for matching purposes
        normalized_snippet = snippet
        if not case_sensitive:
            # Normalize Greek accents: grave (ὰ) to acute (ά), etc.
            accent_mapping = {
                'ὰ': 'ά', 'ὲ': 'έ', 'ὴ': 'ή', 'ὶ': 'ί', 'ὸ': 'ό', 'ὺ': 'ύ', 'ὼ': 'ώ',
                'ᾶ': 'ά', 'ῆ': 'ή', 'ῖ': 'ί', 'ῦ': 'ύ', 'ῶ': 'ώ',
                'ᾷ': 'ᾷ', 'ῇ': 'ῇ', 'ῗ': 'ῗ', 'ῧ': 'ῧ', 'ῷ': 'ῷ'
            }
            for grave, acute in accent_mapping.items():
                normalized_snippet = normalized_snippet.replace(grave, acute)
        
        # Escape special regex characters
        escaped = re.escape(normalized_snippet)
        # Add word boundaries
        return r'\b' + escaped + r'\b'
    
    def is_whole_word_match(self, text, start_pos, end_pos, snippet):
        """Check if the match is a whole word"""
        # Check if the match is at word boundaries
        if start_pos > 0 and text[start_pos - 1].isalnum():
            return False
        if end_pos < len(text) and text[end_pos].isalnum():
            return False
        return True
    
    def normalize_text_for_matching(self, text, case_sensitive=True):
        """Normalize text for matching based on case sensitivity setting"""
        if case_sensitive:
            return text
        
        # For case insensitive matching, normalize Greek accents
        normalized_text = text
        accent_mapping = {
            'ὰ': 'ά', 'ὲ': 'έ', 'ὴ': 'ή', 'ὶ': 'ί', 'ὸ': 'ό', 'ὺ': 'ύ', 'ὼ': 'ώ',
            'ᾶ': 'ά', 'ῆ': 'ή', 'ῖ': 'ί', 'ῦ': 'ύ', 'ῶ': 'ώ',
            'ᾷ': 'ᾷ', 'ῇ': 'ῇ', 'ῗ': 'ῗ', 'ῧ': 'ῧ', 'ῷ': 'ῷ'
        }
        for grave, acute in accent_mapping.items():
            normalized_text = normalized_text.replace(grave, acute)
        
        return normalized_text
    
    def check_existing_tags_for_snippet(self, text, snippet, tags, case_sensitive=True):
        """Check for existing tags in a snippet"""
        has_existing = False
        existing_tags = []
        new_tags_to_add = []
        
        # Normalize the snippet for comparison if case insensitive
        normalized_snippet = snippet
        if not case_sensitive:
            normalized_snippet = self.normalize_text_for_matching(snippet, case_sensitive=False)
        
        # Check if there's already a hyperlink for this exact snippet
        # Use case-insensitive search to handle accent variations
        if case_sensitive:
            exact_pattern = r'\[object=([^\]]+)\]' + re.escape(snippet) + r'\[/object\]'
            exact_match = re.search(exact_pattern, text)
        else:
            # For case-insensitive, we need to check all hyperlinks and compare normalized versions
            pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
            matches = re.finditer(pattern, text)
            exact_match = None
            
            for match in matches:
                hyperlink_text = match.group(2)
                normalized_hyperlink_text = self.normalize_text_for_matching(hyperlink_text, case_sensitive=False)
                if normalized_snippet == normalized_hyperlink_text:
                    exact_match = match
                    break
        
        if exact_match:
            has_existing = True
            existing_tags = exact_match.group(1).split('|')
        else:
            # Check if there's a hyperlink that contains this snippet
            pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
            matches = re.finditer(pattern, text)
            
            for match in matches:
                hyperlink_text = match.group(2)
                if case_sensitive:
                    if snippet in hyperlink_text:
                        has_existing = True
                        existing_tags = match.group(1).split('|')
                        break
                else:
                    # For case-insensitive, normalize both for comparison
                    normalized_hyperlink_text = self.normalize_text_for_matching(hyperlink_text, case_sensitive=False)
                    if normalized_snippet in normalized_hyperlink_text:
                        has_existing = True
                        existing_tags = match.group(1).split('|')
                        break
        
        # Determine which tags are new
        existing_tag_codes = set()
        for tag_obj in tags:
            for existing_tag in existing_tags:
                if existing_tag.startswith(f'Tag_{tag_obj.code}_'):
                    existing_tag_codes.add(tag_obj.code)
                    break
        
        new_tags_to_add = [tag for tag in tags if tag.code not in existing_tag_codes]
        
        return has_existing, existing_tags, new_tags_to_add
    
    def find_best_hyperlink_for_snippet(self, text, snippet, tags, case_sensitive=True):
        """Find the best hyperlink for a snippet"""
        # Check for exact match first
        if case_sensitive:
            exact_pattern = r'\[object=([^\]]+)\]' + re.escape(snippet) + r'\[/object\]'
            exact_match = re.search(exact_pattern, text)
        else:
            # For case-insensitive, check all hyperlinks
            pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
            matches = re.finditer(pattern, text)
            exact_match = None
            
            for match in matches:
                hyperlink_text = match.group(2)
                normalized_hyperlink_text = self.normalize_text_for_matching(hyperlink_text, case_sensitive=False)
                normalized_snippet = self.normalize_text_for_matching(snippet, case_sensitive=False)
                if normalized_snippet == normalized_hyperlink_text:
                    exact_match = match
                    break
        
        if exact_match:
            return {
                'type': 'exact_match',
                'hyperlink': exact_match.group(0),
                'existing_tags': exact_match.group(1).split('|'),
                'hyperlink_text': snippet
            }
        
        # Check for containing hyperlink
        pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
        matches = re.finditer(pattern, text)
        
        for match in matches:
            hyperlink_text = match.group(2)
            if case_sensitive:
                if snippet in hyperlink_text:
                    return {
                        'type': 'containing_hyperlink',
                        'hyperlink': match.group(0),
                        'existing_tags': match.group(1).split('|'),
                        'hyperlink_text': hyperlink_text
                    }
            else:
                # For case-insensitive, normalize both for comparison
                normalized_hyperlink_text = self.normalize_text_for_matching(hyperlink_text, case_sensitive=False)
                normalized_snippet = self.normalize_text_for_matching(snippet, case_sensitive=False)
                if normalized_snippet in normalized_hyperlink_text:
                    return {
                        'type': 'containing_hyperlink',
                        'hyperlink': match.group(0),
                        'existing_tags': match.group(1).split('|'),
                        'hyperlink_text': hyperlink_text
                    }
        
        return None
    
    def get_next_tag_instance(self, existing_objects, tag_code):
        """Get the next instance number for a tag"""
        max_instance = 0
        for obj in existing_objects:
            if obj.startswith(f'Tag_{tag_code}_'):
                try:
                    instance = int(obj.split('_')[-1])
                    max_instance = max(max_instance, instance)
                except (ValueError, IndexError):
                    continue
        return max_instance + 1
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('preview-re-execute/<int:command_id>/', self.preview_re_execute_view, name='preview_re_execute'),
            path('preview-with-filters/<int:command_id>/', self.preview_with_filters_view, name='preview_with_filters'),
            path('re-execute/<int:command_id>/', self.re_execute_view, name='re_execute'),
            path('re-execute-with-filters/<int:command_id>/', self.re_execute_with_filters_view, name='re_execute_with_filters'),
        ]
        return custom_urls + urls
    
    def preview_re_execute_view(self, request, command_id):
        """Generate preview of re-execution"""
        from django.http import JsonResponse
        from core.models import PS, Tag
        import re
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            if not command_log.can_re_execute():
                missing_tags = command_log.get_missing_tags()
                return JsonResponse({
                    'success': False,
                    'error': f'Cannot re-execute: missing tags {", ".join(missing_tags)}'
                })
            
            # Generate preview data
            preview_data = []
            
            if command_log.operation_type == 'add':
                # Generate preview for add command
                tags = Tag.objects.filter(code__in=command_log.tag_codes)
                
                # Process all PS records for complete preview
                for ps in PS.objects.all():
                    if not ps.content_text:
                        continue
                    
                    text = ps.content_text
                    
                    for snippet in command_log.snippets:
                        # Create simple pattern for exact matching (re-execution uses case insensitive by default)
                        pattern_str = self.create_simple_pattern(snippet, case_sensitive=False)
                        pattern = re.compile(pattern_str, re.IGNORECASE)
                        normalized_text = self.normalize_text_for_matching(text, case_sensitive=False)
                        matches = pattern.finditer(normalized_text)
                        
                        for match in matches:
                            matched_text = match.group(0)
                            start_pos = match.start()
                            end_pos = match.end()
                            
                            # Additional check to ensure it's a whole word match
                            if not self.is_whole_word_match(text, start_pos, end_pos, snippet):
                                preview_data.append({
                                    'ps_name': ps.name,
                                    'action': 'skip',
                                    'snippet': matched_text,
                                    'reason': 'Partial word match (not a whole word)'
                                })
                                continue
                            
                            # Check for existing tags and filter out duplicates
                            has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                                text, matched_text, tags
                            )
                            
                            # Show skipped operations in preview
                            if not new_tags_to_add:
                                preview_data.append({
                                    'ps_name': ps.name,
                                    'action': 'skip',
                                    'snippet': matched_text,
                                    'reason': 'All tags already exist'
                                })
                                continue
                            
                            # Additional check: if there's already a hyperlink for this exact snippet, skip it
                            exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                            if re.search(exact_hyperlink_pattern, text):
                                preview_data.append({
                                    'ps_name': ps.name,
                                    'action': 'skip',
                                    'snippet': matched_text,
                                    'reason': 'Hyperlink already exists for this snippet'
                                })
                                continue
                            
                            if has_existing:
                                # Add new tags to existing hyperlink
                                hyperlink_info, _ = self.find_best_hyperlink_for_snippet(text, matched_text, new_tags_to_add, case_sensitive=False)
                                
                                if hyperlink_info and hyperlink_info['type'] in ['exact_match', 'containing_hyperlink']:
                                    existing_hyperlink = hyperlink_info['hyperlink']
                                    existing_tags = hyperlink_info['existing_tags']
                                
                                # Add only the new tags with proper enumeration
                                new_objects = existing_tags.copy()
                                for tag in new_tags_to_add:
                                    next_instance = self.get_next_tag_instance(new_objects, tag.code)
                                    new_objects.append(f'Tag_{tag.code}_{next_instance}')
                                new_objects_str = '|'.join(new_objects)
                                
                                if hyperlink_info['type'] == 'exact_match':
                                    new_hyperlink = f'[object={new_objects_str}]{matched_text}[/object]'
                                else:
                                    new_hyperlink = f'[object={new_objects_str}]{hyperlink_info["hyperlink_text"]}[/object]'
                                
                                preview_data.append({
                                    'ps_name': ps.name,
                                    'action': 'add',
                                    'snippet': matched_text,
                                    'existing_hyperlink': existing_hyperlink,
                                    'new_hyperlink': new_hyperlink
                                })
                            else:
                                # Create new hyperlink with only the new tags
                                object_list = [f'Tag_{tag.code}_1' for tag in new_tags_to_add]
                                objects_str = '|'.join(object_list)
                                new_hyperlink = f'[object={objects_str}]{matched_text}[/object]'
                                
                                preview_data.append({
                                    'ps_name': ps.name,
                                    'action': 'add',
                                    'snippet': matched_text,
                                    'new_hyperlink': new_hyperlink
                                })
            
            elif command_log.operation_type == 'remove':
                # Generate preview for remove command
                tags = Tag.objects.filter(code__in=command_log.tag_codes)
                
                for ps in PS.objects.all():
                    if not ps.content_text:
                        continue
                    
                    text = ps.content_text
                    
                    # Find all hyperlinks containing any of the tags
                    pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
                    matches = re.finditer(pattern, text)
                    
                    for match in matches:
                        objects_str = match.group(1)
                        hyperlink_text = match.group(2)
                        
                        # Check if this hyperlink contains any of the tags to remove
                        tags_to_remove = []
                        for tag in tags:
                            tag_pattern = f'Tag_{tag.code}_1'
                            if tag_pattern in objects_str:
                                tags_to_remove.append(tag)
                        
                        if tags_to_remove:
                            # Remove these tags from the objects list
                            objects_list = objects_str.split('|')
                            for tag in tags_to_remove:
                                tag_pattern = f'Tag_{tag.code}_1'
                                objects_list = [obj for obj in objects_list if obj != tag_pattern]
                            
                            if len(objects_list) > 0:
                                # Update the hyperlink with remaining tags
                                new_objects_str = '|'.join(objects_list)
                                new_hyperlink = f'[object={new_objects_str}]{hyperlink_text}[/object]'
                            else:
                                # Remove the entire hyperlink if no tags remain
                                new_hyperlink = hyperlink_text
                            
                            preview_data.append({
                                'ps_name': ps.name,
                                'action': 'remove',
                                'snippet': hyperlink_text,
                                'existing_hyperlink': match.group(0),
                                'new_hyperlink': new_hyperlink
                            })
            
            # Add note if results were limited
            response_data = {
                'success': True,
                'preview_data': preview_data
            }
            
            if len(preview_data) >= 100:
                response_data['note'] = 'Preview limited to first 100 results for performance'
            
            return JsonResponse(response_data)
            
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    def re_execute_view(self, request, command_id):
        """Re-execute a command"""
        from django.http import JsonResponse
        from django.views.decorators.csrf import csrf_exempt
        from django.utils.decorators import method_decorator
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'error': 'Invalid request method'})
        
        try:
            command_log = BatchTagCommandLog.objects.get(id=command_id)
            if not command_log.can_re_execute():
                missing_tags = command_log.get_missing_tags()
                return JsonResponse({
                    'success': False,
                    'error': f'Cannot re-execute: missing tags {", ".join(missing_tags)}'
                })
            
            # Re-execute the command
            success, message = self.re_execute_command(request, command_log)
            
            return JsonResponse({
                'success': success,
                'message': message
            })
            
        except BatchTagCommandLog.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Command not found'
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    def changelist_view(self, request, extra_context=None):
        """Handle re-execute requests"""
        re_execute_id = request.GET.get('re_execute')
        if re_execute_id:
            try:
                command_log = BatchTagCommandLog.objects.get(id=re_execute_id)
                if command_log.can_re_execute():
                    # Re-execute the command
                    success, message = self.re_execute_command(request, command_log)
                    if success:
                        self.message_user(request, f"Command re-executed successfully: {message}")
                    else:
                        self.message_user(request, f"Failed to re-execute command: {message}", level='ERROR')
                else:
                    missing_tags = command_log.get_missing_tags()
                    self.message_user(request, f"Cannot re-execute: missing tags {', '.join(missing_tags)}", level='ERROR')
            except BatchTagCommandLog.DoesNotExist:
                self.message_user(request, "Command not found", level='ERROR')
        
        return super().changelist_view(request, extra_context)
    
    def re_execute_command(self, request, command_log):
        """Re-execute a batch tagging command"""
        from core.models import PS, Tag
        import re
        import time
        
        start_time = time.time()
        
        try:
            # Get tag objects
            tags = Tag.objects.filter(code__in=command_log.tag_codes)
            if tags.count() != len(command_log.tag_codes):
                return False, "Some tags no longer exist"
            
            # Execute the command based on type
            if command_log.operation_type == 'add':
                return self.re_execute_add_command(request, command_log, tags)
            elif command_log.operation_type == 'remove':
                return self.re_execute_remove_command(request, command_log, tags)
            else:
                return False, "Unknown command type"
                
        except Exception as e:
            return False, str(e)
    
    def re_execute_add_command(self, request, command_log, tags):
        """Re-execute an add command using standoff annotation system"""
        from core.models import PS, BatchTagLog, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        import re
        import time
        
        start_time = time.time()
        updated_count = 0
        total_annotations_added = 0
        total_skipped = 0
        
        # Use the BatchTagService for annotation operations
        batch_service = BatchTagService()
        
        # Build search criteria from command log
        search_criteria = {}
        
        # Handle snippets if available
        if command_log.snippets:
            search_criteria['snippets'] = command_log.snippets
        
        # Handle text filters if available
        if command_log.text_filters:
            search_criteria['text_filters'] = command_log.text_filters
        
        # Process each tag
        for tag in tags:
            # Use the batch service to execute the operation
            result = batch_service.execute_batch_tag(
                model_name='ps',
                search_criteria=search_criteria,
                tag_code=tag.code,
                action='add',
                user=request.user
            )
            
            if result['success']:
                records_modified = result.get('result', {}).get('records_modified', 0)
                updated_count += records_modified
                total_annotations_added += records_modified
            else:
                # Note: Individual error logging removed to avoid repetitive entries
                # Batch-level information is logged in BatchTagCommandLog
                total_skipped += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='add',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            text_filters=command_log.text_filters,
            total_ps_processed=updated_count,
            total_tags_added=total_annotations_added,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id} using standoff annotation system',
            execution_time_ms=execution_time
        )
        
        if updated_count == 0 and total_annotations_added == 0:
            return True, f"Nothing to execute - all {total_skipped} operations were skipped (annotations already exist or no valid matches found)"
        else:
            return True, f"Updated {updated_count} PS records, added {total_annotations_added} annotations, skipped {total_skipped}"
    
    def re_execute_remove_command(self, request, command_log, tags):
        """Re-execute a remove command using standoff annotation system"""
        from core.models import PS, BatchTagLog, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        import re
        import time
        
        start_time = time.time()
        updated_count = 0
        total_annotations_removed = 0
        total_skipped = 0
        
        # Use the BatchTagService for annotation operations
        batch_service = BatchTagService()
        
        # Build search criteria from command log
        search_criteria = {}
        
        # Handle snippets if available
        if command_log.snippets:
            search_criteria['snippets'] = command_log.snippets
        
        # Handle text filters if available
        if command_log.text_filters:
            search_criteria['text_filters'] = command_log.text_filters
        
        # Process each tag
        for tag in tags:
            # Use the batch service to execute the operation
            result = batch_service.execute_batch_tag(
                model_name='ps',
                search_criteria=search_criteria,
                tag_code=tag.code,
                action='remove',
                user=request.user
            )
            
            if result['success']:
                records_modified = result.get('result', {}).get('records_modified', 0)
                updated_count += records_modified
                total_annotations_removed += records_modified
            else:
                # Note: Individual error logging removed to avoid repetitive entries
                # Batch-level information is logged in BatchTagCommandLog
                total_skipped += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='remove',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            text_filters=command_log.text_filters,
            total_ps_processed=updated_count,
            total_tags_removed=total_annotations_removed,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id} using standoff annotation system',
            execution_time_ms=execution_time
        )
        
        if updated_count == 0 and total_annotations_removed == 0:
            return True, f"Nothing to execute - all {total_skipped} operations were skipped (annotations not found or no valid matches)"
        else:
            return True, f"Updated {updated_count} PS records, removed {total_annotations_removed} annotations, skipped {total_skipped}"
    
class BatchTagLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'formatted_timestamp', 'operation_type', 'tag_names_display', 'snippets_display', 'total_ps_processed', 'execution_time_display')
    readonly_fields = ('timestamp', 'user', 'operation_type', 'tag_codes', 'tag_names', 'snippets', 'text_filters', 'total_ps_processed', 'total_tags_added', 'total_tags_removed', 'total_skipped', 'execution_time_ms', 'details')
    search_fields = ('user__username', 'operation_type', 'tag_names', 'details')
    list_filter = ('operation_type', 'user', 'timestamp')
    ordering = ('-timestamp',)
    list_per_page = 25
    
    class Media:
        js = ('admin/js/undo_operations.js',)
    
    def formatted_timestamp(self, obj):
        """Format timestamp for display"""
        if obj.timestamp:
            return obj.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        return 'N/A'
    formatted_timestamp.short_description = 'Date & Time'
    formatted_timestamp.admin_order_field = 'timestamp'

    def _format_iso_or_str(self, value):
        """Helper to format ISO string or return as-is."""
        try:
            if isinstance(value, str):
                dt = parse_datetime(value)
                if dt:
                    return dt.strftime('%Y-%m-%d %H:%M:%S')
                return value
            return value
        except Exception:
            return value or 'N/A'

    def start_time_display(self, obj):
        """Show operation start time (from undo_data if present; otherwise derive)."""
        try:
            ud = obj.undo_data or {}
            start_val = ud.get('start_time') or ud.get('start_time_iso')
            if start_val:
                return self._format_iso_or_str(start_val)
            # Derive from command log when possible: end - execution_time_ms
            if obj.original_command_log and obj.original_command_log.timestamp:
                end_dt = obj.original_command_log.timestamp
                exec_ms = getattr(obj.original_command_log, 'execution_time_ms', None)
                if isinstance(exec_ms, int) and exec_ms >= 0:
                    start_dt = end_dt - timedelta(milliseconds=exec_ms)
                    return start_dt.strftime('%Y-%m-%d %H:%M:%S')
                return end_dt.strftime('%Y-%m-%d %H:%M:%S')
            return 'N/A'
        except Exception:
            return 'N/A'
    start_time_display.short_description = 'Start Time'
    start_time_display.admin_order_field = 'timestamp'

    def end_time_display(self, obj):
        """Show operation end time (from undo_data if present; else command log timestamp)."""
        try:
            ud = obj.undo_data or {}
            end_val = ud.get('end_time') or ud.get('end_time_iso')
            if end_val:
                return self._format_iso_or_str(end_val)
            if obj.original_command_log and obj.original_command_log.timestamp:
                return obj.original_command_log.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            return self.formatted_timestamp(obj)
        except Exception:
            return 'N/A'
    end_time_display.short_description = 'End Time'
    end_time_display.admin_order_field = 'timestamp'
    
    def tag_names_display(self, obj):
        """Display tag names used in the operation"""
        try:
            if obj.tag_names and len(obj.tag_names) > 0:
                # Limit display to first 3 tags to avoid cluttering
                display_tags = obj.tag_names[:3]
                if len(obj.tag_names) > 3:
                    display_tags.append(f'... (+{len(obj.tag_names) - 3} more)')
                return ', '.join(display_tags)
            return 'No tags'
        except:
            return 'Error'
    tag_names_display.short_description = 'Tag Names'
    
    def snippets_display(self, obj):
        """Display snippets used in the operation"""
        try:
            if obj.snippets and len(obj.snippets) > 0:
                # Show all snippets on separate lines
                from django.utils.html import format_html
                return format_html('<br>'.join(obj.snippets))
            return 'No snippets'
        except:
            return 'Error'
    snippets_display.short_description = 'Snippets'
    
    def text_filters_display(self, obj):
        """Display text filters used in the operation"""
        try:
            text_filters = obj.text_filters or []
            
            if text_filters:
                # Limit display to first 3 filters
                display_filters = text_filters[:3]
                if len(text_filters) > 3:
                    display_filters.append(f'... (+{len(text_filters) - 3} more)')
                filter_text = ', '.join(display_filters)
                return filter_text
            return 'N/A'
        except:
            return 'N/A'
    text_filters_display.short_description = 'Text Filters'

    def execution_time_display(self, obj):
        """Display execution time"""
        try:
            if obj.execution_time_ms and obj.execution_time_ms > 0:
                return f"{obj.execution_time_ms}ms"
            return 'Not recorded'
        except Exception:
            return 'Error'
    execution_time_display.short_description = 'Execution Time'
    
    def undo_data_summary(self, obj):
        """Display a human-readable summary of the undo data"""
        try:
            undo_data = obj.undo_data or {}
            
            summary_parts = []
            
            # Operation summary
            operation_summary = undo_data.get('operation_summary', '')
            if operation_summary:
                summary_parts.append(f"<strong>Operation:</strong> {operation_summary}")
            
            # Tag details
            tag_names = undo_data.get('tag_names', [])
            tag_codes = undo_data.get('tag_codes', [])
            if tag_names:
                summary_parts.append(f"<strong>Tags:</strong> {', '.join(tag_names)}")
                if tag_codes and tag_codes != tag_names:
                    summary_parts.append(f"<strong>Tag Codes:</strong> {', '.join(tag_codes)}")
            
            # Filter details
            text_filters = undo_data.get('text_filters', [])
            selected_snippets = undo_data.get('selected_snippets', [])
            
            if text_filters:
                summary_parts.append(f"<strong>PS Text Filters:</strong> {', '.join(text_filters)}")
            
            if selected_snippets:
                # Limit snippets display to avoid cluttering
                display_snippets = selected_snippets[:5]
                if len(selected_snippets) > 5:
                    display_snippets.append(f'... (+{len(selected_snippets) - 5} more)')
                summary_parts.append(f"<strong>Selected Snippets:</strong> {', '.join(display_snippets)}")
            
            # Operation type (Auto vs Semi)
            operation_type = undo_data.get('operation_type', '')
            if operation_type:
                summary_parts.append(f"<strong>Operation Type:</strong> {operation_type}")
            
            
            # Annotation count
            annotations_count = undo_data.get('annotations_count', 0)
            if annotations_count:
                summary_parts.append(f"<strong>Total Annotations:</strong> {annotations_count}")
            
            # Annotations added/removed details
            annotations_added = undo_data.get('annotations_added', [])
            annotations_removed = undo_data.get('annotations_removed', [])
            
            if annotations_added:
                summary_parts.append(f"<strong>Annotations Added:</strong> {len(annotations_added)}")
            
            if annotations_removed:
                summary_parts.append(f"<strong>Annotations Removed:</strong> {len(annotations_removed)}")
            
            if summary_parts:
                return format_html('<br>'.join(summary_parts))
            else:
                return 'No detailed information available'
                
        except Exception as e:
            return f'Error displaying summary: {str(e)}'
    undo_data_summary.short_description = 'Operation Details'
    
    def undo_status(self, obj):
        """Show undo status"""
        if obj.is_undone:
            return format_html(
                '<span style="color: #6c757d; background: #f8f9fa; padding: 4px 8px; border-radius: 3px; border: 1px solid #dee2e6;">Undone</span>'
            )
        else:
            return format_html(
                '<span style="color: #28a745; background: #d4edda; padding: 4px 8px; border-radius: 3px; border: 1px solid #c3e6cb;">Available</span>'
            )
    undo_status.short_description = 'Status'
    
    def undo_button(self, obj):
        """Show undo/redo button"""
        if obj.can_undo():
            return format_html(
                '<button onclick="undoOperation({})" class="button" style="background: #dc3545; color: white; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-size: 12px; font-weight: 500; border: 1px solid #c82333; display: inline-block; transition: all 0.2s ease; cursor: pointer;" onmouseover="this.style.background=\'#c82333\'; this.style.transform=\'translateY(-1px)\';" onmouseout="this.style.background=\'#dc3545\'; this.style.transform=\'translateY(0)\';">Undo</button>', 
                obj.id
            )
        elif obj.is_undone:
            return format_html(
                '<button onclick="redoOperation({})" class="button" style="background: #28a745; color: white; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-size: 12px; font-weight: 500; border: 1px solid #1e7e34; display: inline-block; transition: all 0.2s ease; cursor: pointer;" onmouseover="this.style.background=\'#1e7e34\'; this.style.transform=\'translateY(-1px)\';" onmouseout="this.style.background=\'#28a745\'; this.style.transform=\'translateY(0)\';">Redo</button><br><small style="color: #6c757d;">(Cancelled)</small>', 
                obj.id
            )
        else:
            return format_html(
                '<span style="color: #6c757d; font-size: 12px;">Cannot undo</span>'
            )
    undo_button.short_description = 'Actions'
    
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


# Custom Admin Site with Import/Export functionality
