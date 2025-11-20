from django.contrib import admin
from django.utils.html import format_html, format_html_join, escape
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db import models
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect, render
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.urls import path
from django import forms
from core.models import PS, Tag, QU, UnifiedAnnotation
# from core.views import tag_options_view, create_tag_view
from ..tag.admin import TagAdmin
from ..qu.admin import QUAdmin
from django.core.paginator import Paginator
from django.contrib.admin.views.main import ChangeList
import json
import logging
import unicodedata
import tempfile
import subprocess
from django.conf import settings
from django.core.cache import cache
import re
import csv
import sys
from ..base import AdminDynPaginationMixin

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)


class PSAdmin(AdminDynPaginationMixin, admin.ModelAdmin):
    list_display = ('name_display', 'date', 'annotated_text_preview')
    list_filter = ('author', 'title', 'source', 'lang', 'date')
    show_full_result_count = False

    def get_list_display(self, request):
        # Hide date column only on the main PS changelist page (/admin/core/ps/)
        try:
            path = (request.path or '').rstrip('/')
        except Exception:
            path = ''
        if path.endswith('/admin/core/ps'):
            return ('name_display', 'annotated_text_preview')
        return super().get_list_display(request)
    search_fields = ('name', 'author', 'title', 'content_text', 'source', 'date')
    list_per_page = 25
    list_select_related = ('author', 'title', 'source')
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv']
    actions_on_top = True
    # ordering = ('author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number')  # Replaced by get_ordering method
    
    # Use custom change list template
    change_list_template = 'admin/core/ps/change_list.html'
    
    def get_ordering(self, request):
        """Override to use string sorting for index compatibility"""
        return [
            'author', 
            'title', 
            'passage_level1_number', 
            'passage_level2_number', 
            'passage_level3_number'
        ]
    
    class Media:
        css = {
            'all': ('admin/css/ps_admin.css', 'admin/css/ps_hover_preview.css',)
        }
        js = ('admin/js/ps_hover_preview.js',)
    
    # Make the tagged text column wider
    list_display_links = ('name_display',)
    list_editable = ()
    
    def get_queryset(self, request):
        """Apply custom filters from the filter panel"""
        
        queryset = super().get_queryset(request).defer('content_text')
        
        # Apply custom filters
        name_filters = request.GET.getlist('name_filter')  # Get all name_filter values
        content_text_filter = request.GET.get('content_text_filter')
        
        if name_filters:
            # Create OR query for multiple name filters
            name_query = Q()
            for name_filter in name_filters:
                name_query = name_query | Q(author__icontains=name_filter) | Q(title__icontains=name_filter)
            queryset = queryset.filter(name_query)
        
        if content_text_filter:
            queryset = queryset.filter(content_text__icontains=content_text_filter)
        
        return queryset
    
    def changelist_view(self, request, extra_context=None):
        """Redirect empty main list to hxfilter-with-tags to avoid heavy load."""
        if not request.GET:
            return redirect('/admin/core/ps/hxfilter-with-tags/?_list_per_page=25')
        extra_context = extra_context or {}
        return super().changelist_view(request, extra_context=extra_context)
    
    def filter_ps(self, request):
        """HTMX view for filtering PS records"""
        from django.shortcuts import render, redirect
        from django.urls import reverse
        from django.contrib.admin.views.main import ChangeList
        
        # Get filter parameters
        name_filter = request.GET.get('name_filter', '')
        content_text_filter = request.GET.get('content_text_filter', '')
        
        # Apply filters to queryset
        queryset = self.get_queryset(request)
        
        # Create changelist with filtered queryset
        changelist = ChangeList(
            request, self.model, self.list_display,
            self.list_display_links, self.list_filter,
            self.date_hierarchy, self.search_fields,
            self.list_select_related, self.list_per_page,
            self.list_max_show_all, self.list_editable,
            self, self.sortable_by, self.search_help_text,
            queryset
        )
        
        context = {
            'cl': changelist,
            'name_filter': name_filter,
            'content_text_filter': content_text_filter,
        }
        
        return render(request, 'admin/core/ps/filter_results.html', context)
    

    

    

   

    
    def name_display(self, obj, prefetched_annotations=None, prefetched_tags=None):
        """Display the name field with add/remove annotation buttons and hyperlinks.

        Args:
            obj: PS object
            prefetched_annotations: Optional dict of {ps_id: [annotations]} to avoid N+1 queries
        """
        from django.utils.safestring import mark_safe
        from django.utils.html import escape

        name = obj.name or f"PS {obj.pk}"
        # Render two-line display: first line Author, second line italic Title + numbers
        # Build directly from fields to reflect latest data regardless of existing name value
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
        # Build two lines without separators; title italic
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

        # Get standoff annotations to create hyperlinks
        if prefetched_annotations is not None and obj.id in prefetched_annotations:
            # Use prefetched annotations to avoid N+1 queries
            annotations = prefetched_annotations[obj.id]
            has_annotations = len(annotations) > 0
        else:
            # Fallback to database query (for compatibility)
            annotations = UnifiedAnnotation.objects.filter(source_type='ps', source_id=obj.id, target_type='tag')
            has_annotations = annotations.exists()

        # Create hyperlinks HTML below the name from standoff annotations
        names_html = ''
        if has_annotations:
            # Group hyperlinks by RGB color and deduplicate by name
            color_groups = {}
            seen_names = set()
            
            for annotation in annotations:
                # Use prefetched tag data to avoid N+1 queries
                if prefetched_tags is not None:
                    target_obj = prefetched_tags.get(annotation.target_id)
                else:
                    target_obj = annotation.get_target_object()

                if target_obj and annotation.target_type == 'tag':
                    rgb = target_obj.rgb if target_obj.rgb else '#666666'
                    tag_name = target_obj.name
                    code = str(target_obj.id)
                else:
                    # Skip annotations without proper target information
                    continue
                    
                # Skip if we've already seen this name (deduplication)
                if tag_name in seen_names:
                    continue
                seen_names.add(tag_name)
                
                if rgb not in color_groups:
                    color_groups[rgb] = []
                
                # Create URL for the hyperlink
                from django.urls import reverse
                if code != 'legacy':
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={code}'
                else:
                    url = '#'
                
                color_groups[rgb].append({
                    'name': tag_name,
                    'rgb': rgb,
                    'url': url,
                    'code': code,
                    'snippet': annotation.snippet or ''
                })
            
            # Create HTML for each color group
            color_lines = []
            for rgb, objects in color_groups.items():
                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                    f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                ) + '</div>'
                color_lines.append(color_line)
            
            names_html = ''.join(color_lines)
        
        # Simple layout: name + buttons on top, hyperlinks below
        display_html = f"<div style=\"line-height: 1.2;\">{line1}<br/>{line2}</div>"
        buttons_html = f'''
            <div>
                <a href="/admin/core/ps/{obj.id}/change/" target="_blank" class="ps-name-hover" data-ps-name="{escape(name)}" style="font-weight: bold; color: #007cba; text-decoration: none;">{display_html}</a>
                <button class="annotation-remove-btn" style="background: #dc3545; color: white; border: none; padding: 2px 6px; border-radius: 2px; cursor: pointer; font-size: 10px; margin-left: 8px;">-</button>
                <button class="annotation-add-btn" style="background: #007cba; color: white; border: none; padding: 2px 6px; border-radius: 2px; cursor: pointer; font-size: 10px;">+</button>
            </div>
            <div style="font-size: 11px; margin-top: 4px;">{names_html}</div>
        '''
        return mark_safe(buttons_html)
    name_display.short_description = 'Name'
    name_display.admin_order_field = 'name'
    

    def _build_annotated_text(self, text, annotations):
        """Build HTML with standoff annotations using existing CSS classes"""
        from django.utils.html import escape
        
        if not annotations:
            return escape(text)
        
        # Create a list of (position, type, data) tuples
        markers = []
        
        for annotation in annotations:
            target_obj = annotation.get_target_object()
            if target_obj and annotation.target_type == 'tag':
                # Add start marker
                markers.append((annotation.start_offset, 'start', {
                    'tag_id': target_obj.id,
                    'tag_name': target_obj.name,
                    'tag_code': str(target_obj.id),
                    'annotation_id': annotation.id,
                    'tag_rgb': target_obj.rgb
                }))
                # Add end marker
                markers.append((annotation.end_offset, 'end', {
                    'tag_id': target_obj.id,
                    'tag_name': target_obj.name,
                    'tag_code': str(target_obj.id),
                    'annotation_id': annotation.id
                }))
        
        # Sort markers by position
        markers.sort(key=lambda x: x[0])
        
        # Build HTML with annotations using existing CSS classes
        result = []
        last_pos = 0
        
        for pos, marker_type, data in markers:
            # Add text before this marker
            if pos > last_pos:
                result.append(escape(text[last_pos:pos]))
            
            if marker_type == 'start':
                # Use Tag.RGB color if available, otherwise use default blue
                rgb_color = data['tag_rgb'] if data['tag_rgb'] else '#2196f3'
                result.append(f'<span class="annotation" data-tag-id="{data["tag_id"]}" data-tag-code="{data["tag_code"]}" data-annotation-id="{data["annotation_id"]}" style="border-color: {rgb_color};">')
            else:  # end
                result.append('</span>')
            
            last_pos = pos
        
        # Add remaining text
        if last_pos < len(text):
            result.append(escape(text[last_pos:]))
        
        return ''.join(result)
    
    def _get_tag_color(self, tag_id):
        """Generate a consistent color for a tag ID"""
        import hashlib
        # Use hash to generate consistent colors
        hash_obj = hashlib.md5(str(tag_id).encode())
        hash_hex = hash_obj.hexdigest()
        
        # Convert to RGB values
        r = int(hash_hex[0:2], 16)
        g = int(hash_hex[2:4], 16)
        b = int(hash_hex[4:6], 16)
        
        # Ensure minimum brightness
        r = max(r, 50)
        g = max(g, 50)
        b = max(b, 50)
        
        return f'rgb({r}, {g}, {b})'

    def get_form(self, request, obj=None, **kwargs):
        from core.widgets import HyperlinkTextareaWidget
        from django import forms
        
        # Create a custom form class with hyperlink widgets
        class PSFormWithHyperlinks(forms.ModelForm):
            class Meta:
                model = PS
                fields = '__all__'
                widgets = {
                    'content_text': HyperlinkTextareaWidget(attrs={'rows': 20}, model_name='PS'),
                    'translations': forms.Textarea(attrs={'rows': 10}),
                }
        

        return PSFormWithHyperlinks

    def export_selected_to_csv(self, request, queryset):
        """Export selected records to CSV"""
        import csv
        import tempfile
        import os
        from django.http import HttpResponse
        
        if not queryset.exists():
            messages.warning(request, 'No records selected for export')
            return
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8') as temp_file:
            writer = csv.writer(temp_file)
            
            # Write headers
            writer.writerow(['id', 'name', 'content_text', 'translations'])
            for obj in queryset:
                writer.writerow([obj.id, obj.name, obj.content_text, obj.get_translations_text() or ''])
        
        # Read the file and return as response
        with open(temp_file.name, 'r', encoding='utf-8') as f:
            response = HttpResponse(f.read(), content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{queryset.model._meta.verbose_name_plural}.csv"'
        
        # Clean up temporary file
        os.unlink(temp_file.name)
        
        return response
    export_selected_to_csv.short_description = "Export selected records to CSV"

    def export_selected_columns_to_csv(self, request, queryset):
        """Export selected records with column selection to CSV"""
        import csv
        import tempfile
        import os
        from django.http import HttpResponse
        from django.shortcuts import render
        
        if not queryset.exists():
            messages.warning(request, 'No records selected for export')
            return
        
        # Available columns for PS
        available_columns = {
            'id': 'ID',
            'name': 'Name (Unique Identifier)',
            'content_text': 'Content Text',
            'translations': 'Translations'
        }
        
        # If this is a POST request with column selection
        if request.method == 'POST' and 'columns' in request.POST:
            selected_columns = request.POST.getlist('columns')
            include_id = request.POST.get('include_id') == 'on'
            
            # Always include the unique identifier if requested or if it's selected
            if include_id or 'name' in selected_columns:
                if 'name' not in selected_columns:
                    selected_columns.insert(0, 'name')
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8') as temp_file:
                writer = csv.writer(temp_file)
                
                # Write headers
                writer.writerow(selected_columns)
                
                # Write data
                for obj in queryset:
                    row = []
                    for col in selected_columns:
                        value = getattr(obj, col)
                        row.append(value if value is not None else '')
                    writer.writerow(row)
            
            # Read the file and return as response
            with open(temp_file.name, 'r', encoding='utf-8') as f:
                response = HttpResponse(f.read(), content_type='text/csv')
                response['Content-Disposition'] = f'attachment; filename="{queryset.model._meta.verbose_name_plural}_selected_columns.csv"'
            
            # Clean up temporary file
            os.unlink(temp_file.name)
            
            return response
        
        # If this is a GET request, show the column selection form
        context = {
            'title': f'Select Columns for PS Export',
            'queryset': queryset,
            'available_columns': available_columns,
            'model_type': 'PS',
            'site_title': self.admin_site.site_title,
            'site_header': self.admin_site.site_header,
        }
        
        return render(request, 'admin/select_columns_export.html', context)
    export_selected_columns_to_csv.short_description = "Export selected records with column selection"



    class Media:
        css = {
            'all': ('admin/css/ps_admin.css', 'admin/css/ps_toggle.css', 'admin/css/hyperlink_widget.css', 'admin/css/tag_hierarchy_filter.css', 'admin/css/hyperlink_preview.css', 'admin/css/inline_editing.css', 'admin/css/ps_hover_preview.css', 'admin/css/annotation_editing.css',)
        }
        js = ('admin/js/ps_toggle.js', 'admin/js/hyperlink_widget.js', 'admin/js/tag_hierarchy_filter.js', 'admin/js/ps_column_resize.js', 'admin/js/hyperlink_preview.js', 'admin/js/ps_hover_preview.js', 'admin/js/annotation_editing.js', 'admin/js/hyperlink_fix.js', 'admin/js/button_fix.js', 'admin/js/content_text_selection.js',)

    def response_change(self, request, obj):
        """Handle the response after a change is saved"""
        if '_save_and_next' in request.POST:
            # Find the next record in the queryset
            queryset = self.get_queryset(request)
            try:
                # Get the current object's position
                current_index = list(queryset.values_list('id', flat=True)).index(obj.id)
                # Get the next object
                next_obj = queryset[current_index + 1]
                # Redirect to the next object's change form
                return redirect(reverse('admin:core_ps_change', args=[next_obj.id]))
            except (ValueError, IndexError):
                # If there's no next object, redirect to the changelist
                return redirect(reverse('admin:core_ps_changelist'))
        
        return super().response_change(request, obj)

    def get_search_results(self, request, queryset, search_term):
        """Override to handle custom search logic."""
        if not search_term:
            return queryset, False
        
        # Extract tag ID from search term like "Tag_1234"
        if search_term.startswith('Tag_'):
            try:
                tag_code = search_term[4:]  # Remove "Tag_" prefix
                # Search in content_text field for this tag ID
                return queryset.filter(content_text__icontains=tag_code), True
            except (ValueError, IndexError):
                pass
        
        # Fall back to default search
        return super().get_search_results(request, queryset, search_term)
    
    def get_date_hierarchy(self, request):
        """Return the date hierarchy for this model."""
        return None
    
    def get_list_per_page(self, request):
        """Return the number of items to display per page."""
        return 100  # Default to 100 items per page
    
    def get_list_max_show_all(self, request):
        """Return the maximum number of items to show when 'Show all' is selected."""
        return 2000  # Default to 2000 items when showing all
    
    def get_list_editable(self, request):
        """Return the list of fields that are editable in the list view."""
        return []  # No editable fields in list view for popup search
    
    def get_search_help_text(self, request):
        """Return help text for the search functionality."""
        return "Search by tag ID (e.g., Tag_1234) or text content."
    
    def get_sortable_by(self, request):
        """Return the list of fields that are sortable in the list view."""
        return self.sortable_by if hasattr(self, 'sortable_by') else ()

    def content_text_preview(self, obj, prefetched_annotations=None, prefetched_tags=None):
        """Lightweight preview for HTMX requests - includes annotations for hyperlink highlighting

        Args:
            obj: PS object
            prefetched_annotations: Optional dict of {ps_id: [annotations]} to avoid N+1 queries
            prefetched_tags: Optional dict of {tag_id: tag_object} to avoid N+1 queries
        """
        from django.utils.html import escape

        text = obj.content_text
        if not text:
            return '-'

        # Get standoff annotations for this text (filter by target_type='tag' for hyperlinks)
        if prefetched_annotations is not None and obj.id in prefetched_annotations:
            # Use prefetched annotations to avoid N+1 queries
            annotations = prefetched_annotations[obj.id]
        else:
            # Fallback to database query (for compatibility)
            annotations = list(UnifiedAnnotation.objects.filter(source_type='ps', source_id=obj.id, target_type='tag').order_by('start_offset'))
        
        # Build annotated HTML with proper overlapping annotation handling
        if not annotations:
            annotated_html = text
        else:
            # Create a list of all annotation boundaries (start and end positions)
            boundaries = []
            for annotation in annotations:
                boundaries.append((annotation.start_offset, 'start', annotation))
                boundaries.append((annotation.end_offset, 'end', annotation))
            
            # Sort boundaries by position
            boundaries.sort(key=lambda x: x[0])
            
            html_parts = []
            current_annotations = set()
            last_pos = 0
            
            for pos, boundary_type, annotation in boundaries:
                # Add text before this boundary
                if pos > last_pos:
                    text_segment = escape(obj.content_text[last_pos:pos])
                    if current_annotations:
                        # Create span with all current annotations
                        if prefetched_tags is not None:
                            # Use prefetched tag data
                            tag_codes = []
                            tag_names = []
                            rgb_color = '#e3f2fd'  # Default blue

                            for ann in current_annotations:
                                tag_obj = prefetched_tags.get(ann.target_id)
                                if tag_obj:
                                    tag_codes.append(str(tag_obj.id))
                                    tag_names.append(tag_obj.name)
                                    if not rgb_color or rgb_color == '#e3f2fd':  # Use first available RGB
                                        rgb_color = tag_obj.rgb or rgb_color
                        else:
                            # Fallback to database queries (should not happen if prefetched_tags is provided)
                            tag_codes = []
                            tag_names = []
                            rgb_color = '#e3f2fd'  # Default blue

                            for ann in current_annotations:
                                tag_obj = ann.get_target_object()
                                if tag_obj:
                                    tag_codes.append(str(tag_obj.id))
                                    tag_names.append(tag_obj.name)
                                    if not rgb_color or rgb_color == '#e3f2fd':  # Use first available RGB
                                        rgb_color = tag_obj.rgb or rgb_color

                        annotation_ids = [str(ann.id) for ann in current_annotations]

                        span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{text_segment}</span>'
                        html_parts.append(span_html)
                    else:
                        html_parts.append(text_segment)
                
                # Update current annotations
                if boundary_type == 'start':
                    current_annotations.add(annotation)
                else:  # end
                    current_annotations.discard(annotation)
                
                last_pos = pos
            
            # Add remaining text
            if last_pos < len(obj.content_text):
                text_segment = escape(obj.content_text[last_pos:])
                if current_annotations:
                    # Create span with all current annotations
                    if prefetched_tags is not None:
                        # Use prefetched tag data
                        tag_codes = []
                        tag_names = []
                        rgb_color = '#e3f2fd'  # Default blue

                        for ann in current_annotations:
                            tag_obj = prefetched_tags.get(ann.target_id)
                            if tag_obj:
                                tag_codes.append(str(tag_obj.id))
                                tag_names.append(tag_obj.name)
                                if not rgb_color or rgb_color == '#e3f2fd':  # Use first available RGB
                                    rgb_color = tag_obj.rgb or rgb_color
                    else:
                        # Fallback to database queries (should not happen if prefetched_tags is provided)
                        tag_codes = []
                        tag_names = []
                        rgb_color = '#e3f2fd'  # Default blue

                        for ann in current_annotations:
                            tag_obj = ann.get_target_object()
                            if tag_obj:
                                tag_codes.append(str(tag_obj.id))
                                tag_names.append(tag_obj.name)
                                if not rgb_color or rgb_color == '#e3f2fd':  # Use first available RGB
                                    rgb_color = tag_obj.rgb or rgb_color

                    annotation_ids = [str(ann.id) for ann in current_annotations]

                    span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{text_segment}</span>'
                    html_parts.append(span_html)
                else:
                    html_parts.append(text_segment)
            
            annotated_html = ''.join(html_parts)
        
        # Create the same structure as annotated_text_preview for compatibility with existing JavaScript
        editable_html = f'''<div class="annotated-text-cell" data-field="content_text" data-ps-id="{obj.id}" data-original-text="{escape(obj.content_text)}"><div class="annotated-content">{annotated_html}</div></div>'''
        
        return mark_safe(editable_html)
    content_text_preview.short_description = 'Content Text'

    def annotated_text_preview(self, obj):
        """Display a preview of the annotated text with full functionality"""
        from core.services.frontend_annotation_service import FrontendAnnotationService
        from django.utils.html import escape
        
        # Debug: Log when this method is called
        
        # Get the clean text for editing
        content_text = obj.content_text or ''
        
        # OPTIMIZATION: Use prefetched annotations instead of making new queries
        # Get all annotations for this PS record, ordered by start_offset
        annotations = list(UnifiedAnnotation.objects.filter(source_type='ps', source_id=obj.id).order_by('start_offset'))
        
        # Generate text with brackets
        annotated_text_with_brackets = content_text
        if annotations:
            # We need to insert brackets around annotated text
            # This is complex because we need to handle overlapping annotations
            # For now, let's create a simple version
            offset_adjustment = 0
            for annotation in annotations:
                target_obj = annotation.get_target_object()
                if target_obj and annotation.target_type == 'tag':
                    start_pos = annotation.start_offset + offset_adjustment
                    end_pos = annotation.end_offset + offset_adjustment
                    
                    # Create the bracket format: [object=Tag_code_1]text[/object]
                    bracket_start = f'[object=Tag_{target_obj.id}_1]'
                    bracket_end = '[/object]'
                    
                    # Insert brackets
                    annotated_text_with_brackets = (
                        annotated_text_with_brackets[:start_pos] +
                        bracket_start +
                        annotated_text_with_brackets[start_pos:end_pos] +
                        bracket_end +
                        annotated_text_with_brackets[end_pos:]
                    )
                    
                    # Adjust offsets for subsequent annotations
                    offset_adjustment += len(bracket_start) + len(bracket_end)
        
        # OPTIMIZATION: Generate HTML directly instead of calling service again
        # Build HTML with annotation spans for the text content with proper overlapping annotation handling
        if not annotations:
            annotated_html = content_text
        else:
            # Create a list of all annotation boundaries (start and end positions)
            boundaries = []
            for annotation in annotations:
                boundaries.append((annotation.start_offset, 'start', annotation))
                boundaries.append((annotation.end_offset, 'end', annotation))
            
            # Sort boundaries by position
            boundaries.sort(key=lambda x: x[0])
            
            html_parts = []
            current_annotations = set()
            last_pos = 0
            
            for pos, boundary_type, annotation in boundaries:
                # Add text before this boundary
                if pos > last_pos:
                    text_segment = content_text[last_pos:pos]
                    if current_annotations:
                        # Create span with all current annotations
                        tag_codes = [str(ann.get_target_object().id) for ann in current_annotations if ann.get_target_object()]
                        tag_names = [ann.get_target_object().name for ann in current_annotations if ann.get_target_object()]
                        annotation_ids = [str(ann.id) for ann in current_annotations]
                        
                        # Get RGB color from the first annotation's target tag
                        rgb_color = '#e3f2fd'  # Default blue
                        if current_annotations:
                            first_ann = next(iter(current_annotations))
                            first_target = first_ann.get_target_object()
                            if first_target and first_target.rgb:
                                rgb_color = first_target.rgb
                        
                        span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{text_segment}</span>'
                        html_parts.append(span_html)
                    else:
                        html_parts.append(text_segment)
                
                # Update current annotations
                if boundary_type == 'start':
                    current_annotations.add(annotation)
                else:  # end
                    current_annotations.discard(annotation)
                
                last_pos = pos
            
            # Add remaining text
            if last_pos < len(content_text):
                text_segment = content_text[last_pos:]
                if current_annotations:
                    # Create span with all current annotations
                    tag_codes = [str(ann.get_target_object().id) for ann in current_annotations if ann.get_target_object()]
                    tag_names = [ann.get_target_object().name for ann in current_annotations if ann.get_target_object()]
                    annotation_ids = [str(ann.id) for ann in current_annotations]
                    
                    # Get RGB color from the first annotation's target tag
                    rgb_color = '#e3f2fd'  # Default blue
                    if current_annotations:
                        first_ann = next(iter(current_annotations))
                        first_target = first_ann.get_target_object()
                        if first_target and first_target.rgb:
                            rgb_color = first_target.rgb
                    
                    span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}" style="background-color: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 2px; padding: 1px 2px; margin: 0 1px; cursor: pointer; position: relative; display: inline-block;">{text_segment}</span>'
                    html_parts.append(span_html)
                else:
                    html_parts.append(text_segment)
            
            annotated_html = ''.join(html_parts)
        
        # Parse hyperlinks to get object names for display below
        text_with_links, object_names = self._parse_hyperlinks(annotated_text_with_brackets, 'ps')
        
        # Create hyperlinks HTML below the text
        names_html = ''
        if object_names:
            # Group hyperlinks by RGB color and deduplicate by name
            color_groups = {}
            seen_names = set()
            
            for obj_info in object_names:
                rgb = obj_info['rgb']
                name = obj_info['name']
                
                # Skip if we've already seen this name (deduplication)
                if name in seen_names:
                    continue
                seen_names.add(name)
                
                if rgb not in color_groups:
                    color_groups[rgb] = []
                color_groups[rgb].append(obj_info)
            
            # Create HTML for each color group
            color_lines = []
            for rgb, objects in color_groups.items():
                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                    f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                ) + '</div>'
                color_lines.append(color_line)
            
            names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
        
        # Create the text cell without annotation controls (moved to name cell)
        editable_html = f'''<div class="annotated-text-cell" data-field="content_text" data-ps-id="{obj.id}" data-original-text="{escape(content_text)}"><div class="annotated-content">{annotated_html}</div></div>'''
        
        # Debug: Log the generated HTML
        
        return mark_safe(editable_html)
    annotated_text_preview.short_description = 'Text'

    def _mix_colors(self, colors):
        """Mix multiple RGB colors by averaging their components"""
        if not colors:
            return '#666666'
        
        # Convert hex colors to RGB components
        def hex_to_rgb(hex_color):
            hex_color = hex_color.lstrip('#')
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        
        # Convert RGB to hex
        def rgb_to_hex(rgb):
            return '#{:02x}{:02x}{:02x}'.format(rgb[0], rgb[1], rgb[2])
        
        # Handle non-hex colors (like 'grey')
        rgb_colors = []
        for color in colors:
            if color.startswith('#'):
                rgb_colors.append(hex_to_rgb(color))
            elif color.lower() == 'grey':
                rgb_colors.append((128, 128, 128))
            else:
                # Default to grey for unknown colors
                rgb_colors.append((128, 128, 128))
        
        if not rgb_colors:
            return '#666666'
        
        # Average the RGB components
        avg_r = sum(r for r, g, b in rgb_colors) // len(rgb_colors)
        avg_g = sum(g for r, g, b in rgb_colors) // len(rgb_colors)
        avg_b = sum(b for r, g, b in rgb_colors) // len(rgb_colors)
        
        return rgb_to_hex((avg_r, avg_g, avg_b))

    def _parse_hyperlinks(self, text, current_table=None):
        """Parse hyperlinks in format [object=Table_objectid_instance]HYPERLINK[/object] or [object=Table_objectid_instance|Table_objectid_instance]HYPERLINK[/object]"""
        if not text:
            return text, []
        
        # Handle binary data by decoding it
        if isinstance(text, bytes):
            text = text.decode('utf-8', errors='ignore')
            
        from core.models import Tag, PS, QU
        import re
        pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
        object_names = []
        seen_objects = set()  # Track seen objects to avoid duplicates
        
        # OPTIMIZATION: Collect all codes first, then batch query
        tag_codes = set()
        ps_ids = set()
        qu_ids = set()
        
        # First pass: collect all codes that need to be looked up
        for match in re.finditer(pattern, text):
            object_specs = match.group(1)
            object_list = [obj.strip() for obj in object_specs.split('|')]
            
            for obj_spec in object_list:
                obj_parts = obj_spec.split('_')
                if len(obj_parts) >= 3:
                    table_name = obj_parts[0]
                    code = obj_parts[1]
                    
                    if table_name.lower() == 'tag':
                        tag_codes.add(code)
                    elif table_name.lower() == 'ps':
                        try:
                            ps_ids.add(int(code))
                        except ValueError:
                            pass
                    elif table_name.lower() == 'qu':
                        try:
                            qu_ids.add(int(code))
                        except ValueError:
                            pass
        
        # Batch query all objects at once (Tag model has no 'code'; skip DB lookup for tags)
        tags_by_code = {}
        ps_by_id = {ps.id: ps for ps in PS.objects.filter(id__in=ps_ids)} if ps_ids else {}
        qu_by_id = {qu.id: qu for qu in QU.objects.filter(id__in=qu_ids)} if qu_ids else {}
        
        def replace_hyperlink(match):
            nonlocal object_names, seen_objects
            object_specs = match.group(1)
            hyperlink_text = match.group(2)
            object_list = [obj.strip() for obj in object_specs.split('|')]
            
            # Collect colors for this hyperlink
            colors_for_hyperlink = []
            hyperlink_objects = []
            
            for obj_spec in object_list:
                obj_parts = obj_spec.split('_')
                if len(obj_parts) >= 3:
                    table_name = obj_parts[0]
                    code = obj_parts[1]
                    instance = obj_parts[2]
                    
                    # Create unique identifier for deduplication
                    unique_id = f"{table_name}_{code}_{instance}"
                    
                    # Use the new search_by_hyperlink URL for all tables
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table={table_name}&code={code}'
                    
                    if table_name.lower() == 'tag':
                        # Without a 'code' field on Tag, fall back to showing the code text
                        rgb_color = '#666666'
                        colors_for_hyperlink.append(rgb_color)
                        hyperlink_objects.append({
                            'name': code,
                            'rgb': rgb_color,
                            'url': url,
                            'unique_id': unique_id,
                            'table_name': table_name,
                            'code': code,
                            'instance': instance
                        })
                    elif table_name.lower() == 'ps':
                        ps = ps_by_id.get(int(code)) if code.isdigit() else None
                        if ps and ps.name:
                            colors_for_hyperlink.append('#666666')  # Grey for PS
                            hyperlink_objects.append({
                                'name': ps.name, 
                                'rgb': '#666666', 
                                'url': url,
                                'unique_id': unique_id,
                                'table_name': table_name,
                                'code': code,
                                'instance': instance
                            })
                    elif table_name.lower() == 'qu':
                        qu = qu_by_id.get(int(code)) if code.isdigit() else None
                        if qu and qu.name:
                            colors_for_hyperlink.append('#666666')  # Grey for QU
                            hyperlink_objects.append({
                                'name': qu.name, 
                                'rgb': '#666666', 
                                'url': url,
                                'unique_id': unique_id,
                                'table_name': table_name,
                                'code': code,
                                'instance': instance
                            })
            
            # Add objects to the list only if not seen before
            for obj in hyperlink_objects:
                if obj['unique_id'] not in seen_objects:
                    object_names.append({
                        'name': obj['name'], 
                        'rgb': obj['rgb'], 
                        'url': obj['url'],
                        'table_name': obj.get('table_name', ''),
                        'code': obj.get('code', ''),
                        'instance': obj.get('instance', ''),
                        'snippet': hyperlink_text  # Include the actual text snippet
                    })
                    seen_objects.add(obj['unique_id'])
            
            # Create colored span for the hyperlink text with unique identifier
            if colors_for_hyperlink:
                mixed_color = self._mix_colors(colors_for_hyperlink)
                # Create a unique identifier based on the hyperlink text and colors
                unique_id = f"hl_{hash(hyperlink_text + str(colors_for_hyperlink)) % 1000000}"
                colored_span = f'<span class="content-hyperlink" data-hyperlink-id="{unique_id}" style="color: {mixed_color}; font-weight: bold;">{hyperlink_text}</span>'
            else:
                unique_id = f"hl_{hash(hyperlink_text) % 1000000}"
                colored_span = f'<span class="content-hyperlink" data-hyperlink-id="{unique_id}" style="color: grey;">{hyperlink_text}</span>'
            
            return colored_span
        
        processed_text = re.sub(pattern, replace_hyperlink, text)
        return processed_text, object_names

    def _split_sections(self, text):
        if not text:
            return []
        # Split on lines starting with # (header)
        sections = re.split(r'(?=^#)', text, flags=re.MULTILINE)
        return [s.strip() for s in sections if s.strip()]

    # translations column removed from PS list view; keep method for other views that reference it
    def translations_toggle(self, obj, ps2_map=None):
        """Display translations toggle with optional prefetched PS2 data to avoid N+1 queries.

        Args:
            obj: PS object
            ps2_map: Optional dict of {name: ps2_object} to avoid N+1 queries
        """
        # Fetch translations text from PS2
        if ps2_map is not None and obj.name in ps2_map:
            # Use prefetched data
            ps2 = ps2_map[obj.name]
            text = ps2.translations if ps2.translations else ''
        else:
            # Fallback to database query
            text = obj.get_translations_text()

        if not text:
            return '-'
        return mark_safe(self._render_toggle_column(text, obj.id, 'translations', obj=obj))
    translations_toggle.short_description = 'Translations'

    def _render_toggle_column(self, text, obj_id, col_name, always_untoggled=True, obj=None):
        import re
        
        if not text:
            return '-'
        
        # Handle binary data by decoding it
        if isinstance(text, bytes):
            text = text.decode('utf-8', errors='ignore')
        
        # Skip hyperlink parsing for translations field since it never contains hyperlinks
        if col_name == 'translations':
            # For translations, just do minimal text processing without expensive regex
            text_with_links = text
            object_names = []
        else:
            # Parse hyperlinks in the text
            text_with_links, object_names = self._parse_hyperlinks(text, 'ps')

            # Add inline-hyperlink class to content-hyperlink spans for hover functionality
            text_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', text_with_links)

            # Add object-id attributes to spans for matching
            for obj in object_names:
                if obj.get('code'):
                    # Find spans that contain this object and add the data attribute
                    # We need to match by the text content and add the object-id
                    pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                    def replace_with_code(match):
                        span_content = match.group(1)
                        if span_content == obj['snippet']:
                            return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj["code"]}">{span_content}</span>'
                        return match.group(0)
                    text_with_links = re.sub(pattern, replace_with_code, text_with_links)

        # Clean the content while preserving line breaks
        if col_name != 'translations':
            # Only do expensive text processing for non-translations fields
            # Remove leading/trailing whitespace but preserve internal line breaks
            text_with_links = text_with_links.strip()  # Remove leading/trailing whitespace
            # Normalize internal whitespace - preserve line breaks but remove excessive spaces
            text_with_links = re.sub(r'[ \t]+', ' ', text_with_links)  # Replace multiple spaces/tabs with single space
        
        names_html = ''
        if object_names:
            # Group hyperlinks by RGB color and deduplicate by name
            color_groups = {}
            seen_names = set()
            
            for obj_info in object_names:
                rgb = obj_info['rgb']
                name = obj_info['name']
                
                # Skip if we've already seen this name (deduplication)
                if name in seen_names:
                    continue
                seen_names.add(name)
                
                if rgb not in color_groups:
                    color_groups[rgb] = []
                color_groups[rgb].append(obj_info)
            
            # Create HTML for each color group
            color_lines = []
            for rgb, objects in color_groups.items():
                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                    f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                ) + '</div>'
                color_lines.append(color_line)
            
            names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
        
        # Check if the text contains any #Header: format
        has_toggle_format = '#' in text and ':' in text
        
        if not has_toggle_format:
            # No toggle format detected - display as plain text with full content
            display_text = text_with_links
            result = f'<div class="field-{col_name}_toggle">{display_text}{names_html}</div>'
            return mark_safe(result)
        
        # Parse items - find all #Header: patterns in the text
        items = []
        
        # Use regex to find all #Header: patterns
        pattern = r'#([^:]+):(.*?)(?=#|$)'
        matches = re.findall(pattern, text, re.DOTALL)
        
        for header, content in matches:
            header = header.strip()
            content = content.strip()
            items.append((header, content))
        
        # If no matches found with regex, try the old method as fallback
        if not items:
            sections = self._split_sections(text)
            for section in sections:
                if section.startswith('#') and ':' in section:
                    colon_pos = section.find(':')
                    header = section[1:colon_pos].strip()
                    content = section[colon_pos+1:].strip()
                    items.append((header, content))
        
        if not items:
            return '-'
        
        html_parts = []
        for i, (item_name, item_content) in enumerate(items):
            # Parse hyperlinks in item content
            item_content_with_links, item_object_names = self._parse_hyperlinks(item_content, 'ps')
            # Add inline-hyperlink class to content-hyperlink spans for hover functionality
            item_content_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', item_content_with_links)
            
            # Add object-id attributes to spans for matching
            for obj in item_object_names:
                if obj.get('code'):
                    # Find spans that contain this object and add the data attribute
                    # We need to match by the text content and add the object-id
                    pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                    def replace_with_code(match):
                        span_content = match.group(1)
                        if span_content == obj['snippet']:
                            return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj["code"]}">{span_content}</span>'
                        return match.group(0)
                    item_content_with_links = re.sub(pattern, replace_with_code, item_content_with_links)
            # Clean the content while preserving line breaks
            # Remove leading/trailing whitespace but preserve internal line breaks
            item_content_with_links = item_content_with_links.strip()  # Remove leading/trailing whitespace
            # Normalize internal whitespace - preserve line breaks but remove excessive spaces
            item_content_with_links = re.sub(r'[ \t]+', ' ', item_content_with_links)  # Replace multiple spaces/tabs with single space
            
            item_names_html = ''
            if item_object_names:
                # Group hyperlinks by RGB color and deduplicate by name
                color_groups = {}
                seen_names = set()
                
                for obj_info in item_object_names:
                    rgb = obj_info['rgb']
                    name = obj_info['name']
                    
                    # Skip if we've already seen this name (deduplication)
                    if name in seen_names:
                        continue
                    seen_names.add(name)
                    
                    if rgb not in color_groups:
                        color_groups[rgb] = []
                    color_groups[rgb].append(obj_info)
                
                # Create HTML for each color group
                color_lines = []
                for rgb, objects in color_groups.items():
                    color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                        f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                    ) + '</div>'
                    color_lines.append(color_line)
                
                item_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
            
            if i == 0 and always_untoggled:
                if item_content:
                    # Show full content in the always-visible section
                    preview_content = item_content_with_links
                    html_parts.append(f'<div class="toggle-always"><strong>{item_name}</strong><br>{preview_content}</div>')
                else:
                    html_parts.append(f'<div class="toggle-always"><strong>{item_name}</strong></div>')
            else:
                # Render the header as a clickable button for preview box
                # Use the passed obj parameter to avoid N+1 query
                if obj:
                    ps_name = obj.name
                else:
                    # Fallback: query the database only if obj not provided
                    try:
                        ps_obj = PS.objects.get(id=obj_id)
                        ps_name = ps_obj.name
                    except PS.DoesNotExist:
                        ps_name = f"ps_{obj_id}"  # Fallback if object not found
                
                html_parts.append(f'<div class="translations-toggle-header" data-ps-name="{ps_name}" data-section="translations" data-index="{i}" data-content="{item_content_with_links}">{item_name}</div>')
        
        html_parts_str = "".join(html_parts)
        toggle_headers_html = "".join(html_parts[1:]) if len(html_parts) > 1 else ""
        result = f'<div class="toggle-group"><div class="toggle-always-content">{html_parts[0] if html_parts else ""}</div><div class="translations-toggle-headers">{toggle_headers_html}</div>{names_html}</div>'
        return mark_safe(result)

    def hxfilter_ps(self, request):
        """Simple HTMX filter for text-only filtering (no tag filtering)"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        from django.shortcuts import render
        from django.core.paginator import Paginator
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"Simple HTMX filter called with params: {request.GET}")

        try:
            # Get filter parameters
            name_filters = request.GET.getlist('name_filter')
            title_filters = request.GET.getlist('title_filter')
            tag_filters = request.GET.getlist('tag_filter')
            author_title_pairs = request.GET.getlist('author_title_pair')  # format: "Author|||Title"
            page_number = request.GET.get('p', 1)
            
            logger.info(f"Name filters: {name_filters}")
            logger.info(f"Title filters: {title_filters}")
            logger.info(f"Tag filters: {tag_filters}")
            logger.info(f"Author-title pairs: {author_title_pairs}")
            logger.info(f"Page number: {page_number}")
            
            # If no filters, return empty result to avoid scanning full table
            has_filters = bool(name_filters or title_filters or tag_filters or author_title_pairs)
            if not has_filters:
                # Try to serve a cached lightweight listing for the empty state
                markdown_listing = None
                unique_rows = None
                try:
                    from django.core.cache import cache
                    markdown_listing = cache.get('ps_markdown_list_v1')
                    unique_rows = cache.get('ps_unique_minimal_v1')
                    if markdown_listing is None:
                        # Build a small, ordered sample to avoid heavy scans
                        # Only select needed fields and cap results
                        sample_qs = self.model.objects.values_list('lang', 'author', 'title', 'date') \
                            .order_by('lang', 'author', 'title').distinct()[:2000]
                        # Aggregate unique titles under each unique author per language
                        by_lang = {}
                        for lang, author, title, date_val in sample_qs:
                            lang = (lang or '').strip() or 'Unknown'
                            author = (author or '').strip() or 'Unknown author'
                            title = (title or '').strip()
                            lang_bucket = by_lang.setdefault(lang, {})
                            author_bucket = lang_bucket.setdefault(author, { 'date': date_val, 'titles': set() })
                            # Preserve earliest date for author if multiple
                            if author_bucket.get('date') is None and date_val is not None:
                                author_bucket['date'] = date_val
                            if title:
                                author_bucket['titles'].add(title)
                        # Robust fallback if the distinct query returned nothing
                        if not by_lang:
                            try:
                                # Fetch a few languages
                                langs = list(self.model.objects.exclude(lang='').values_list('lang', flat=True).distinct()[:10])
                                for lang in langs:
                                    authors = list(self.model.objects.filter(lang=lang)
                                                   .exclude(author='')
                                                   .values_list('author', flat=True)
                                                   .distinct()[:50])
                                    for author in authors:
                                        titles = list(self.model.objects.filter(lang=lang, author=author)
                                                     .exclude(title='')
                                                     .values_list('title', flat=True)
                                                     .distinct()[:200])
                                        if titles:
                                            lb = by_lang.setdefault(lang, {})
                                            ab = lb.setdefault(author, { 'date': None, 'titles': set() })
                                            for t in titles:
                                                ab['titles'].add(t)
                            except Exception:
                                pass
                        # Render markdown with unique authors and titles
                        lines = []
                        for lang in sorted(by_lang.keys()):
                            if not lang:
                                continue
                            lines.append(f"# {lang}")
                            authors = by_lang[lang]
                            for author in sorted(authors.keys()):
                                if not author:
                                    continue
                                author_info = authors[author]
                                author_date = f" {author_info['date']}" if author_info.get('date') else ''
                                lines.append(f"## {author}{author_date}")
                                for title in sorted(author_info['titles']):
                                    if title:
                                        lines.append(f"### {title}")
                        markdown_listing = "\n".join(lines) if lines else "# Languages\n## —\n### —"
                        cache.set('ps_markdown_list_v1', markdown_listing, timeout=3600)
                    # Build unique minimal table (lang, author, title, date, source)
                    if unique_rows is None:
                        # Build unique combinations using aggregation for broader DB compatibility
                        minimal_qs = (
                            self.model.objects
                            .values('lang', 'author', 'title', 'date')
                            .annotate(cnt=Count('id'))
                            .order_by('lang', 'author', 'title', 'date')
                        )
                        rows = list(minimal_qs[:5000])
                        # Attach a best-effort source column; default to empty (can be filled later)
                        for r in rows:
                            r['source'] = ''
                        unique_rows = rows
                        cache.set('ps_unique_minimal_v1', unique_rows, timeout=3600)
                except Exception:
                    markdown_listing = None
                    unique_rows = None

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
                    'list_per_page': int(request.GET.get('_list_per_page', self.list_per_page)),
                    'page_range': [],
                    'current_name_filters': [],
                    'current_tag_filters': [],
                    'markdown_listing': markdown_listing,
                    'unique_rows': unique_rows or [],
                }
                empty_context.update(self.admin_site.each_context(request))
                if (request.headers.get('HX-Request') == 'true' or request.META.get('HTTP_HX_REQUEST') == 'true') and (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                    html = render_to_string('admin/core/ps/filter_results.html', empty_context, request=request)
                    return HttpResponse(html, content_type='text/html; charset=utf-8')
                return render(request, 'admin/core/ps/hxfilter_page.html', empty_context)

            # Apply filters directly to queryset (defer large text field for performance)
            queryset = self.model.objects.defer('content_text')
            
            # Apply name filters first (usually more selective) - now filtering by lang field
            if name_filters:
                # Limit name filters to prevent performance issues
                if len(name_filters) > 10:
                    name_filters = name_filters[:10]
                    logger.warning(f"Name filters limited to 10 to prevent timeout. Original count: {len(name_filters)}")
                
                name_query = Q()
                for name_filter in name_filters:
                    name_query = name_query | Q(lang__icontains=name_filter)
                    logger.info(f"Added filter: lang__icontains='{name_filter}'")
                queryset = queryset.filter(name_query)
                logger.info(f"After lang filtering: {queryset.count()} records")
            
            # Apply title filters
            if title_filters:
                # Limit title filters to prevent performance issues
                if len(title_filters) > 10:
                    title_filters = title_filters[:10]
                    logger.warning(f"Title filters limited to 10 to prevent timeout. Original count: {len(title_filters)}")
                
                title_query = Q()
                for title_filter in title_filters:
                    title_query = title_query | Q(title__iexact=title_filter)
                    logger.info(f"Added title filter: title__iexact='{title_filter}'")
                queryset = queryset.filter(title_query)
            
            # Apply tag filters using new standoff annotation system (AND semantics)
            if tag_filters and len(tag_filters) > 0:
                # Resolve selected filter tag names to Tag objects
                filter_tags = list(Tag.objects.filter(name__in=tag_filters))
                logger.info(f"Found {len(filter_tags)} tags matching filter names")

                if not filter_tags:
                    # No matching tags for provided names -> no results
                    queryset = queryset.none()
                else:
                    # Batch query child relationships for all selected parent tags
                    parent_ids = [t.id for t in filter_tags]
                    parent_to_tag_ids = {pid: {pid} for pid in parent_ids}  # include parent itself

                    child_annotations = UnifiedAnnotation.objects.filter(
                        target_id__in=parent_ids,
                        target_type='tag',
                        source_type='tag'
                    )

                    # Map: parent (target_id) -> set of tag ids (parent + children)
                    for annotation in child_annotations:
                        # Avoid N+1 queries by using source_id directly instead of get_source_object()
                        if annotation.target_type == 'tag':
                            parent_set = parent_to_tag_ids.get(annotation.target_id)
                            if parent_set is not None:
                                parent_set.add(annotation.source_id)
                                logger.info(
                                    f"Added child tag id {annotation.source_id} for parent id {annotation.target_id}"
                                )

                    # For OR logic: collect PS ids for each parent group, then union
                    ps_ids_union = set()
                    for parent in filter_tags:
                        tag_ids_for_parent = parent_to_tag_ids.get(parent.id, {parent.id})
                        ps_ids_for_parent = set(
                            UnifiedAnnotation.objects.filter(
                                target_type='tag',
                                target_id__in=list(tag_ids_for_parent),
                                source_type='ps'
                            ).values_list('source_id', flat=True).distinct()
                        )
                        
                        # Union all PS IDs (OR logic for tag hierarchy)
                        ps_ids_union |= ps_ids_for_parent
                        logger.info(f"Parent '{parent.name}' with {len(tag_ids_for_parent)} tags found {len(ps_ids_for_parent)} PS records")

                    if ps_ids_union:
                        queryset = queryset.filter(id__in=list(ps_ids_union))
                    else:
                        queryset = queryset.none()

                    logger.info(f"After tag filtering (OR): {queryset.count()} records")
            
            # Apply author-title pair filters (OR of AND pairs)
            if author_title_pairs:
                pair_query = Q()
                limited_pairs = author_title_pairs[:10]
                for pair in limited_pairs:
                    try:
                        author_val, title_val = pair.split('|||', 2)[0:2]
                    except ValueError:
                        continue
                    subq = Q()
                    if author_val:
                        subq &= Q(author__iexact=author_val)
                    if title_val:
                        subq &= Q(title__iexact=title_val)
                    if subq:
                        pair_query |= subq
                if pair_query:
                    queryset = queryset.filter(pair_query)
                logger.info(f"After author-title pair filtering: {queryset.count()} records (pairs={len(limited_pairs)})")
            
            # Apply ordering with numeric sorting for passage numbers
            from django.db.models.functions import Cast
            from django.db.models import IntegerField
            # Use database index for filtering, then apply numeric sorting to passage numbers only
            # This maintains performance while fixing the 1.1.1 vs 1.1.10 issue
            queryset = queryset.order_by('author', 'title')  # Use index for author/title only
            
            # Get dynamic page size from request
            list_per_page = request.GET.get('_list_per_page', str(self.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.list_per_page
            
            logger.info(f"Using list_per_page: {list_per_page}")
            
            # Apply custom sorting with date as primary sort and proper range handling
            import time
            sort_start = time.time()
            
            def custom_sort_key(obj):
                """Create a sort key using the new custom sorting logic"""
                from core.models import PS
                return PS.get_sort_key(obj)
            
            # Get all results and sort using custom sorting
            all_results = list(queryset)
            all_results.sort(key=custom_sort_key)
            
            sort_time = time.time() - sort_start
            logger.info(f"Custom sorting took {sort_time:.3f} seconds for {len(all_results)} records")
            
            # Create pagination from sorted results
            from django.core.paginator import Paginator
            paginator = Paginator(all_results, list_per_page)
            page_obj = paginator.get_page(page_number)
            
            # Note: Removed prefetch_related('annotations') since PS no longer has that relation
            
            # Compute elided page range
            page_range = list(paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1))
            
            # Avoid expensive count logging on large tables
            
            # Pre-process the objects to include all display features
            is_htmx = (request.headers.get('HX-Request') == 'true' or request.META.get('HTTP_HX_REQUEST') == 'true')
            has_hx_target = bool(request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET'))
            processed_objects = []
            for obj in page_obj.object_list:
                processed_obj = {
                    'id': obj.id,
                    'name': obj.name,
                    'name_display': self.name_display(obj),
                    # Show a lightweight preview for HTMX; full annotated preview otherwise
                    'content_text_preview': (self.content_text_preview(obj) if (is_htmx and has_hx_target) else self.annotated_text_preview(obj)),
                    'translations_toggle': self.translations_toggle(obj),
                }
                processed_objects.append(processed_obj)
            
            # Create context for template
            context = {
                'cl': {
                    'result_list': processed_objects,
                    'result_count': len(processed_objects),
                    'full_result_count': 0,
                    'page_obj': page_obj,
                    'paginator': paginator,
                },
                'request': request,
                'name_filters': name_filters,
                'tag_filters': tag_filters,
                'author_title_pairs': author_title_pairs,
                'current_page': page_number,
                'list_per_page': list_per_page,
                'page_range': page_range,
                # Ensure these are always current for paginator
                'current_name_filters': name_filters,
                'current_tag_filters': tag_filters,
            }
            
            # Add admin site context to ensure proper styling
            context.update(self.admin_site.each_context(request))
            
            logger.info(f"Context created with {len(context['cl']['result_list'])} items")
            
            # Check if this is a genuine HTMX request with target
            is_htmx = (request.headers.get('HX-Request') == 'true' or request.META.get('HTTP_HX_REQUEST') == 'true')
            has_hx_target = bool(request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET'))
            logger.info(f"hxfilter_ps detection: is_htmx={is_htmx}, has_hx_target={has_hx_target}, path={request.path}")
            logger.info(f"Headers: {dict(request.headers)}")

            if is_htmx and has_hx_target:
                html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                logger.info(f"HTMX fragment rendered, HTML length: {len(html)}")
                return HttpResponse(html, content_type='text/html; charset=utf-8')

            # Canonicalize to hxfilter-with-tags for full page loads
            # Use the current admin site's namespace (custom_admin)
            target_url = reverse('custom_admin:core_ps_hxfilter_with_tags')
            query = request.META.get('QUERY_STRING')
            if query:
                target_url = f"{target_url}?{query}"
            logger.info(f"Redirecting non-HTMX hxfilter to canonical: {target_url}")
            return redirect(target_url)
            
        except Exception as e:
            logger.error(f"Error in simple HTMX filter: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return HttpResponse(f"Error: {e}", status=500)

    # NOTE: get_urls is defined once below (near the bottom) to include all routes



    def search_by_hyperlink(self, request):
        """Search for records containing a specific hyperlink across PS, Tag, and QU tables"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        from django.core.paginator import Paginator
        from django.urls import reverse
        from django.utils.safestring import mark_safe
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"Hyperlink search called with params: {request.GET}")

        try:
            # Get search parameters
            table_name = request.GET.get('table', '')
            code = request.GET.get('code', '')
            search_pattern = f'{table_name}_{code}_'
            
            logger.info(f"Search pattern: {search_pattern}")
            
            # Import required models
            from core.models import UnifiedAnnotation
            
            # PS results removed - no longer needed
            
            # Search in Tag table
            from core.models import Tag
            tag_queryset = Tag.objects.filter(
                Q(name__icontains=search_pattern) |
                Q(fileable_under__icontains=search_pattern)
            ).only('id', 'name', 'fileable_under', 'rgb', 'url')  # OPTIMIZATION: Only fetch needed fields
            
            # Search in QU table using the new annotation system
            from core.models import QU
            qu_queryset = QU.objects.none()  # Start with empty queryset
            
            if table_name.lower() == 'tag' and code:
                # Use generic fields with optimized bulk queries
                try:
                    tag = Tag.objects.get(id=code)
                    # OPTIMIZATION: Get QU IDs in bulk to avoid N+1 queries
                    annotated_qu_ids = UnifiedAnnotation.objects.filter(
                        target_type='tag', target_id=tag.id, source_type='qu'
                    ).values_list('source_id', flat=True).distinct()
                    qu_queryset = QU.objects.filter(id__in=annotated_qu_ids).only('id', 'name', 'answer')  # OPTIMIZATION: Only fetch needed fields
                except Tag.DoesNotExist:
                    pass
            else:
                # Fallback to old bracket system for non-tag searches
                qu_queryset = QU.objects.filter(
                    Q(name__icontains=search_pattern) |
                    Q(answer__icontains=search_pattern)
                ).only('id', 'name', 'answer')  # OPTIMIZATION: Only fetch needed fields
            
            logger.info(f"Tag results: {tag_queryset.count()}")
            logger.info(f"QU results: {qu_queryset.count()}")
            
            # OPTIMIZATION: Get current tag and all related data in minimal queries
            current_tag = None
            fileable_under_content = ""
            fileable_above_tags = []
            tagged_snippets = []
            
            if table_name.lower() == 'tag' and code:
                try:
                    # Get current tag
                    current_tag = Tag.objects.get(id=code)
                    
                    # OPTIMIZATION: Get ALL annotations for this tag in ONE query
                    from core.models import UnifiedAnnotation
                    all_annotations = UnifiedAnnotation.objects.filter(
                        Q(source_type='tag', source_id=current_tag.id, target_type='tag') |
                        Q(target_type='tag', target_id=current_tag.id, source_type='tag') |
                        Q(target_type='tag', target_id=current_tag.id, source_type='ps')
                    ).order_by('start_offset')
                    
                    # Collect all unique tag IDs and PS IDs from annotations
                    target_tag_ids = set()
                    source_tag_ids = set()
                    ps_ids = set()
                    
                    for annotation in all_annotations:
                        if annotation.source_type == 'tag' and annotation.target_type == 'tag' and annotation.source_id == current_tag.id:
                            target_tag_ids.add(annotation.target_id)
                        elif annotation.target_type == 'tag' and annotation.source_type == 'tag' and annotation.target_id == current_tag.id:
                            source_tag_ids.add(annotation.source_id)
                        elif annotation.target_type == 'tag' and annotation.source_type == 'ps' and annotation.target_id == current_tag.id:
                            ps_ids.add(annotation.source_id)
                    
                    # OPTIMIZATION: Fetch ALL related objects in ONE query each
                    all_tag_ids = target_tag_ids | source_tag_ids
                    tags_map = {}
                    if all_tag_ids:
                        tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=all_tag_ids)}
                    
                    ps_objects_map = {}
                    if ps_ids:
                        ps_objects_map = {ps.id: ps for ps in PS.objects.filter(id__in=ps_ids)}
                    
                    # Build fileable_under content
                    fileable_under_links = []
                    for annotation in all_annotations:
                        if (annotation.source_type == 'tag' and annotation.target_type == 'tag' and 
                            annotation.source_id == current_tag.id):
                            target_obj = tags_map.get(annotation.target_id)
                            if target_obj:
                                color = target_obj.rgb if target_obj.rgb else '#666666'
                                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_obj.id}'
                                link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: underline; font-weight: bold; background-color: {color}20; padding: 2px 4px; border-radius: 3px;">{target_obj.name}</a>'
                                fileable_under_links.append(link_html)
                    
                    fileable_under_content = ' '.join(fileable_under_links) if fileable_under_links else ""
                    
                    # Build fileable_above_tags with same styling as fileable_under
                    fileable_above_links = []
                    for tag_id in source_tag_ids:
                        tag_obj = tags_map.get(tag_id)
                        if tag_obj:
                            color = tag_obj.rgb if tag_obj.rgb else '#666666'
                            url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={tag_obj.id}'
                            link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: underline; font-weight: bold; background-color: {color}20; padding: 2px 4px; border-radius: 3px;">{tag_obj.name}</a>'
                            fileable_above_links.append(link_html)
                    
                    fileable_above_content = ' '.join(fileable_above_links) if fileable_above_links else ""
                    fileable_above_tags = [tags_map[tag_id] for tag_id in source_tag_ids if tag_id in tags_map]  # Keep for backward compatibility
                    
                    # Build tagged snippets
                    unique_snippets = set()
                    for annotation in all_annotations:
                        if (annotation.target_type == 'tag' and annotation.source_type == 'ps' and 
                            annotation.target_id == current_tag.id):
                            ps_obj = ps_objects_map.get(annotation.source_id)
                            if ps_obj:
                                ps_text = ps_obj.content_text or ""
                                if ps_text and annotation.start_offset is not None and annotation.end_offset is not None:
                                    snippet = ps_text[annotation.start_offset:annotation.end_offset]
                                    if snippet not in unique_snippets:
                                        unique_snippets.add(snippet)
                                        tagged_snippets.append({'snippet': snippet})
                    
                except Tag.DoesNotExist:
                    pass
            
            # OPTIMIZATION: Prefetch annotations for QU results efficiently
            qu_annotations_map = {}
            qu_tags_map = {}
            
            if qu_queryset.exists():
                # Get all QU IDs
                qu_ids = list(qu_queryset.values_list('id', flat=True))
                
                # Get all QU annotations in one query
                qu_annotations = UnifiedAnnotation.objects.filter(
                    source_type='qu', 
                    source_id__in=qu_ids
                ).order_by('source_id', 'start_offset')
                
                # Collect all target tag IDs from QU annotations
                qu_target_tag_ids = set()
                for annotation in qu_annotations:
                    if annotation.target_type == 'tag' and annotation.target_id:
                        qu_target_tag_ids.add(annotation.target_id)
                
                # Fetch all QU-related tags in one query
                if qu_target_tag_ids:
                    qu_tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=qu_target_tag_ids)}
                
                # Group annotations by QU ID
                for annotation in qu_annotations:
                    if annotation.source_id not in qu_annotations_map:
                        qu_annotations_map[annotation.source_id] = []
                    qu_annotations_map[annotation.source_id].append(annotation)
            
                # OPTIMIZATION: Add prefetched annotations to QU objects to avoid N+1 in admin display methods
                for qu_obj in qu_queryset:
                    qu_obj._prefetched_annotations = qu_annotations_map.get(qu_obj.id, [])
            
            # OPTIMIZATION: Pre-render QU results to avoid N+1 queries in template
            
            # OPTIMIZATION: Pre-render Tag results to avoid N+1 queries
            tag_results_rendered = []
            for tag_obj in tag_queryset:
                # Pre-render name_hyperlink
                search_url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={tag_obj.id}'
                color = tag_obj.rgb if tag_obj.rgb else '#666666'
                name_html = f'<a href="{search_url}" target="_blank" style="color: {color}; font-weight: bold; text-decoration: underline;">{tag_obj.name}</a>'
                
                # Pre-render fileable_under_display (simplified)
                fileable_under_content = tag_obj.fileable_under or ''
                if fileable_under_content:
                    fileable_html = f'<div class="field-fileable_under_display"><div class="hyperlinks-row">{fileable_under_content}</div></div>'
                else:
                    fileable_html = '<div class="field-fileable_under_display"><div class="hyperlinks-row"><em>No content</em></div></div>'
                
                # Pre-render rgb_display
                rgb_html = f'<div class="rgb-display" style="display: inline-block; width: 20px; height: 20px; background-color: {color}; border: 1px solid #ccc; border-radius: 3px;"></div>'
                
                tag_results_rendered.append({
                    'object': tag_obj,
                    'name_hyperlink': mark_safe(name_html),
                    'fileable_under_display': mark_safe(fileable_html),
                    'rgb_display': mark_safe(rgb_html),
                    'url': tag_obj.url or ''
                })
            
            qu_results_rendered = []
            for qu_obj in qu_queryset:
                # Pre-render name_with_links using prefetched data
                qu_change_url = reverse('admin:core_qu_change', args=[qu_obj.id])
                header_html = (
                    f'<div class="qu-name-header" style="display: flex; align-items: center; justify-content: flex-start; gap: 10px;">'
                    f'  <div class="qu-name"><a href="{qu_change_url}">{qu_obj.name}</a></div>'
                    f'  <div class="qu-name-actions" style="display: inline-flex; gap: 6px;">'
                    f'    <button type="button" onclick="event.preventDefault(); event.stopPropagation(); showAddOptions(\'{qu_obj.id}\')" '
                    f'            title="Add" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: inline-flex; align-items: center; justify-content: center; font-weight: bold;">+</button>'
                    f'    <button type="button" onclick="event.preventDefault(); event.stopPropagation(); quUnifiedRemoveOptions(\'{qu_obj.id}\')" '
                    f'            title="Remove" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: inline-flex; align-items: center; justify-content: center; font-weight: bold;">-</button>'
                    f'  </div>'
                    f'</div>'
                )
                
                # Use prefetched annotations if available
                annotations = qu_annotations_map.get(qu_obj.id, [])
                
                # Build grouped links by RGB color using prefetched data
                color_to_links = {}
                for annotation in annotations:
                    if annotation.target_type == 'tag' and annotation.target_id:
                        tag_obj = qu_tags_map.get(annotation.target_id)
                        if tag_obj:
                            color = tag_obj.rgb if tag_obj.rgb else '#666666'
                            url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={tag_obj.id}'
                            link_html = f'<a href="{url}" target="_blank" class="content-hyperlink" style="color: {color}; font-weight: bold; text-decoration: underline;">{tag_obj.name}</a>'
                            color_to_links.setdefault(color, []).append(link_html)
                
                # Render color groups
                groups_html_parts = []
                for color, links in color_to_links.items():
                    group_html = (
                        f'<div class="qu-link-group" style="display: inline-flex; align-items: center; gap: 6px; margin-right: 12px; margin-top: 6px; white-space: nowrap;">'
                        f'<span class="qu-link-items">{", ".join(links)}</span>'
                        f'</div>'
                    )
                    groups_html_parts.append(group_html)
                
                groups_container = '<div class="qu-name-links" style="display: block; margin-top: 6px;">' + ''.join(groups_html_parts) + '</div>' if groups_html_parts else ''
                
                # Pre-render answer_toggle using the special toggle system
                answer_content = qu_obj.answer or ''
                if not answer_content:
                    answer_html = '-'
                else:
                    # Use the same logic as QU admin but with prefetched data
                    # Clean answer content (remove #Tags section)
                    import re
                    clean_answer = re.sub(r'\n#Tags:.*$', '', answer_content, flags=re.DOTALL)
                    clean_answer = re.sub(r'#Tags:.*$', '', clean_answer, flags=re.DOTALL)
                    clean_answer = re.sub(r'\n\s*\n', '\n', clean_answer)
                    
                    # Check if text has #Header: format for toggle
                    has_toggle_format = '#' in clean_answer and ':' in clean_answer
                    
                    if not has_toggle_format:
                        # No toggle format - display as plain text
                        answer_html = f'<div class="field-answer_toggle">{clean_answer}</div>'
                    else:
                        # Parse #Header: patterns and create toggle buttons
                        pattern = r'#([^:]+):(.*?)(?=#|$)'
                        matches = re.findall(pattern, clean_answer, re.DOTALL)
                        
                        if matches:
                            html_parts = []
                            for i, (header, content) in enumerate(matches):
                                header = header.strip()
                                content = content.strip()
                                # Convert newlines to <br> tags so they survive HTML attribute storage
                                # This preserves line breaks from SQL cells and other content with actual \n characters
                                content = content.replace('\n', '<br>')
                                html_parts.append(f'<div class="qu-toggle-header" data-qu-id="{qu_obj.id}" data-section="answer" data-index="{i}" data-content="{content}">{header}</div>')
                            
                            html_parts_str = "".join(html_parts)
                            answer_html = f'<div class="toggle-group"><div class="qu-toggle-headers">{html_parts_str}</div></div>'
                        else:
                            answer_html = f'<div class="field-answer_toggle">{clean_answer}</div>'
                
                qu_results_rendered.append({
                    'object': qu_obj,
                    'name_with_links': mark_safe(header_html + groups_container),
                    'answer_toggle': mark_safe(answer_html)
                })
            
            # Create context for template with pre-rendered results
            context = {
                'search_pattern': search_pattern,
                'table_name': table_name,
                'code': code,
                'tag_results': tag_queryset,
                'tag_results_rendered': tag_results_rendered,  # Pre-rendered tag results
                'qu_results': qu_queryset,
                'qu_results_rendered': qu_results_rendered,  # Pre-rendered QU results
                'tag_count': tag_queryset.count(),
                'qu_count': qu_queryset.count(),
                'total_count': tag_queryset.count() + qu_queryset.count(),
                'tag_admin': TagAdmin(Tag, admin.site),  # Pass Tag admin instance
                'qu_admin': QUAdmin(QU, admin.site),  # Pass QU admin instance
                'current_tag': current_tag,
                'fileable_under_content': fileable_under_content,
                'fileable_above_content': fileable_above_content if 'fileable_above_content' in locals() else "",
                'fileable_above_tags': fileable_above_tags,
                'tagged_snippets': tagged_snippets if 'tagged_snippets' in locals() else [],
                # Pass prefetched annotations and tags to avoid N+1 queries in template
                'qu_annotations_map': qu_annotations_map,
                'qu_tags_map': qu_tags_map,
            }
            
            # Render the search results template
            html = render_to_string('admin/core/hyperlink_search_results.html', context, request=request)
            return HttpResponse(html)
            
        except Exception as e:
            logger.error(f"Error in search_by_hyperlink: {str(e)}")
            return HttpResponse(f"Error: {str(e)}", status=500)

    def search_by_hyperlink_preview(self, request):
        """Lightweight preview for hovering in hxfilter-with-tags"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"Hyperlink preview called with params: {request.GET}")

        try:
            # Get search parameters
            table_name = request.GET.get('table', '')
            code = request.GET.get('code', '')
            
            if table_name.lower() != 'tag' or not code:
                return HttpResponse('<div class="preview-error">Invalid parameters</div>')
            
            from core.models import Tag, UnifiedAnnotation, QU
            from core.admin.tag.admin import TagAdmin
            from core.admin.qu.admin import QUAdmin
            
            try:
                current_tag = Tag.objects.get(id=code)
            except Tag.DoesNotExist:
                return HttpResponse('<div class="preview-error">Tag not found</div>')
            
            # Get fileable-under content
            fileable_under_annotations = UnifiedAnnotation.objects.filter(
                source_type='tag',
                source_id=current_tag.id,
                target_type='tag'
            ).order_by('start_offset')
            
            # Get target tag IDs and fetch Tag objects in one query
            target_tag_ids = list(fileable_under_annotations.values_list('target_id', flat=True))
            target_tags_map = {}
            if target_tag_ids:
                target_tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=target_tag_ids)}
            
            # Build colored hyperlinks from annotations
            fileable_under_links = []
            for annotation in fileable_under_annotations:
                target_obj = target_tags_map.get(annotation.target_id)
                if target_obj:
                    color = target_obj.rgb if target_obj.rgb else '#666666'
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_obj.id}'
                    link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{target_obj.name}</a>'
                    fileable_under_links.append(link_html)
            
            fileable_under_content = ' '.join(fileable_under_links) if fileable_under_links else ""
            
            # Get fileable-above tags
            fileable_above_annotations = UnifiedAnnotation.objects.filter(
                target_type='tag',
                target_id=current_tag.id,
                source_type='tag'
            )
            
            source_tag_ids = list(fileable_above_annotations.values_list('source_id', flat=True))
            fileable_above_tags = []
            if source_tag_ids:
                fileable_above_tags = Tag.objects.filter(id__in=source_tag_ids)
            
            # Get QU results
            annotated_qu_ids = UnifiedAnnotation.objects.filter(
                target_type='tag', target_id=current_tag.id, source_type='qu'
            ).values_list('source_id', flat=True).distinct()
            qu_queryset = QU.objects.filter(id__in=annotated_qu_ids)
            
            # Get tag admin edit URL
            tag_admin_url = reverse('admin:core_tag_change', args=[current_tag.id])
            
            # Get the tag's external URL field (if exists)
            tag_external_url = current_tag.url if hasattr(current_tag, 'url') and current_tag.url else None
            
            # Create lightweight context for preview
            context = {
                'current_tag': current_tag,
                'tag_admin_url': tag_admin_url,
                'tag_external_url': tag_external_url,
                'fileable_under_content': fileable_under_content,
                'fileable_above_tags': fileable_above_tags,
                'qu_results': qu_queryset,
                'qu_count': qu_queryset.count(),
                'qu_admin': QUAdmin(QU, admin.site),
            }
            
            # Render the preview template
            html = render_to_string('admin/core/hyperlink_preview.html', context, request=request)
            return HttpResponse(html)
            
        except Exception as e:
            logger.error(f"Error in search_by_hyperlink_preview: {str(e)}")
            return HttpResponse(f'<div class="preview-error">Error: {str(e)}</div>', status=500)

    def search_by_hyperlink_visualization_preview(self, request, tag_id=None):
        """Enhanced hyperlink preview with visualization showing grandparents, grandchildren, and connections"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"Hyperlink visualization preview called with tag_id: {tag_id}, params: {request.GET}")

        try:
            # Get tag_id from URL parameter, fallback to query parameter for backward compatibility
            code = tag_id or request.GET.get('code', '')

            if not code:
                return HttpResponse('<div class="preview-error">Invalid parameters</div>')

            from core.models import Tag
            from core.services.visualization_service import VisualizationService

            try:
                current_tag = Tag.objects.get(id=code)
            except Tag.DoesNotExist:
                return HttpResponse('<div class="preview-error">Tag not found</div>')

            # Get visualization data using the new service method
            visualization_service = VisualizationService()
            viz_data = visualization_service.get_hyperlink_preview_visualization_data(code)

            if not viz_data.get('success'):
                return HttpResponse(f'<div class="preview-error">Error loading visualization: {viz_data.get("error", "Unknown error")}</div>')

            # Get tag admin edit URL
            tag_admin_url = reverse('admin:core_tag_change', args=[current_tag.id])

            # Get the tag's external URL field (if exists)
            tag_external_url = current_tag.url if hasattr(current_tag, 'url') and current_tag.url else None

            # Serialize visualization data as JSON
            import json
            context = {
                'current_tag': current_tag,
                'tag_admin_url': tag_admin_url,
                'tag_external_url': tag_external_url,
                'visualization_data': json.dumps(viz_data),
                'root_tag_id': viz_data.get('root_tag_id'),
                'total_tags': viz_data.get('total_tags', 0),
                'total_connections': viz_data.get('total_connections', 0),
            }

            # Render the visualization preview template
            html = render_to_string('admin/core/hyperlink_visualization_preview.html', context, request=request)
            return HttpResponse(html)

        except Exception as e:
            logger.error(f"Error in search_by_hyperlink_visualization_preview: {str(e)}")
            return HttpResponse(f'<div class="preview-error">Error: {str(e)}</div>', status=500)



    def name_display_optimized(self, obj, annotations_map=None, tags_map=None):
        """Optimized version of name_display that uses prefetched annotations and tags"""
        from django.utils.safestring import mark_safe
        from django.utils.html import escape
        
        name = obj.name or f"PS {obj.pk}"
        # Render two-line display: first line Author, second line italic Title + numbers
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
        
        # OPTIMIZATION: Use prefetched annotations if available
        if annotations_map and obj.id in annotations_map:
            annotations = [ann for ann in annotations_map[obj.id] if ann.target_type == 'tag']
        else:
            # Fallback to original method
            return self.name_display(obj)
        
        # Create hyperlinks HTML below the name from standoff annotations
        names_html = ''
        if annotations:
            # Group hyperlinks by RGB color and deduplicate by name
            color_groups = {}
            seen_names = set()
            
            for annotation in annotations:
                target_tag_id = annotation.target_id
                target_tag_name = annotation.target_name
                
                if target_tag_name and target_tag_name not in seen_names:
                    seen_names.add(target_tag_name)
                    
                    # OPTIMIZATION: Use prefetched tag object if available
                    color = '#666666'  # Default color
                    if tags_map and target_tag_id in tags_map:
                        tag_obj = tags_map[target_tag_id]
                        color = tag_obj.rgb if tag_obj.rgb else '#666666'
                    
                    if color not in color_groups:
                        color_groups[color] = []
                    color_groups[color].append({
                        'name': target_tag_name,
                        'id': target_tag_id,
                        'color': color
                    })
            
            # Build hyperlinks HTML grouped by color
            for color, tags in color_groups.items():
                color_line = '<div class="color-line" style="margin-bottom: 2px;">'
                for tag_info in tags:
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={tag_info["id"]}'
                    color_line += f'<a href="{url}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{escape(tag_info["name"])}" data-code="{tag_info["id"]}" style="color: {color}; font-weight: bold; text-decoration: underline; margin-right: 4px;">{escape(tag_info["name"])}</a>'
                color_line += '</div>'
                names_html += color_line
        
        # Combine name and hyperlinks
        result = f'<div class="name-cell-with-controls"><div class="ps-name-hover" data-ps-name="{escape(name)}">{line1}<br>{line2}</div>{names_html}</div>'
        return mark_safe(result)

    def annotated_text_preview_optimized(self, obj, annotations_map=None):
        """Optimized version of annotated_text_preview that uses prefetched annotations"""
        from django.utils.html import escape
        from django.utils.safestring import mark_safe
        
        content_text = obj.content_text or ''
        
        # OPTIMIZATION: Use prefetched annotations if available
        if annotations_map and obj.id in annotations_map:
            annotations = annotations_map[obj.id]
        else:
            # Fallback to original method
            return self.annotated_text_preview(obj)
        
        if not annotations:
            return escape(content_text[:200] + '...' if len(content_text) > 200 else content_text)
        
        # Build annotated HTML with proper overlapping annotation handling
        annotated_html = content_text
        offset_adjustment = 0
        
        for annotation in annotations:
            start = annotation.start_offset + offset_adjustment
            end = annotation.end_offset + offset_adjustment
            
            if start < len(annotated_html) and end <= len(annotated_html):
                snippet = annotated_html[start:end]
                target_name = annotation.target_name or 'Unknown'
                target_id = annotation.target_id or ''
                
                # Create hyperlink
                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={target_id}'
                hyperlink = f'<a href="{url}" target="_blank" class="content-hyperlink inline-hyperlink" data-code="{target_id}" style="color: #007bff; font-weight: bold; text-decoration: underline;">{escape(snippet)}</a>'
                
                # Replace the text with hyperlink
                annotated_html = annotated_html[:start] + hyperlink + annotated_html[end:]
                offset_adjustment += len(hyperlink) - (end - start)
        
        # Truncate if too long
        if len(annotated_html) > 500:
            annotated_html = annotated_html[:500] + '...'
        
        # Mark as safe HTML to prevent escaping
        return mark_safe(annotated_html)

    def save_inline(self, request):
        """Save inline edits via AJAX"""
        from django.http import JsonResponse
        from django.views.decorators.csrf import csrf_exempt
        from django.utils.decorators import method_decorator
        import json
        import logging

        logger = logging.getLogger(__name__)
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'error': 'Only POST requests allowed'})
        
        try:
            # Parse JSON data
            data = json.loads(request.body)
            ps_id = data.get('ps_id')
            field = data.get('field')
            value = data.get('value')
            
            logger.info(f"Saving inline edit: PS {ps_id}, field {field}")
            
            # Validate parameters
            if not all([ps_id, field, value is not None]):
                return JsonResponse({'success': False, 'error': 'Missing required parameters'})
            
            # Get the PS object
            try:
                ps_obj = self.model.objects.get(id=ps_id)
            except self.model.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'PS object not found'})
            
            # Update the field
            if field == 'content_text':
                ps_obj.content_text = value
                ps_obj.save()
                
                # Process the content_text to show hyperlinks properly (same as detect broken hyperlinks)
                ps_admin = PSAdmin(PS, self.admin_site)
                text_with_links, object_names = ps_admin._parse_hyperlinks(ps_obj.content_text, 'ps')
                
                # Add inline-hyperlink class to content-hyperlink spans for hover functionality
                import re
                text_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', text_with_links)
                
                # Add object-id attributes to spans for matching
                for obj_info in object_names:
                    if obj_info.get('code'):
                        # Find spans that contain this object and add the data attribute
                        pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                        def replace_with_code(match):
                            span_content = match.group(1)
                            if span_content == obj_info['snippet']:
                                return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj_info["code"]}">{span_content}</span>'
                            return match.group(0)
                        text_with_links = re.sub(pattern, replace_with_code, text_with_links)
                
                # Clean the content while preserving line breaks
                text_with_links = text_with_links.strip()  # Remove leading/trailing whitespace
                text_with_links = re.sub(r'[ \t]+', ' ', text_with_links)  # Replace multiple spaces/tabs with single space
                
                names_html = ''
                if object_names:
                    # Group hyperlinks by RGB color and deduplicate by name
                    color_groups = {}
                    seen_names = set()
                    
                    for obj_info in object_names:
                        rgb = obj_info['rgb']
                        name = obj_info['name']
                        
                        # Skip if we've already seen this name (deduplication)
                        if name in seen_names:
                            continue
                        seen_names.add(name)
                        
                        if rgb not in color_groups:
                            color_groups[rgb] = []
                        color_groups[rgb].append(obj_info)
                    
                    # Create HTML for each color group
                    color_lines = []
                    for rgb, objects in color_groups.items():
                        color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                            f'<span class="hyperlink-span" style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: inherit !important; text-decoration: inherit !important; margin-left: 2px;">{n["name"]}</a></span>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    
                    names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                
                # Create the content HTML
                content_html = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
                
                return JsonResponse({
                    'success': True,
                    'html': content_html
                })
            else:
                return JsonResponse({'success': False, 'error': 'Invalid field'})
                
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON'})
        except Exception as e:
            logger.error(f"Error in save_inline: {str(e)}")
            return JsonResponse({'success': False, 'error': str(e)})

    def popup_search(self, request):
        """Handle popup search with three-table view using admin list views"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        from django.core.paginator import Paginator
        from django.db.models import Q
        from django.contrib.admin.views.main import ChangeList
        import logging

        logger = logging.getLogger(__name__)
        
        try:
            # Get search parameters
            search_query = request.GET.get('q', '')
            page_number = request.GET.get('p', 1)
            
            if not search_query:
                return HttpResponse("No search query provided", status=400)
            
            # Extract tag object ID from search query (e.g., "Tag_123" -> "123")
            if search_query.startswith('Tag_'):
                tag_code = search_query[4:]  # Remove "Tag_" prefix
            else:
                tag_code = search_query
            
            # Get the tag to find its name
            try:
                tag = Tag.objects.get(code=tag_code)
                tag_name = tag.name
            except Tag.DoesNotExist:
                tag_name = f"Tag_{tag_code}"
            
            # Create admin instances
            ps_admin = PSAdmin(PS, admin_site)
            tag_admin = TagAdmin(Tag, admin_site)
            qu_admin = QUAdmin(QU, admin_site)
            
            # Create modified requests for each admin using request factory
            from django.test import RequestFactory
            
            factory = RequestFactory()
            
            ps_request = factory.get(f'?q={search_query}')
            ps_request.user = request.user
            
            tag_request = factory.get(f'?q={tag_name}')
            tag_request.user = request.user
            
            qu_request = factory.get(f'?q={search_query}')
            qu_request.user = request.user
            
            # Get querysets directly from admin classes
            ps_results = ps_admin.get_queryset(ps_request)
            if search_query:
                ps_results = ps_admin.get_search_results(ps_request, ps_results, search_query)[0]
            ps_count = ps_results.count()
            
            tag_results = tag_admin.get_queryset(tag_request)
            if tag_name:
                tag_results = tag_admin.get_search_results(tag_request, tag_results, tag_name)[0]
            tag_count = tag_results.count()
            
            qu_results = qu_admin.get_queryset(qu_request)
            if search_query:
                qu_results = qu_admin.get_search_results(qu_request, qu_results, search_query)[0]
            qu_count = qu_results.count()
            
            # Pre-process PS results with admin display methods
            ps_display_data = []
            for ps in ps_results:
                ps_display_data.append({
                    'id': ps.id,
                    'name': ps.name,
                    'name_display': ps_admin.name_display(ps),
                    'clean_text_preview': ps_admin.clean_text_preview(ps),
                    'translations_toggle': ps_admin.translations_toggle(ps),
                })
            
            # Pre-process Tag results with admin display methods
            tag_display_data = []
            for tag in tag_results:
                tag_display_data.append({
                    'id': tag.id,
                    'code': '',
                    'name': tag.name,
                    'fileable_under_display': tag_admin.fileable_under_display(tag),
                    'rgb': tag.rgb,
                })
            
            # Pre-process QU results with admin display methods
            qu_display_data = []
            for qu in qu_results:
                qu_display_data.append({
                    'id': qu.id,
                    'name': qu.name,
                    'answer_preview': qu_admin.answer_preview(qu),
                })
            
            # Create context with pre-processed data and admin site context
            context = {
                'tag_name': tag_name,
                'tag_code': tag_code,
                'ps_results': ps_display_data,
                'ps_count': ps_count,
                'tag_results': tag_display_data,
                'tag_count': tag_count,
                'qu_results': qu_display_data,
                'qu_count': qu_count,
            }
            
            # Add admin site context
            context.update(admin_site.each_context(request))
            
            # Render the popup search template
            html = render_to_string('admin/core/popup_search_results.html', context, request=request)
            return HttpResponse(html)
            
        except Exception as e:
            logger.error(f"Error in popup_search: {str(e)}")
            return HttpResponse(f"Error: {str(e)}", status=500)




    def save_commentary(self, request):
        """Save commentary edits via AJAX - now works with PS2"""
        from django.http import JsonResponse
        from django.views.decorators.csrf import csrf_exempt
        from django.utils.decorators import method_decorator
        from core.models import PS2
        import json
        import logging

        logger = logging.getLogger(__name__)

        if request.method == "POST":
            try:
                # Parse JSON data
                data = json.loads(request.body)
                ps_id = data.get("ps_id")
                content = data.get("content")
                header = data.get("header")

                # Validate parameters
                if not all([ps_id, content is not None]):
                    return JsonResponse({"success": False, "error": "Missing required parameters"})

                # Get the PS object
                try:
                    ps_obj = self.model.objects.get(id=ps_id)
                except self.model.DoesNotExist:
                    return JsonResponse({"success": False, "error": "PS object not found"})

                # Get or create PS2 object
                try:
                    ps2_obj = PS2.objects.get(name=ps_obj.name)
                except PS2.DoesNotExist:
                    ps2_obj = PS2.objects.create(name=ps_obj.name)

                # If we have a header, we need to update the specific section
                if header and ps2_obj.commentaries:
                    # Get current commentaries as text
                    current_commentaries = ps2_obj.get_commentaries_text()
                    
                    # Parse the existing commentaries to find and update the specific section
                    import re
                    pattern = rf'#({re.escape(header)}):(.*?)(?=#|$)'
                    match = re.search(pattern, current_commentaries, re.DOTALL)
                    
                    if match:
                        # Replace the specific section
                        old_section = match.group(0)
                        new_section = f"#{header}: {content}"
                        updated_commentaries = current_commentaries.replace(old_section, new_section)
                    else:
                        # If section not found, append it
                        if current_commentaries.strip():
                            updated_commentaries = current_commentaries + f"\n#{header}: {content}"
                        else:
                            updated_commentaries = f"#{header}: {content}"
                    
                    # Set the updated commentaries as BLOB
                    ps2_obj.set_commentaries_text(updated_commentaries)
                else:
                    # Direct content replacement (fallback)
                    ps2_obj.set_commentaries_text(content)

                ps2_obj.save()

                return JsonResponse({
                    "success": True,
                    "commentary": ps2_obj.get_commentaries_text()
                })

            except json.JSONDecodeError:
                return JsonResponse({"success": False, "error": "Invalid JSON"})
            except Exception as e:
                logger.error(f"Error saving commentary: {str(e)}")
                return JsonResponse({"success": False, "error": str(e)})
        else:
            return JsonResponse({"success": False, "error": "Method not allowed"})

    def get_hyperlink_preview(self, request):
        """Get preview content for hyperlinks"""
        from django.http import JsonResponse
        from core.models import PS, Tag, QU
        import logging

        logger = logging.getLogger(__name__)
        
        try:
            table_name = request.GET.get('table', '').lower()
            code = request.GET.get('code')
            instance = request.GET.get('instance', '')
            snippet = request.GET.get('snippet', '')
            
            if not table_name or not code:
                return JsonResponse({
                    'success': False,
                    'error': 'Missing table or code parameter'
                })
            
            content = ""
            title = ""
            
            if table_name == 'tag':
                try:
                    tag = Tag.objects.get(id=code)
                    title = f"Tag: {tag.name}"
                    content = f"<strong>Fileable Under:</strong> {tag.fileable_under or 'None'}<br>"
                    content += f"<strong>RGB:</strong> {tag.rgb or 'None'}"
                    
                    # Add snippet information if available
                    if snippet:
                        content += f"<br><br><strong>Linked Snippet:</strong><br>"
                        content += f'<span style="background-color: #f0f0f0; padding: 4px 8px; border-radius: 3px; font-family: monospace;">{snippet}</span>'
                        
                except Tag.DoesNotExist:
                    return JsonResponse({
                        'success': False,
                        'error': 'Tag not found'
                    })
                    
            elif table_name == 'ps':
                try:
                    ps = PS.objects.get(id=code)
                    title = f"PS: {ps.name}"
                    
                    # Process content_text with hyperlinks
                    content_text_content = ps.content_text or 'None'
                    if content_text_content != 'None':
                        content_text_processed, content_text_links = self._parse_hyperlinks(content_text_content, 'ps')
                        # Add the linked names below the content
                        if content_text_links:
                            # Group hyperlinks by RGB color
                            color_groups = {}
                            for obj_info in content_text_links:
                                rgb = obj_info['rgb']
                                if rgb not in color_groups:
                                    color_groups[rgb] = []
                                color_groups[rgb].append(obj_info)
                            
                            # Create HTML for each color group
                            color_lines = []
                            for rgb, objects in color_groups.items():
                                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                                    f'<span style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: inherit !important; text-decoration: inherit !important;">{n["name"]}</a></span>' for n in objects
                                ) + '</div>'
                                color_lines.append(color_line)
                            
                            linked_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                            content_text_content = content_text_processed + linked_names_html
                    
                    # Process translations (no hyperlinks)
                    translations_content = ps.get_translations_text() or 'None'
                    if translations_content != 'None':
                        translations_processed, translations_links = self._parse_hyperlinks(translations_content, 'ps')
                        # Add the linked names below the content
                        if translations_links:
                            # Group hyperlinks by RGB color
                            color_groups = {}
                            for obj_info in translations_links:
                                rgb = obj_info['rgb']
                                if rgb not in color_groups:
                                    color_groups[rgb] = []
                                color_groups[rgb].append(obj_info)
                            
                            # Create HTML for each color group
                            color_lines = []
                            for rgb, objects in color_groups.items():
                                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                                    f'<span style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: inherit !important; text-decoration: inherit !important;">{n["name"]}</a></span>' for n in objects
                                ) + '</div>'
                                color_lines.append(color_line)
                            
                            linked_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                            translations_content = translations_processed + linked_names_html
                    
                    content = f"<strong>Content Text:</strong><br>{content_text_content}<br><br>"
                    content += f"<strong>Translations:</strong><br>{translations_content}"
                    
                    # Add snippet information if available
                    if snippet:
                        content += f"<br><br><strong>Linked Snippet:</strong><br>"
                        content += f'<span style="background-color: #f0f0f0; padding: 4px 8px; border-radius: 3px; font-family: monospace;">{snippet}</span>'
                    
                except PS.DoesNotExist:
                    return JsonResponse({
                        'success': False,
                        'error': 'PS not found'
                    })
                    
            elif table_name == 'qu':
                try:
                    qu = QU.objects.get(id=code)
                    title = f"Question: {qu.name}"
                    
                    # Process answer with hyperlinks
                    answer_content = qu.answer or 'None'
                    if answer_content != 'None':
                        answer_processed, answer_links = self._parse_hyperlinks(answer_content, 'qu')
                        # Add the linked names below the content
                        if answer_links:
                            # Group hyperlinks by RGB color
                            color_groups = {}
                            for obj_info in answer_links:
                                rgb = obj_info['rgb']
                                if rgb not in color_groups:
                                    color_groups[rgb] = []
                                color_groups[rgb].append(obj_info)
                            
                            # Create HTML for each color group
                            color_lines = []
                            for rgb, objects in color_groups.items():
                                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                                    f'<span style="color: {n["rgb"]} !important; font-weight: bold; text-decoration: underline; margin-right: 0px; display: inline; word-wrap: break-word; overflow-wrap: break-word; white-space: normal;"><a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: inherit !important; text-decoration: inherit !important;">{n["name"]}</a></span>' for n in objects
                                ) + '</div>'
                                color_lines.append(color_line)
                            
                            linked_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                            answer_content = answer_processed + linked_names_html
                    
                    content = f"<strong>Answer:</strong><br>{answer_content}"
                    
                    # Add snippet information if available
                    if snippet:
                        content += f"<br><br><strong>Linked Snippet:</strong><br>"
                        content += f'<span style="background-color: #f0f0f0; padding: 4px 8px; border-radius: 3px; font-family: monospace;">{snippet}</span>'
                    
                except QU.DoesNotExist:
                    return JsonResponse({
                        'success': False,
                        'error': 'Question not found'
                    })
            else:
                return JsonResponse({
                    'success': False,
                    'error': f'Unknown table: {table_name}'
                })
            
            return JsonResponse({
                'success': True,
                'title': title,
                'content': content
            })
            
        except Exception as e:
            logger.error(f"Error getting hyperlink preview: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Server error: {str(e)}'
            })

    def get_texts_hierarchy(self, request):
        """Get texts hierarchy data for the filter panel"""
        from django.http import JsonResponse
        from django.db.models import Count
        from django.core.cache import cache
        from core.models import PS
        import logging
        
        logger = logging.getLogger(__name__)
        
        try:
            cache_key = 'texts_hierarchy_v2'
            bypass = request.GET.get('bypass_cache') == '1'
            cached = None
            if not bypass:
                try:
                    cached = cache.get(cache_key)
                except Exception:
                    cached = None
            if cached is not None:
                return JsonResponse({'hierarchy': cached})

            # Build hierarchy with aggregation to avoid N+1 queries
            # Normalize languages to canonical names that match UI buttons
            def normalize_lang(value: str) -> str:
                if not value:
                    return ''
                v = value.strip().lower()
                # Greek
                if v == 'greek' or v in {'grc', 'el', 'ell'} or 'greek' in v:
                    return 'Greek'
                # Latin
                if v == 'latin' or v in {'lat', 'la'} or 'latin' in v:
                    return 'Latin'
                # Arabic
                if v == 'arabic' or v in {'ara', 'ar'} or 'arabic' in v:
                    return 'Arabic'
                # Chinese
                if v == 'chinese' or v in {'zh', 'zho', 'chi', 'zh-cn', 'zh-hans', 'zh-hant'} or 'chinese' in v:
                    return 'Chinese'
                # Persian (Farsi)
                if v == 'persian' or v in {'fa', 'fas', 'per', 'farsi'} or 'persian' in v or 'farsi' in v:
                    return 'Persian'
                # Sanskrit
                if v == 'sanskrit' or v in {'sa', 'san'} or 'sanskrit' in v:
                    return 'Sanskrit'
                # Fallback: return capitalized original
                return value.strip().title()

            # Get counts per (lang, author, title)
            def build_texts_hierarchy():
                triplets = (
                    PS.objects
                    .exclude(lang__isnull=True).exclude(lang='')
                    .exclude(author__isnull=True).exclude(author='')
                    .exclude(title__isnull=True).exclude(title='')
                    .values('lang', 'author', 'title')
                    .annotate(count=Count('id'))
                )

                # Get counts per lang
                lang_counts = (
                    PS.objects
                    .exclude(lang__isnull=True).exclude(lang='')
                    .values('lang')
                    .annotate(count=Count('id'))
                )

                # Organize data into the expected structure
                lang_to_authors = {}
                for row in triplets:
                    lang = normalize_lang(row['lang'])
                    author = row['author']
                    title = row['title']
                    title_count = row['count']

                    if lang not in lang_to_authors:
                        lang_to_authors[lang] = {}
                    if author not in lang_to_authors[lang]:
                        lang_to_authors[lang][author] = {
                            'name': author,
                            'count': 0,  # will compute below
                            'titles': []
                        }
                    lang_to_authors[lang][author]['titles'].append({
                        'name': title,
                        'count': title_count,
                    })

                # Compute author counts as sum of their titles
                for lang, authors in lang_to_authors.items():
                    for author, author_data in authors.items():
                        author_data['count'] = sum(t['count'] for t in author_data['titles'])

                # Final hierarchy list
                hierarchy = []
                lang_count_map = {normalize_lang(row['lang']): row['count'] for row in lang_counts}
                for lang, authors in lang_to_authors.items():
                    hierarchy.append({
                        'name': lang,
                        'count': lang_count_map.get(lang, 0),
                        'authors': list(authors.values()),
                    })

                # Sort for stable UI ordering
                hierarchy.sort(key=lambda x: (x['name'] or '').lower())
                for item in hierarchy:
                    item['authors'].sort(key=lambda a: (a['name'] or '').lower())
                    for a in item['authors']:
                        a['titles'].sort(key=lambda t: (t['name'] or '').lower())
                return hierarchy

            # Build hierarchy now
            hierarchy = build_texts_hierarchy()

            # Cache the result for 24 hours; avoid caching empty hierarchy
            if hierarchy:
                try:
                    cache.set(cache_key, hierarchy, timeout=86400)
                except Exception:
                    pass

            return JsonResponse({'hierarchy': hierarchy})
            
        except Exception as e:
            logger.error(f"Error getting texts hierarchy: {e}")
            return JsonResponse({'error': str(e)}, status=500)

    def search_texts(self, request):
        """Search for author-title pairs with autocomplete support"""
        from django.http import JsonResponse
        from django.db.models import Count, Q
        from django.core.paginator import Paginator
        
        author_query = request.GET.get('author', '').strip()
        title_query = request.GET.get('title', '').strip()
        limit = min(int(request.GET.get('limit', 50)), 100)  # Cap at 100 results
        
        if not author_query and not title_query:
            return JsonResponse({'results': []})
        
        # Build query with case-insensitive search
        q_objects = Q()
        if author_query:
            q_objects &= Q(author__icontains=author_query)
        if title_query:
            q_objects &= Q(title__icontains=title_query)
        
        # Get unique author-title pairs with counts
        queryset = (
            PS.objects
            .filter(q_objects)
            .exclude(author__isnull=True).exclude(author='')
            .exclude(title__isnull=True).exclude(title='')
            .values('author', 'title')
            .annotate(count=Count('id'))
            .order_by('author', 'title')
        )[:limit]
        
        results = []
        for item in queryset:
            results.append({
                'author': item['author'],
                'title': item['title'],
                'count': item['count'],
                'display': f"{item['author']} - {item['title']} ({item['count']})"
            })
        
        return JsonResponse({'results': results})

    def get_tag_hierarchy(self, request):
        """Build tag hierarchy for the filter panel using Tag-only data and cache."""
        from django.http import JsonResponse
        from core.services.tag_service import TagService
        import logging
        
        logger = logging.getLogger(__name__)
        
        try:
            service = TagService()
            result = service.get_tag_hierarchy()
            if not result.get('success'):
                return JsonResponse({'error': result.get('error', 'Unknown error')}, status=500)
            json_response = JsonResponse({
                'hierarchy': result['hierarchy'],
                'total_tags': result['total_tags']
            })
            json_response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            json_response['Pragma'] = 'no-cache'
            json_response['Expires'] = '0'
            return json_response
            
            # Also include orphaned tags (no relationships at all)
            for tag_id in all_tags_dict.keys():
                if tag_id not in parent_child_map and tag_id not in child_parent_map:
                    root_tag_ids.add(tag_id)
            
            # Build hierarchy starting from roots
            root_tags = []
            
            def build_tag_hierarchy(tag_id, depth=0, max_depth=10, visited_in_branch=None):
                """Build hierarchy for a tag, supporting multiple parents"""
                if visited_in_branch is None:
                    visited_in_branch = set()
                
                if depth > max_depth or tag_id in visited_in_branch:
                    # Prevent infinite recursion or circular references
                    return None
                
                tag_data = all_tags_dict.get(tag_id)
                if not tag_data:
                    return None
                
                # Create a copy for this branch
                tag_copy = tag_data.copy()
                tag_copy['children'] = []
                
                # Add children recursively
                if tag_id in parent_child_map:
                    for child_id in parent_child_map[tag_id]:
                        # Create a new visited set for this branch to allow multiple parents
                        # Don't add current tag_id to visited set yet - add it when we recurse
                        new_visited = visited_in_branch.copy()
                        new_visited.add(tag_id)  # Add current tag to prevent circular refs
                        child_hierarchy = build_tag_hierarchy(child_id, depth + 1, max_depth, new_visited)
                        if child_hierarchy:
                            tag_copy['children'].append(child_hierarchy)
                
                return tag_copy
            
            # Build hierarchy for each root tag
            for root_id in root_tag_ids:
                root_hierarchy = build_tag_hierarchy(root_id)
                if root_hierarchy:
                    root_tags.append(root_hierarchy)
            
            # Sort hierarchy by name
            def sort_hierarchy(items):
                items.sort(key=lambda x: x['name'].lower())
                for item in items:
                    if item['children']:
                        sort_hierarchy(item['children'])
            
            sort_hierarchy(root_tags)
            
            logger.info(f"Root tags in hierarchy: {len(root_tags)}")
            logger.info(f"Sample root tags: {[tag['name'] for tag in root_tags[:10]]}")
            
            # Verify all tags are included
            total_in_hierarchy = len(root_tags)
            for root_tag in root_tags:
                total_in_hierarchy += len(root_tag['children'])
            
            logger.info(f"Total tags in hierarchy: {total_in_hierarchy}")
            
            # Cache the hierarchy
            response = root_tags
            
            # First, build a mapping of parent->children relationships
            parent_child_map = {}
            child_parent_map = {}
            
            for tag in all_tags:
                parent_annotations = UnifiedAnnotation.objects.filter(
                    source_type='tag',
                    source_id=tag.id,
                    target_type='tag'
                )
                
                for ann in parent_annotations:
                    parent_tag = ann.get_target_object()
                    if parent_tag is None:
                        continue
                    
                    parent_id = parent_tag.id
                    child_id = tag.id
                    
                    # Build parent->children mapping
                    if parent_id not in parent_child_map:
                        parent_child_map[parent_id] = []
                    parent_child_map[parent_id].append(child_id)
                    
                    # Build child->parents mapping
                    if child_id not in child_parent_map:
                        child_parent_map[child_id] = []
                    child_parent_map[child_id].append(parent_id)
            
            # Build hierarchy with support for multiple parents and arbitrary depth
            # For multiple parents, we need to create separate copies of tags under each parent
            
            # Find root tags (tags that have no parents)
            root_tag_ids = set(all_tags_dict.keys()) - set(child_parent_map.keys())
            
            # Also include orphaned tags (no relationships at all)
            for tag_id in all_tags_dict.keys():
                if tag_id not in parent_child_map and tag_id not in child_parent_map:
                    root_tag_ids.add(tag_id)
            
            # Build hierarchy starting from roots
            root_tags = []
            
            def build_tag_hierarchy(tag_id, depth=0, max_depth=10, visited_in_branch=None):
                """Build hierarchy for a tag, supporting multiple parents"""
                if visited_in_branch is None:
                    visited_in_branch = set()
                
                if depth > max_depth or tag_id in visited_in_branch:
                    # Prevent infinite recursion or circular references
                    return None
                
                tag_data = all_tags_dict.get(tag_id)
                if not tag_data:
                    return None
                
                # Create a copy for this branch
                tag_copy = tag_data.copy()
                tag_copy['children'] = []
                
                # Add children recursively
                if tag_id in parent_child_map:
                    for child_id in parent_child_map[tag_id]:
                        # Create a new visited set for this branch to allow multiple parents
                        # Don't add current tag_id to visited set yet - add it when we recurse
                        new_visited = visited_in_branch.copy()
                        new_visited.add(tag_id)  # Add current tag to prevent circular refs
                        child_hierarchy = build_tag_hierarchy(child_id, depth + 1, max_depth, new_visited)
                        if child_hierarchy:
                            tag_copy['children'].append(child_hierarchy)
                
                return tag_copy
            
            # Build hierarchy for each root tag
            for root_id in root_tag_ids:
                root_hierarchy = build_tag_hierarchy(root_id)
                if root_hierarchy:
                    root_tags.append(root_hierarchy)
            
            # Sort hierarchy by name
            def sort_hierarchy(items):
                items.sort(key=lambda x: x['name'].lower())
                for item in items:
                    if item['children']:
                        sort_hierarchy(item['children'])
            
            sort_hierarchy(root_tags)
            
            logger.info(f"Root tags in hierarchy: {len(root_tags)}")
            logger.info(f"Sample root tags: {[tag['name'] for tag in root_tags[:10]]}")
            
            # Verify all tags are included
            total_in_hierarchy = len(root_tags)
            for root_tag in root_tags:
                total_in_hierarchy += len(root_tag['children'])
            
            logger.info(f"Total tags in hierarchy: {total_in_hierarchy}")
            logger.info(f"Expected total: {all_tags.count()}")
            
            response = {
                'hierarchy': root_tags,
                'total_tags': len(all_tags),
                'debug_info': {
                    'total_tags_in_db': len(all_tags),
                    'root_tags': len(root_tags),
                    'tags_with_occurrences': len(tag_occurrences),
                    'ps_annotations_count': UnifiedAnnotation.objects.filter(target_type='tag').count(),
                }
            }

            # Cache for 24 hours
            try:
                cache.set(cache_key, response, timeout=86400)
            except Exception:
                pass
            
            # Add cache control headers to prevent browser caching
            json_response = JsonResponse(response, safe=False)
            json_response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            json_response['Pragma'] = 'no-cache'
            json_response['Expires'] = '0'
            return json_response
            
        except Exception as e:
            logger.error(f"Error building tag hierarchy: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return JsonResponse({'error': str(e)}, status=500)

    def hxfilter_ps_with_tags(self, request):
        """Unified HTMX filter (FORCED optimized path)."""
        import logging
        logger = logging.getLogger(__name__)
        logger.info("=== ADMIN HXFILTER_PS_WITH_TAGS CALLED ===")
        try:
            from core.admin.ps.optimized_hxfilter import OptimizedHXFilter
            logger.info("Imported OptimizedHXFilter successfully")
            optimized_filter = OptimizedHXFilter(self)
            logger.info("Created OptimizedHXFilter instance")
            result = optimized_filter.hxfilter_ps_with_tags_optimized(request)
            logger.info("Optimized filter completed successfully")
            return result
        except Exception as e:
            logger.error(f"Error in hxfilter_ps_with_tags: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            # Return error response for debugging
            from django.http import HttpResponse
            return HttpResponse(f"ERROR: {e}\n\nTraceback:\n{traceback.format_exc()}", content_type='text/plain')
        
        # Original implementation (fallback)
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        from django.shortcuts import render
        from django.core.paginator import Paginator
        from django.db.models import Q
        from core.models import Tag, UnifiedAnnotation, TagAnnotation
        import logging
        import re

        logger = logging.getLogger(__name__)
        logger.info(f"Unified HTMX filter called with params: {request.GET}")

        try:
            # Get filter parameters
            name_filters = request.GET.getlist('name_filter')
            title_filters = request.GET.getlist('title_filter')
            tag_filters = request.GET.getlist('tag_filter')
            author_title_pairs = request.GET.getlist('author_title_pair')  # format: "Author|||Title"
            author_filters = request.GET.getlist('author_filter')
            page_number = request.GET.get('p', 1)
            
            # Convert author_filter + title_filter combinations to author_title_pairs
            # Only do this if we have both author and title filters AND no existing pairs
            # This prevents issues when unselecting one part of a pair
            if author_filters and title_filters and not author_title_pairs:
                for author_filter in author_filters:
                    for title_filter in title_filters:
                        pair = f"{author_filter}|||{title_filter}"
                        if pair not in author_title_pairs:
                            author_title_pairs.append(pair)
                # Clear the individual filters since they're now pairs
                author_filters = []
                title_filters = []
            
            # If we have pairs, use them for filtering but keep individual filters for optimization
            # The individual filters help with database index usage
            if author_title_pairs:
                # Use pairs for the main filtering logic
                pass  # Pairs will be handled in the filtering section
            elif author_filters and title_filters:
                # If we have individual filters but no pairs, convert them
                for author_filter in author_filters:
                    for title_filter in title_filters:
                        pair = f"{author_filter}|||{title_filter}"
                        if pair not in author_title_pairs:
                            author_title_pairs.append(pair)
            
            # Limit tag filters to prevent timeouts
            if len(tag_filters) > 15:
                tag_filters = tag_filters[:15]
                logger.warning(f"Tag filters limited to 15 to prevent timeout. Original count: {len(tag_filters)}")
            
            logger.info(f"Name filters: {name_filters}")
            logger.info(f"Title filters: {title_filters}")
            logger.info(f"Tag filters: {tag_filters}")
            logger.info(f"Author-title pairs: {author_title_pairs}")
            logger.info(f"Page number: {page_number}")
            logger.info(f"Total filters: {len(name_filters) + len(tag_filters) + len(author_title_pairs)}")
            
            # If no filters, return empty result to avoid scanning full table
            has_filters = bool(name_filters or title_filters or tag_filters or author_title_pairs)
            if not has_filters:
                # Build unique rows for empty-state table (unfiltered page only) with caching and server-side sorting
                try:
                    from django.core.cache import cache
                    
                    # Get sort parameter from request
                    sort_by = request.GET.get('sort', 'author')  # default to author
                    sort_order = request.GET.get('order', 'asc')  # default to ascending
                    
                    # Validate sort column (only allow author and date for performance)
                    if sort_by not in ['author', 'date']:
                        sort_by = 'author'
                    
                    # Validate sort order
                    if sort_order not in ['asc', 'desc']:
                        sort_order = 'asc'
                    
                    # Create cache key that includes sort parameters
                    cache_key = f'ps_unique_rows_table_{sort_by}_{sort_order}'
                    unique_rows = cache.get(cache_key)
                    
                    if unique_rows is None:
                        # Determine sort direction
                        sort_prefix = '' if sort_order == 'asc' else '-'
                        
                        unique_qs = (
                            self.model.objects
                            .exclude(lang__isnull=True).exclude(lang='')
                            .exclude(author__isnull=True).exclude(author='')
                            .exclude(title__isnull=True).exclude(title='')
                            .values('lang', 'author', 'title', 'date', 'source')
                            .order_by(f'{sort_prefix}{sort_by}', 'lang', 'title', 'source')
                            .distinct()
                        )
                        # Safety cap
                        unique_rows = list(unique_qs[:5000])
                        # Cache for 24 hours since this data rarely changes
                        cache.set(cache_key, unique_rows, timeout=86400)
                        logger.info(f"Built and cached {len(unique_rows)} unique rows sorted by {sort_by} {sort_order}")
                    else:
                        logger.info(f"Using cached unique rows: {len(unique_rows)} sorted by {sort_by} {sort_order}")
                except Exception as e:
                    logger.warning(f"Failed to build unique_rows for empty-state: {e}")
                    unique_rows = []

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
                    'list_per_page': int(request.GET.get('_list_per_page', self.list_per_page)),
                    'page_range': [],
                    'current_name_filters': [],
                    'current_tag_filters': [],
                    'unique_rows': unique_rows,
                    'current_sort': sort_by,
                    'current_order': sort_order,
                }
                empty_context.update(self.admin_site.each_context(request))
                if (request.headers.get('HX-Request') == 'true' or request.META.get('HTTP_HX_REQUEST') == 'true') and (request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET')):
                    html = render_to_string('admin/core/ps/filter_results.html', empty_context, request=request)
                    return HttpResponse(html, content_type='text/html; charset=utf-8')
                return render(request, 'admin/core/ps/hxfilter_page.html', empty_context)

            # Get date range parameters from request
            date_from = request.GET.get('date_from', '')
            date_to = request.GET.get('date_to', '')
            
            logger.info(f"Date range filter: from={date_from}, to={date_to}")
            
            # Apply filters directly to queryset with optimized query (defer large text field)
            # Note: PS does not have FK relations for author/title/source; avoid select_related
            queryset = self.model.objects.defer('content_text')
            
            # Apply name filters first (usually more selective) - now filtering by lang field
            if name_filters:
                # Limit name filters to prevent performance issues
                if len(name_filters) > 10:
                    name_filters = name_filters[:10]
                    logger.warning(f"Name filters limited to 10 to prevent timeout. Original count: {len(name_filters)}")
                
                name_query = Q()
                for name_filter in name_filters:
                    name_query = name_query | Q(lang__icontains=name_filter)
                    logger.info(f"Added filter: lang__icontains='{name_filter}'")
                queryset = queryset.filter(name_query)
                logger.info(f"After lang filtering: {queryset.count()} records")
            
            # Apply title filters
            if title_filters:
                # Limit title filters to prevent performance issues
                if len(title_filters) > 10:
                    title_filters = title_filters[:10]
                    logger.warning(f"Title filters limited to 10 to prevent timeout. Original count: {len(title_filters)}")
                
                title_query = Q()
                for title_filter in title_filters:
                    title_query = title_query | Q(title__icontains=title_filter)
                    logger.info(f"Added title filter: title__icontains='{title_filter}'")
                queryset = queryset.filter(title_query)
                # Avoid expensive count here; pagination will compute needed info later
            
            # Apply tag filters using new standoff annotation system (AND semantics)
            if tag_filters and len(tag_filters) > 0:
                # Resolve selected filter tag names to Tag objects
                filter_tags = list(Tag.objects.filter(name__in=tag_filters))
                logger.info(f"Found {len(filter_tags)} tags matching filter names")

                if not filter_tags:
                    # No matching tags for provided names -> no results
                    queryset = queryset.none()
                else:
                    # Batch query child relationships for all selected parent tags
                    parent_ids = [t.id for t in filter_tags]
                    parent_to_tag_ids = {pid: {pid} for pid in parent_ids}  # include parent itself

                    child_annotations = UnifiedAnnotation.objects.filter(
                        target_id__in=parent_ids,
                        target_type='tag',
                        source_type='tag'
                    )

                    # Map: parent (target_id) -> set of tag ids (parent + children)
                    for annotation in child_annotations:
                        # Avoid N+1 queries by using source_id directly instead of get_source_object()
                        if annotation.target_type == 'tag':
                            parent_set = parent_to_tag_ids.get(annotation.target_id)
                            if parent_set is not None:
                                parent_set.add(annotation.source_id)
                                logger.info(
                                    f"Added child tag id {annotation.source_id} for parent id {annotation.target_id}"
                                )

                    # For OR logic: collect PS ids for each parent group, then union
                    ps_ids_union = set()
                    for parent in filter_tags:
                        tag_ids_for_parent = parent_to_tag_ids.get(parent.id, {parent.id})
                        ps_ids_for_parent = set(
                            UnifiedAnnotation.objects.filter(
                                target_type='tag',
                                target_id__in=list(tag_ids_for_parent),
                                source_type='ps'
                            ).values_list('source_id', flat=True).distinct()
                        )
                        
                        # Union all PS IDs (OR logic for tag hierarchy)
                        ps_ids_union |= ps_ids_for_parent
                        logger.info(f"Parent '{parent.name}' with {len(tag_ids_for_parent)} tags found {len(ps_ids_for_parent)} PS records")

                    if ps_ids_union:
                        queryset = queryset.filter(id__in=list(ps_ids_union))
                    else:
                        queryset = queryset.none()

                    logger.info(f"After tag filtering (OR): {queryset.count()} records")
            
            # Apply author-title pair filters (OR of AND pairs)
            if author_title_pairs:
                import time
                start_time = time.time()
                pair_query = Q()
                limited_pairs = author_title_pairs[:10]
                for pair in limited_pairs:
                    try:
                        author_val, title_val = pair.split('|||', 2)[0:2]
                    except ValueError:
                        continue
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
                if pair_query:
                    queryset = queryset.filter(pair_query)
                filter_time = time.time() - start_time
                logger.info(f"Author-title pair filtering took {filter_time:.3f} seconds")
                # Avoid expensive count here; pagination will compute needed info later
            
            # Apply date range filtering with proper chronological logic
            if date_from or date_to:
                import time as time_module
                date_filter_start = time_module.time()
                
                # Get all records and filter in Python for complex date logic
                all_records = list(queryset)
                filtered_records = []
                
                for record in all_records:
                    if self._record_matches_date_range(record, date_from, date_to):
                        filtered_records.append(record)
                
                # Convert back to queryset using IDs
                if filtered_records:
                    filtered_ids = [record.id for record in filtered_records]
                    queryset = queryset.filter(id__in=filtered_ids)
                else:
                    # No matches, return empty queryset
                    queryset = queryset.none()
                
                date_filter_time = time_module.time() - date_filter_start
                logger.info(f"Date range filtering took {date_filter_time:.3f} seconds, found {len(filtered_records)} records")
            
            # Apply ordering with numeric sorting for passage numbers
            import time as time_module
            order_start = time_module.time()
            from django.db.models.functions import Cast
            from django.db.models import IntegerField
            # Use database index for filtering, then apply custom sorting
            # This maintains performance while fixing the 1.1.1 vs 1.1.10 issue
            # Use standard ordering: author, title, passage numbers
            queryset = queryset.order_by('author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number')
            
            # Get dynamic page size from request
            list_per_page = request.GET.get('_list_per_page', str(self.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.list_per_page
            
            logger.info(f"Using list_per_page: {list_per_page}")
            
            # Use standard database ordering - no custom sorting needed
            # The queryset is already ordered by author, title, passage numbers
            
            # Create pagination from queryset
            from django.core.paginator import Paginator
            paginator = Paginator(queryset, list_per_page)
            page_obj = paginator.get_page(page_number)
            order_time = time_module.time() - order_start
            logger.info(f"Ordering operation took {order_time:.3f} seconds")
            
            # Note: Removed prefetch_related('annotations') since PS no longer has that relation
            
            # Get dynamic page size from request
            list_per_page = request.GET.get('_list_per_page', str(self.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.list_per_page
            
            logger.info(f"Using list_per_page: {list_per_page}")
            
            # Apply custom sorting with date as primary sort and proper range handling
            import time
            sort_start = time.time()
            
            def custom_sort_key(obj):
                """Create a sort key using the new custom sorting logic"""
                from core.models import PS
                return PS.get_sort_key(obj)
            
            # Get all results and sort using custom sorting
            all_results = list(queryset)
            all_results.sort(key=custom_sort_key)
            
            sort_time = time.time() - sort_start
            logger.info(f"Custom sorting took {sort_time:.3f} seconds for {len(all_results)} records")
            
            # Create pagination from sorted results
            from django.core.paginator import Paginator
            paginator = Paginator(all_results, list_per_page)
            page_obj = paginator.get_page(page_number)
            
            # Compute elided page range
            page_range = list(paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1))
            
            # Avoid extra COUNT(*) here; paginator already computed counts
            logger.info(f"Page {page_number} of {paginator.num_pages}")
            logger.info(f"Page object has {len(page_obj.object_list)} items")
            
            # Check if this is a genuine HTMX request with target (define early)
            is_htmx = (request.headers.get('HX-Request') == 'true' or request.META.get('HTTP_HX_REQUEST') == 'true')
            has_hx_target = bool(request.headers.get('HX-Target') or request.META.get('HTTP_HX_TARGET'))
            logger.info(f"HTMX Detection: is_htmx={is_htmx}, has_hx_target={has_hx_target}")
            logger.info(f"HX-Request header: {request.headers.get('HX-Request')}")
            logger.info(f"HX-Target header: {request.headers.get('HX-Target')}")
            
            # Pre-process the objects to include all display features
            process_start = time.time()
            processed_objects = []
            for obj in page_obj.object_list:
                processed_obj = {
                    'id': obj.id,
                    'name': obj.name,
                    'name_display': self.name_display(obj),
                    # Show a lightweight preview for HTMX; full annotated preview otherwise
                    'content_text_preview': (self.content_text_preview(obj) if (is_htmx and has_hx_target) else self.annotated_text_preview(obj)),
                    'translations_toggle': self.translations_toggle(obj),
                    
                    
                }
                processed_objects.append(processed_obj)
            
            process_time = time.time() - process_start
            logger.info(f"Object processing took {process_time:.3f} seconds")
            
            # Create context for template
            context = {
                'cl': {
                    'result_list': processed_objects,
                    'result_count': len(processed_objects),
                    # Show an approximate or page count instead of forcing COUNT(*)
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
                'page_range': page_range,
                # Ensure these are always current for paginator
                'current_name_filters': name_filters,
                'current_tag_filters': tag_filters,
                # Add date range parameters
                'date_from': date_from,
                'date_to': date_to,
            }
            
            # Add admin site context to ensure proper styling
            context.update(self.admin_site.each_context(request))
            
            logger.info(f"Context created with {len(context['cl']['result_list'])} items")
            
            logger.info(f"hxfilter_ps_with_tags detection: is_htmx={is_htmx}, has_hx_target={has_hx_target}, path={request.path}")
            logger.info(f"Headers: {dict(request.headers)}")

            if is_htmx and has_hx_target:
                try:
                    from django.core.cache import cache
                    # Normalize query params for stable cache key
                    qs_items = sorted((k, tuple(sorted(v)) if isinstance(v, list) else v) for k, v in request.GET.lists())
                    cache_key = f"ps_htmx_fragment:{qs_items}"
                    html = cache.get(cache_key)
                    cached = html is not None
                    if html is None:
                        html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                        cache.set(cache_key, html, timeout=60)
                    logger.info(f"HTMX fragment rendered, HTML length: {len(html)} (cached={'yes' if cached else 'no'})")
                    if cached:
                        logger.info(f"Cache hit for key: {cache_key}")
                    else:
                        logger.info(f"Cache miss for key: {cache_key}")
                    response = HttpResponse(html, content_type='text/html; charset=utf-8')
                    response['X-Requested-With'] = 'XMLHttpRequest'
                    return response
                except Exception:
                    html = render_to_string('admin/core/ps/filter_results.html', context, request=request)
                    response = HttpResponse(html, content_type='text/html; charset=utf-8')
                    response['X-Requested-With'] = 'XMLHttpRequest'
                    return response

            # Otherwise, render a full page to avoid quirks mode on refresh/back/forward
            logger.info("Rendering full hxfilter-with-tags page (Standards Mode)")
            # Preload texts hierarchy to avoid client fetch when possible (use lightweight fallback)
            try:
                from django.core.cache import cache
                cached_hierarchy = cache.get('texts_hierarchy_v2')
                if not cached_hierarchy:
                    # Use a lightweight fallback to avoid slow computation on page load
                    cached_hierarchy = [
                        {'name': 'Greek', 'count': 0, 'authors': []},
                        {'name': 'Latin', 'count': 0, 'authors': []},
                        {'name': 'Arabic', 'count': 0, 'authors': []},
                        {'name': 'Chinese', 'count': 0, 'authors': []},
                        {'name': 'Persian', 'count': 0, 'authors': []},
                        {'name': 'Sanskrit', 'count': 0, 'authors': []}
                    ]
                import json
                context['preloaded_texts_hierarchy'] = json.dumps(cached_hierarchy if cached_hierarchy else [])
            except Exception:
                import json
                context['preloaded_texts_hierarchy'] = json.dumps([])
            
            # Add CSRF token explicitly to context
            from django.middleware.csrf import get_token
            csrf_token = get_token(request)
            context['csrf_token'] = csrf_token
            
            # Return the result (caching removed for now to focus on query optimization)
            return render(request, 'admin/core/ps/hxfilter_page.html', context)
        
        except Exception as e:
            logger.error(f"Error in unified HTMX filter: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return HttpResponse(f"Error: {e}", status=500)
    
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

    def hyperlink_options_view(self, request):
        """AJAX view to get hyperlink options for a field"""
        from .views import hyperlink_options_view
        return hyperlink_options_view(request)

    def get_urls(self):
        from django.urls import path
        from core.services.frontend_annotation_service import (
            create_annotation_view,
            remove_annotation_view,
            remove_annotations_view,
            get_annotated_text_view,
            batch_add_annotations_view,
            batch_remove_annotations_view,
        )
        urls = super().get_urls()

        # Separate generic object patterns from specific patterns
        generic_patterns = []
        specific_patterns = []

        for url in urls:
            if hasattr(url, 'pattern') and '<path:object_id>' in str(url.pattern):
                generic_patterns.append(url)
            else:
                specific_patterns.append(url)

        custom_urls = [
            # Filtering
            path('hxfilter/', self.admin_site.admin_view(self.hxfilter_ps), name='core_ps_hxfilter'),
            path('hxfilter-with-tags/', self.admin_site.admin_view(self.hxfilter_ps_with_tags), name='core_ps_hxfilter_with_tags'),
            # Uploaded Corpora
            path('uploaded/', self.admin_site.admin_view(self.uploaded_corpora), name='core_ps_uploaded_corpora'),
            path('uploaded/filter-options/', self.admin_site.admin_view(self.uploaded_corpora_filter_options), name='core_ps_uploaded_corpora_filter_options'),
            # Utilities
            path('get-tag-hierarchy/', self.admin_site.admin_view(self.get_tag_hierarchy), name='core_ps_get_tag_hierarchy'),
            path('get-texts-hierarchy/', self.admin_site.admin_view(self.get_texts_hierarchy), name='core_ps_get_texts_hierarchy'),
            path('search-texts/', self.admin_site.admin_view(self.search_texts), name='core_ps_search_texts'),
            path('hyperlink-options/', self.admin_site.admin_view(self.hyperlink_options_view), name='hyperlink_options'),
            path('search-by-hyperlink/', self.admin_site.admin_view(self.search_by_hyperlink), name='core_ps_search_by_hyperlink'),
            path('popup-search/', self.admin_site.admin_view(self.popup_search), name='core_ps_popup_search'),
            path('save-inline/', self.admin_site.admin_view(self.save_inline), name='core_ps_save_inline'),
            path('save-commentary/', self.admin_site.admin_view(self.save_commentary), name='core_ps_save_commentary'),
            path('get-hyperlink-preview/', self.admin_site.admin_view(self.get_hyperlink_preview), name='core_ps_get_hyperlink_preview'),
            path('search-by-hyperlink-visualization-preview/<int:tag_id>/', self.admin_site.admin_view(self.search_by_hyperlink_visualization_preview), name='core_ps_search_by_hyperlink_visualization_preview'),
            # Annotation API
            path('create-annotation/', self.admin_site.admin_view(create_annotation_view), name='core_ps_create_annotation'),
            path('remove-annotation/', self.admin_site.admin_view(remove_annotation_view), name='core_ps_remove_annotation'),
            path('get-annotated_text/', self.admin_site.admin_view(get_annotated_text_view), name='core_ps_get_annotated_text'),
            path('batch-add-annotations/', self.admin_site.admin_view(batch_add_annotations_view), name='core_ps_batch_add_annotations'),
            path('batch-remove-annotations/', self.admin_site.admin_view(batch_remove_annotations_view), name='core_ps_batch_remove_annotations'),
            path('remove-annotations/', self.admin_site.admin_view(remove_annotations_view), name='core_ps_remove_annotations'),
            path('batch-annotation/', self.admin_site.admin_view(self.batch_annotation_view), name='core_ps_batch_annotation'),
            # Additional API endpoints
            path('get_tag_list/', self.get_tag_list, name='get_tag_list'),
        ]

        # Return: specific patterns + custom URLs + generic patterns
        return specific_patterns + custom_urls + generic_patterns

    def batch_annotation_view(self, request):
        """View for batch annotation management"""
        from django.shortcuts import render
        from core.models import Tag
        
        context = {
            'tags': Tag.objects.all().order_by('name'),
            'title': 'Batch Annotation Management',
        }
        
        return render(request, 'admin/batch_annotation.html', context)

    def get_tag_list(self, request):
        """Return JSON list of all Tag records"""
        from django.http import JsonResponse
        from core.models import Tag
        
        try:
            tags = Tag.objects.all().order_by('name')
            tag_list = []
            for tag in tags:
                tag_list.append({
                    'id': tag.id,
                    'code': '',
                    'name': tag.name,
                    'rgb': tag.rgb or '#666666'
                })
            
            return JsonResponse({
                'success': True,
                'tags': tag_list
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })

    def uploaded_corpora_filter_options(self, request):
        """Return unique values for lang, author, and date for filtering."""
        from django.http import JsonResponse
        from django.core.cache import cache

        # Check cache first
        cache_key = 'ps_uploaded_corpora_filter_options_v2'  # Added v2 to bust old cache
        cached_data = cache.get(cache_key)

        if cached_data is None:
            try:
                # Get unique langs
                langs = list(PS.objects
                           .filter(lang__isnull=False)
                           .exclude(lang='')
                           .values_list('lang', flat=True)
                           .distinct()
                           .order_by('lang'))

                # Get unique authors
                authors = list(PS.objects
                             .filter(author__isnull=False)
                             .exclude(author='')
                             .values_list('author', flat=True)
                             .distinct()
                             .order_by('author'))

                # Get unique dates
                dates = list(PS.objects
                           .filter(date__isnull=False)
                           .exclude(date='')
                           .values_list('date', flat=True)
                           .distinct()
                           .order_by('date'))

                cached_data = {
                    'langs': langs,
                    'authors': authors,
                    'dates': dates
                }
                cache.set(cache_key, cached_data, 3600)  # 1 hour cache

            except Exception as e:
                return JsonResponse({
                    'success': False,
                    'error': str(e)
                })

        return JsonResponse({
            'success': True,
            'langs': cached_data['langs'],
            'authors': cached_data['authors'],
            'dates': cached_data['dates']
        })

    def uploaded_corpora(self, request):
        """Display the uploaded corpora table with unique author/date combinations."""
        from django.core.cache import cache
        from django.shortcuts import render
        import logging
        from collections import defaultdict

        logger = logging.getLogger(__name__)

        try:
            # Get sort parameters
            sort_by = request.GET.get('sort', 'author')
            sort_order = request.GET.get('order', 'asc')

            if sort_by not in ['author', 'date', 'lang']:
                sort_by = 'author'
            if sort_order not in ['asc', 'desc']:
                sort_order = 'asc'

            # Try to get cached data
            cache_key = f'ps_uploaded_corpora_v2_{sort_by}_{sort_order}'  # Added v2 to bust old cache
            cached_data = cache.get(cache_key)

            if cached_data is None:
                # Build unique author-date combinations
                sort_prefix = '' if sort_order == 'asc' else '-'

                unique_qs = (
                    PS.objects
                    .filter(lang__isnull=False).exclude(lang='')
                    .filter(author__isnull=False).exclude(author='')
                    .filter(title__isnull=False).exclude(title='')
                    .values('author', 'date', 'lang')
                    .order_by(f'{sort_prefix}{sort_by}')
                    .distinct()
                )

                # Get all data for popup functionality
                all_data_qs = (
                    PS.objects
                    .filter(lang__isnull=False).exclude(lang='')
                    .filter(author__isnull=False).exclude(author='')
                    .filter(title__isnull=False).exclude(title='')
                    .values('author', 'title', 'source', 'form')
                    .order_by('author', 'title', 'source')
                )

                # Group titles, sources, and forms by author
                author_titles = defaultdict(list)
                for item in all_data_qs:
                    author_titles[item['author']].append({
                        'title': item['title'],
                        'source': item['source'],
                        'form': item['form'] or ''
                    })

                # Remove duplicates within each author
                for author, titles in author_titles.items():
                    seen = set()
                    unique_titles = []
                    for title_info in titles:
                        key = (title_info['title'], title_info['source'], title_info['form'])
                        if key not in seen:
                            seen.add(key)
                            unique_titles.append(title_info)
                    author_titles[author] = unique_titles

                # Safety cap for unique combinations
                unique_rows = list(unique_qs[:5000])
                logger.info(f"Found {len(unique_rows)} unique author-date combinations for uploaded corpora")

                import json
                author_titles_json = json.dumps(dict(author_titles))
                cached_data = {
                    'unique_rows': unique_rows,
                    'author_titles': dict(author_titles),
                    'author_titles_json': author_titles_json
                }
                cache.set(cache_key, cached_data, 86400)  # 24 hours
            else:
                unique_rows = cached_data['unique_rows']
                author_titles = cached_data['author_titles']
                # Handle backward compatibility - generate JSON if not cached
                author_titles_json = cached_data.get('author_titles_json')
                if author_titles_json is None:
                    import json
                    author_titles_json = json.dumps(author_titles)

            context = {
                'unique_rows': unique_rows,
                'author_titles_json': author_titles_json,
                'current_sort': sort_by,
                'current_order': sort_order,
                'title': 'Uploaded Corpora',
            }

            if hasattr(self.admin_site, 'each_context'):
                context.update(self.admin_site.each_context(request))

            return render(request, 'admin/core/ps/uploaded_corpora.html', context)

        except Exception as e:
            logger.error(f"Error in uploaded_corpora view: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return render(request, 'admin/core/ps/uploaded_corpora.html', {
                'error': str(e),
                'title': 'Uploaded Corpora',
            })

