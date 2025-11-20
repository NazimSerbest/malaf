from django.contrib import admin
from django.utils.html import format_html, format_html_join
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
from .models import PS, Tag, QU, ImportExportLog, BatchTagLog, BatchTagCommandLog, UserFavorite, UserActivityLog
import re
import csv
import sys
from core.views import tag_options_view, create_tag_view
from core.admin.views.batch_tag_views import batch_tag_view, batch_tag_preview_view, batch_tag_remove_preview_view, batch_tag_remove_view, batch_tag_tokenize_view, batch_tag_multiple_batch_view, batch_tag_text_filters_view, batch_tag_undo_list_view, batch_tag_undo_view
from core.admin.views.morpheus_tokenize_views import morpheus_greek_tokenize_view, morpheus_latin_tokenize_view, morpheus_status_view
from core.services.batch_tag_service import BatchTagService
from django.core.paginator import Paginator
from django.contrib.admin.views.main import ChangeList
import json
import logging
import unicodedata
import tempfile
import subprocess
from django.conf import settings
from django.core.cache import cache
from .utils.hyperlink_utils import HyperlinkUtils
from .mixins.export_mixin import ExportMixin

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)


class DynPaginationChangeList(ChangeList):
    def __init__(self, request, model, list_display, list_display_links, list_filter, date_hierarchy, search_fields, list_select_related, list_per_page, list_max_show_all, list_editable, model_admin, sortable_by, search_help_text):
        page_param = request.GET.get('_list_per_page', None)
        if page_param is not None and page_param.isdigit():
            # Override list_per_page if present in URL
            # Need to be before super call to be applied on filters
            list_per_page = int(page_param)

        super(DynPaginationChangeList, self).__init__(request, model, list_display, list_display_links, list_filter, date_hierarchy, search_fields, list_select_related, list_per_page, list_max_show_all, list_editable, model_admin, sortable_by, search_help_text)

    def get_filters_params(self, params=None):
        """
        Return all params except IGNORED_PARAMS and '_list_per_page'
        """
        lookup_params = super(DynPaginationChangeList, self).get_filters_params(params)
        if '_list_per_page' in lookup_params:
            del lookup_params['_list_per_page']
        return lookup_params


class AdminDynPaginationMixin:
    def get_changelist(self, request, **kwargs):
        return DynPaginationChangeList
    
    def changelist_view(self, request, extra_context=None):
        """Override changelist_view to handle _list_per_page parameter"""
        
        # Change default number of per page
        page_param = request.GET.get('_list_per_page', str(self.list_per_page))
        if page_param.isdigit():
            # Dynamically set the django admin list size based on query parameter.
            self.list_per_page = int(page_param)
        
        extra_context = extra_context or {}
        # Hide main paginators when any filters are active (name_filter, tag_filter, or content_text_filter)
        has_name_filters = bool(request.GET.getlist('name_filter'))
        has_tag_filters = bool(request.GET.getlist('tag_filter'))
        has_content_text_filter = bool(request.GET.get('content_text_filter'))
        extra_context['show_main_paginator'] = not (has_name_filters or has_tag_filters or has_content_text_filter)
        
        response = super().changelist_view(request, extra_context=extra_context)
        return response

class PSAdmin(AdminDynPaginationMixin, ExportMixin, admin.ModelAdmin):
    list_display = ('name_display', 'content_text_editable', 'form')
    list_filter = ('name', 'form')
    search_fields = ('name', 'content_text')
    list_per_page = 25
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv']
    actions_on_top = True
    ordering = ('date', 'author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number')
    
    # Use custom change list template
    change_list_template = 'admin/core/ps/change_list.html'
    
    class Media:
        css = {
            'all': ('admin/css/ps_admin.css', 'admin/css/ps_hover_preview.css',)
        }
        js = ('admin/js/ps_hover_preview.js', 'admin/js/content_text_selection.js',)
    
    # Make the tagged text column wider
    list_display_links = ('name_display',)
    list_editable = ()
    
    def get_queryset(self, request):
        """Apply custom filters from the filter panel"""
        
        queryset = super().get_queryset(request)
        
        # Apply custom filters
        name_filters = request.GET.getlist('name_filter')  # Get all name_filter values
        content_text_filter = request.GET.get('content_text_filter')
        
        if name_filters:
            # Create OR query for multiple name filters
            name_query = Q()
            for name_filter in name_filters:
                name_query = name_query | Q(name__icontains=name_filter)
            queryset = queryset.filter(name_query)
        
        if content_text_filter:
            queryset = queryset.filter(content_text__icontains=content_text_filter)
        
        return queryset
    
    def changelist_view(self, request, extra_context=None):
        """Override changelist_view to handle PS-specific filters and pagination"""
        # Hide main paginators when any PS-specific filters are active
        has_name_filters = bool(request.GET.getlist('name_filter'))
        has_content_text_filter = bool(request.GET.get('content_text_filter'))
        
        extra_context = extra_context or {}
        extra_context['show_main_paginator'] = not (has_name_filters or has_content_text_filter)
        
        response = super().changelist_view(request, extra_context=extra_context)
        return response
    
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
    

    

    

   

    
    def name_display(self, obj):
        """Display the name with hover preview functionality."""
        from django.utils.html import mark_safe
        return mark_safe(f'<span class="ps-name-hover" data-ps-name="{obj.name}">{obj.name}</span>')
    name_display.short_description = 'Name'
    name_display.admin_order_field = 'date'
    
    def content_text_editable(self, obj):
        """Display clean text with standoff annotations using same structure as hxfilter"""
        from django.utils.safestring import mark_safe
        from django.utils.html import escape
        
        # Get the clean text
        content_text = obj.content_text or ''
        if not content_text:
            return '-'
        
        # Get standoff annotations for this PS using UnifiedAnnotation
        from core.models import UnifiedAnnotation
        annotations = list(UnifiedAnnotation.objects.filter(source_type='ps', source_id=obj.id).order_by('start_offset'))
        
        # Build annotated HTML with proper overlapping annotation handling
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
                    text_segment = escape(content_text[last_pos:pos])
                    if current_annotations:
                        # Create span with all current annotations
                        # Resolve tag codes/names; guard against missing targets
                        tag_codes = []
                        tag_names = []
                        for ann in current_annotations:
                            tgt = ann.get_target_object()
                            if tgt and hasattr(tgt, 'code'):
                                tag_codes.append(tgt.code)
                                tag_names.append(ann.target_name or tgt.name)
                        annotation_ids = [str(ann.id) for ann in current_annotations]
                        
                        span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}">{text_segment}</span>'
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
                text_segment = escape(content_text[last_pos:])
                if current_annotations:
                    # Create span with all current annotations (fallback when text continues after last boundary)
                    tag_codes = []
                    for ann in current_annotations:
                        tgt = ann.get_target_object()
                        if tgt and hasattr(tgt, 'code'):
                            tag_codes.append(tgt.code)
                    tag_names = [ann.tag.name for ann in current_annotations]
                    annotation_ids = [str(ann.id) for ann in current_annotations]
                    
                    span_html = f'<span class="annotation" data-annotation-ids="{",".join(annotation_ids)}" data-tag-codes="{",".join(tag_codes)}" data-tag-names="{",".join(tag_names)}">{text_segment}</span>'
                    html_parts.append(span_html)
                else:
                    html_parts.append(text_segment)
            
            annotated_html = ''.join(html_parts)
        
        # Create the same structure as annotated_text_preview for compatibility with existing JavaScript
        # But without the redundant hyperlinks (they're already in the name cell)
        editable_html = f'''<div class="annotated-text-cell" data-field="content_text" data-ps-id="{obj.id}" data-original-text="{escape(content_text)}"><div class="annotated-content">{annotated_html}</div></div>'''
        
        return mark_safe(editable_html)
    content_text_editable.short_description = 'Text'

    def _build_annotated_text(self, text, annotations):
        """Build HTML with standoff annotations using existing CSS classes"""
        from django.utils.html import escape
        
        if not annotations:
            return escape(text)
        
        # Create a list of (position, type, data) tuples
        markers = []
        
        for annotation in annotations:
            # Add start marker
            markers.append((annotation.start_offset, 'start', {
                'tag_id': annotation.get_target_object().id if annotation.get_target_object() else None,
                'tag_name': annotation.target_name,
                'tag_code': annotation.get_target_object().code if annotation.get_target_object() else None,
                'annotation_id': annotation.id,
                'tag_rgb': annotation.get_target_object().rgb if annotation.get_target_object() else None
            }))
            # Add end marker
            markers.append((annotation.end_offset, 'end', {
                'tag_id': annotation.get_target_object().id if annotation.get_target_object() else None,
                'tag_name': annotation.target_name,
                'tag_code': annotation.get_target_object().code if annotation.get_target_object() else None,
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
        from .widgets import HyperlinkTextareaWidget
        from django import forms
        
        # Create a custom form class with hyperlink widgets
        class PSFormWithHyperlinks(forms.ModelForm):
            class Meta:
                model = PS
                fields = '__all__'
                widgets = {
                    'content_text': HyperlinkTextareaWidget(attrs={'rows': 20}, model_name='PS'),
                }
        

        return PSFormWithHyperlinks

    def get_export_fields(self):
        """Custom export fields for PS model."""
        return {
            'id': 'ID',
            'name': 'Name',
            'content_text': 'Clean Text',
        }
    
    def get_export_field_values(self, obj):
        """Custom field values for PS export."""
        return [
            obj.id,
            obj.name,
            obj.content_text,
        ]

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
            'content_text': 'Clean Text',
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
            'all': ('admin/css/ps_admin.css', 'admin/css/ps_toggle.css', 'admin/css/hyperlink_widget.css', 'admin/css/tag_hierarchy_filter.css', 'admin/css/hyperlink_preview.css', 'admin/css/inline_editing.css',)
        }
        js = ('admin/js/ps_toggle.js', 'admin/js/hyperlink_widget.js', 'admin/js/tag_hierarchy_filter.js', 'admin/js/ps_column_resize.js', 'admin/js/hyperlink_preview.js',)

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

    def content_text_preview(self, obj):
        # Use the same processing as filtered content for consistency
        text = obj.content_text
        if not text:
            return '-'
        
        # Parse hyperlinks in the text
        text_with_links, object_names = self._parse_hyperlinks(text, 'ps')
        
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
                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                ) + '</div>'
                color_lines.append(color_line)
            
            names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
        
        # Display as plain text without toggle format - generate HTML without line breaks
        result = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
        return mark_safe(result)
    content_text_preview.short_description = 'Clean Text'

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
        """Parse hyperlinks using the shared utility class."""
        return HyperlinkUtils.parse_hyperlinks(text)

    def _split_sections(self, text):
        if not text:
            return []
        # Split on lines starting with # (header)
        sections = re.split(r'(?=^#)', text, flags=re.MULTILINE)
        return [s.strip() for s in sections if s.strip()]

    def editions_toggle(self, obj):
        # Editions are now in PS2 model - return empty for backward compatibility
        return '-'
    editions_toggle.short_description = 'Editions'

    def translations_toggle(self, obj):
        # Use PS2 translations via model helper
        text = obj.get_translations_text()
        if not text:
            return '-'
        return mark_safe(self._render_toggle_column(text, obj.id, 'translations'))
    translations_toggle.short_description = 'Translations'

    def commentaries_toggle(self, obj):
        # Commentaries are now in PS2 model - return empty for backward compatibility
        return '-'
    commentaries_toggle.short_description = 'Commentaries'

    def _render_toggle_column(self, text, obj_id, col_name, always_untoggled=True):
        import re
        
        if not text:
            return '-'
        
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
                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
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
                        f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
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
                # Render the header as a clickable button, toggling the content below
                html_parts.append(f'<div class="toggle-content" data-id="{col_name}-{obj_id}-{i}"><button type="button" class="toggle-header-btn">{item_name}</button><div class="toggle-full" style="display:none;">{item_content_with_links}</div></div>')
        
        html_parts_str = "".join(html_parts)
        result = f'<div class="toggle-group">{html_parts_str}{names_html}</div>'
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
            page_number = request.GET.get('p', 1)
            
            logger.info(f"Name filters: {name_filters}")
            logger.info(f"Page number: {page_number}")
            
            # Apply filters directly to queryset
            queryset = self.model.objects.all()
            logger.info(f"Initial queryset count: {queryset.count()}")
            
            if name_filters:
                # Create OR query for multiple name filters
                name_query = Q()
                for name_filter in name_filters:
                    name_query = name_query | Q(name__icontains=name_filter)
                    logger.info(f"Added filter: name__icontains='{name_filter}'")
                queryset = queryset.filter(name_query)
                logger.info(f"After name filtering: {queryset.count()} records")
                
                sample_records = list(queryset[:5].values_list('name', flat=True))
                logger.info(f"Sample filtered records: {sample_records}")
            else:
                logger.info("No name filters provided")
            
            # Apply ordering (same as main admin)
            queryset = queryset.order_by('date', 'author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number')
            
            # Get dynamic page size from request
            list_per_page = request.GET.get('_list_per_page', str(self.list_per_page))
            if list_per_page.isdigit():
                list_per_page = int(list_per_page)
            else:
                list_per_page = self.list_per_page
            
            logger.info(f"Using list_per_page: {list_per_page}")
            
            # Paginate results with dynamic page size
            paginator = Paginator(queryset, list_per_page)
            page_obj = paginator.get_page(page_number)
            
            # Compute elided page range
            page_range = list(paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1))
            
            logger.info(f"Final filtered queryset count: {queryset.count()}, page {page_number} of {paginator.num_pages}")
            logger.info(f"Page object has {len(page_obj.object_list)} items")
            
            # Pre-process the objects to include all display features
            processed_objects = []
            for obj in page_obj.object_list:
                processed_obj = {
                    'id': obj.id,
                    'name': obj.name,
                    'name_display': self.name_display(obj),
                    'content_text_preview': self.content_text_preview(obj),
                    # translations column removed from PS list view
                    
                    
                }
                processed_objects.append(processed_obj)
            
            # Create context for template
            context = {
                'cl': {
                    'result_list': processed_objects,
                    'result_count': len(processed_objects),
                    'full_result_count': queryset.count(),
                    'page_obj': page_obj,
                    'paginator': paginator,
                },
                'request': request,
                'name_filters': name_filters,
                'tag_filters': [],  # Empty list for consistency
                'current_page': page_number,
                'list_per_page': list_per_page,
                'page_range': page_range,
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
            target_url = reverse('admin:core_ps_hxfilter_with_tags')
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

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('hxfilter/', self.admin_site.admin_view(self.hxfilter_ps), name='core_ps_hxfilter'),
            path('hxfilter-with-tags/', self.admin_site.admin_view(self.hxfilter_ps_with_tags), name='core_ps_hxfilter_with_tags'),
            path('get-tag-hierarchy/', self.admin_site.admin_view(self.get_tag_hierarchy), name='core_ps_get_tag_hierarchy'),

            path('search-by-hyperlink/', self.admin_site.admin_view(self.search_by_hyperlink), name='core_ps_search_by_hyperlink'),
            path('popup-search/', self.admin_site.admin_view(self.popup_search), name='core_ps_popup_search'),
            path('save-inline/', self.admin_site.admin_view(self.save_inline), name='core_ps_save_inline'),
            path('save-commentary/', self.admin_site.admin_view(self.save_commentary), name='core_ps_save_commentary'),
            path('get-hyperlink-preview/', self.admin_site.admin_view(self.get_hyperlink_preview), name='core_ps_get_hyperlink_preview'),
        ]
        return custom_urls + urls



    def search_by_hyperlink(self, request):
        """Search for records containing a specific hyperlink across PS, Tag, and QU tables"""
        from django.template.loader import render_to_string
        from django.http import HttpResponse
        from django.core.paginator import Paginator
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"Hyperlink search called with params: {request.GET}")

        try:
            # Get search parameters
            table_name = request.GET.get('table', '')
            code = request.GET.get('code', '')
            search_pattern = f'{table_name}_{code}_'
            
            logger.info(f"Search pattern: {search_pattern}")
            
            # Search in PS table using the new annotation system
            ps_queryset = self.model.objects.none()  # Start with empty queryset
            
            if table_name.lower() == 'tag' and code:
                # Use the new annotation system for tag searches
                try:
                    tag = Tag.objects.get(id=code)
                    # Get all PS records that have annotations with this tag
                    annotated_ps_ids = UnifiedAnnotation.objects.filter(target_type='tag', target_id=tag.id).values_list('source_ps_id', flat=True).distinct()
                    ps_queryset = self.model.objects.filter(id__in=annotated_ps_ids)
                except Tag.DoesNotExist:
                    pass
            else:
                # For non-tag searches, search in content_text field only
                ps_queryset = self.model.objects.filter(
                    Q(content_text__icontains=search_pattern)
                )
            
            # Search in Tag table
            from core.models import Tag
            tag_queryset = Tag.objects.filter(
                Q(name__icontains=search_pattern) |
                Q(fileable_under__icontains=search_pattern)
            )
            
            # Search in QU table using the new annotation system
            from core.models import QU, UnifiedAnnotation
            qu_queryset = QU.objects.none()  # Start with empty queryset
            
            if table_name.lower() == 'tag' and code:
                # Use the new annotation system for tag searches
                try:
                    tag = Tag.objects.get(id=code)
                    annotated_qu_ids = UnifiedAnnotation.objects.filter(
                        source_type='qu', target_type='tag', target_id=tag.id
                    ).values_list('source_id', flat=True).distinct()
                    qu_queryset = QU.objects.filter(id__in=annotated_qu_ids)
                except Tag.DoesNotExist:
                    pass
            elif table_name.lower() == 'ps' and code:
                # Use the new annotation system for PS searches
                try:
                    ps_record = PS.objects.get(id=code)
                    annotated_qu_ids = UnifiedAnnotation.objects.filter(
                        source_type='qu', target_type='ps', target_id=ps_record.id
                    ).values_list('source_id', flat=True).distinct()
                    qu_queryset = QU.objects.filter(id__in=annotated_qu_ids)
                except PS.DoesNotExist:
                    pass
            else:
                # Fallback to old bracket system for other searches or if code is not found
                qu_queryset = QU.objects.filter(
                    Q(name__icontains=search_pattern) |
                    Q(answer__icontains=search_pattern)
                )
            
            logger.info(f"PS results: {ps_queryset.count()}")
            logger.info(f"Tag results: {tag_queryset.count()}")
            logger.info(f"QU results: {qu_queryset.count()}")
            
            # Get current tag for fileable-under and fileable-above logic
            current_tag = None
            fileable_under_content = ""
            fileable_above_tags = []
            
            if table_name.lower() == 'tag' and code:
                try:
                    current_tag = Tag.objects.get(id=code)
                    fileable_under_content = current_tag.fileable_under or ""
                    
                    # Process hyperlinks in fileable_under_content
                    if fileable_under_content:
                        # Use the same hyperlink processing as other admin methods
                        tag_admin_instance = TagAdmin(Tag, admin.site)
                        processed_result = tag_admin_instance._parse_hyperlinks(fileable_under_content, 'Tag')
                        # Extract just the processed text from the tuple
                        fileable_under_content = processed_result[0] if isinstance(processed_result, tuple) else processed_result
                    
                    # Find tags that have this tag in their fileable_under field
                    fileable_above_tags = Tag.objects.filter(
                        fileable_under__icontains=f'Tag_{code}_'
                    )
                except Tag.DoesNotExist:
                    pass
            
            # Create context for template with proper admin display methods
            context = {
                'search_pattern': search_pattern,
                'table_name': table_name,
                'code': code,
                'ps_results': ps_queryset,  # Remove limit - show all results
                'tag_results': tag_queryset,
                'qu_results': qu_queryset,
                'ps_count': ps_queryset.count(),
                'tag_count': tag_queryset.count(),
                'qu_count': qu_queryset.count(),
                'total_count': ps_queryset.count() + tag_queryset.count() + qu_queryset.count(),
                'ps_admin': self,  # Pass PS admin instance for display methods
                'tag_admin': TagAdmin(Tag, admin.site),  # Pass Tag admin instance
                'qu_admin': QUAdmin(QU, admin.site),  # Pass QU admin instance
                'current_tag': current_tag,
                'fileable_under_content': fileable_under_content,
                'fileable_above_tags': fileable_above_tags,
            }
            
            # Render the search results template
            html = render_to_string('admin/core/hyperlink_search_results.html', context, request=request)
            return HttpResponse(html)
            
        except Exception as e:
            logger.error(f"Error in search_by_hyperlink: {str(e)}")
            return HttpResponse(f"Error: {str(e)}", status=500)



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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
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
                tag = Tag.objects.get(id=tag_code)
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
                    'content_text_preview': ps_admin.content_text_preview(ps),
                    'editions_toggle': ps_admin.editions_toggle(ps),
                    # translations column removed from PS list view
                    'commentaries_toggle': ps_admin.commentaries_toggle(ps),
                })
            
            # Pre-process Tag results with admin display methods
            tag_display_data = []
            for tag in tag_results:
                tag_display_data.append({
                    'id': tag.id,
                    'code': tag.id,  # Use id instead of code since code field was removed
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
                    "commentary": ps2_obj.commentaries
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
                                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                                ) + '</div>'
                                color_lines.append(color_line)
                            
                            linked_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                            content_text_content = content_text_processed + linked_names_html
                    
                    # Process translations with hyperlinks
                    translations_content = ps.translations or 'None'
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
                                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                                ) + '</div>'
                                color_lines.append(color_line)
                            
                            linked_names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                            translations_content = translations_processed + linked_names_html
                    
                    content = f"<strong>Tagged Text:</strong><br>{content_text_content}<br><br>"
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
                                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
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

    def get_tag_hierarchy(self, request):
        """Build tag hierarchy for the filter panel using Tag-only data via service."""
        from django.http import JsonResponse
        from core.services.tag_service import TagService
        import logging
        
        logger = logging.getLogger(__name__)
        
        try:
            service = TagService()
            result = service.get_tag_hierarchy()
            if not result.get('success'):
                return JsonResponse({'error': result.get('error', 'Unknown error')}, status=500)
            return JsonResponse({
                'hierarchy': result['hierarchy'],
                'total_tags': result['total_tags']
            })
        except Exception as e:
            logger.error(f"Error building tag hierarchy: {e}")
            return JsonResponse({'error': str(e)}, status=500)

    # Permission methods - staff can view, only superusers can modify PS records
    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class TagAdmin(AdminDynPaginationMixin, ExportMixin, admin.ModelAdmin):
    list_display = ('name_hyperlink', 'fileable_under_display', 'rgb_display', 'change_button')  # Corrected order: name, fileable-under, rgb, change button
    list_filter = ('fileable_under', 'rgb')
    search_fields = ('code', 'name', 'fileable_under', 'rgb')
    ordering = ('code',)  # Default ordering
    list_select_related = ()  # No foreign keys to select_related in Tag model
    show_full_result_count = False  # Disable expensive count queries
    list_per_page = 50
    

    
    # Removed custom get_paginator method to let Django handle _list_per_page natively
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv', 'bulk_export_selected']
    actions_on_top = True
    list_editable = ()
    list_display_links = ()  # Remove name from display links
    
    def get_object(self, request, code, from_field=None):
        """Override to handle code-based lookups"""
        try:
            # First try to get by code field
            return self.model.objects.get(code=code)
        except self.model.DoesNotExist:
            # If that fails, try the default primary key lookup
            return super().get_object(request, code, from_field)
    

    
    class Media:
        css = {
            'all': ('admin/css/custom_admin.css', 'admin/css/hyperlink_widget.css', 'admin/css/fileable_under_widget.css', 'admin/css/rgb_dropdown.css', 'admin/css/inline_editing.css', 'admin/css/tag_columns.css',)
        }
        js = ('admin/js/hyperlink_widget.js', 'admin/js/fileable_under_widget.js', 'admin/js/tag_links.js', 'admin/js/tag_autofill.js',)

    def response_change(self, request, obj):
        """Handle the response after a change is saved"""
        if '_save_and_next' in request.POST:
            # Find the next record in the queryset
            queryset = self.get_queryset(request)
            try:
                # Get the current object's position
                current_index = list(queryset.values_list('code', flat=True)).index(obj.code)
                # Get the next object
                next_obj = queryset[current_index + 1]
                # Redirect to the next object's change form using primary key (id)
                return redirect(reverse('admin:core_tag_change', args=[next_obj.id]))
            except (ValueError, IndexError):
                # If there's no next object, redirect to the changelist
                return redirect(reverse('admin:core_tag_changelist'))
        
        return super().response_change(request, obj)
    
    # Removed custom get_list_display method to let Django handle list_display natively
    
    def get_form(self, request, obj=None, **kwargs):
        from .widgets import HyperlinkTextareaWidget, FileableUnderWidget, RGBDropdownWidget
        from django import forms
        
        # Create a custom form class
        class TagFormWithHyperlinks(forms.ModelForm):
            class Meta:
                model = Tag
                fields = '__all__'
                widgets = {
                    'fileable_under': FileableUnderWidget(),
                    'rgb': RGBDropdownWidget(),
                }
            
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                # Set the code on the RGB widget
                if self.instance and self.instance.pk:
                    self.fields['rgb'].widget.code = self.instance.code
                else:
                    self.fields['rgb'].widget.code = 'new'
        
        return TagFormWithHyperlinks
    

    
    def fileable_under_display(self, obj):
        """Display fileable_under as colored hyperlinks with add and remove buttons"""
        from django.utils.html import mark_safe, format_html
        
        # Parse hyperlinks to get object names and their instances
        import re
        pattern = r'\[object=tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        matches = re.findall(pattern, obj.fileable_under) if obj.fileable_under else []
        
        # Build the display with colored links
        links = []
        for code, instance, name in matches:
            # Use cached tag data to avoid N+1 queries
            color = '#666666'  # Default color
            
            # Try to get the tag from the cached data
            if hasattr(self, '_tag_cache') and self._tag_cache:
                if code in self._tag_cache:
                    tag = self._tag_cache[code]
                    color = tag.rgb if tag.rgb else '#666666'
            else:
                # Fallback to database query if cache not available
                try:
                    from .models import Tag
                    tag = Tag.objects.get(id=code)
                    color = tag.rgb if tag.rgb else '#666666'
                except Tag.DoesNotExist:
                    color = '#666666'  # Default color if tag not found
            
            link_html = f'<a href="#" onclick="openTagPopup(\'{code}\')" style="color: {color}; text-decoration: none; font-weight: bold;">{name}</a>'
            links.append(link_html)
        
        # Join all links and add both buttons
        links_html = ' '.join(links) if links else '<span>-</span>'
        result = f'<div class="field-fileable_under_display" style="display: flex; align-items: center; gap: 8px;">{links_html}<button type="button" onclick="addTagLink(\'{obj.code}\')" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">+</button><button type="button" onclick="removeTagLink(\'{obj.code}\')" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">-</button></div>'
        
        return mark_safe(result)
    
    fileable_under_display.short_description = 'Fileable Under'
    fileable_under_display.allow_tags = True
    fileable_under_display.admin_order_field = 'fileable_under'

    def get_changelist_form(self, request, **kwargs):
        """Custom form for changelist inline editing"""
        from django import forms
        from .widgets import RGBDropdownWidget
        
        class TagChangelistForm(forms.ModelForm):
            class Meta:
                model = Tag
                fields = ('rgb',)
                widgets = {
                    'rgb': RGBDropdownWidget(),
                }
        
        return TagChangelistForm
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('get_tag_list/', self.get_tag_list, name='get_tag_list'),
            path('create_tag/', self.create_tag, name='create_tag'),
            path('link_tag/', self.link_tag, name='link_tag'),
            path('remove_tag_link/', self.remove_tag_link, name='remove_tag_link'),
            path('get_tag_links/', self.get_tag_links, name='get_tag_links'),
            path('search_ps_by_hyperlink/', self.search_ps_by_hyperlink, name='search_ps_by_hyperlink'),
            path('update_rgb/', self.update_rgb, name='update_rgb'),
        ]
        return custom_urls + urls
    
    def get_queryset(self, request):
        """Let Django handle queryset natively"""
        
        queryset = super().get_queryset(request)
        
        return queryset
    
    def get_date_hierarchy(self, request):
        """Return the date hierarchy for this model."""
        return None
    
    def get_list_max_show_all(self, request):
        """Return the maximum number of items to show when 'Show all' is selected."""
        return 2000
    
    def get_list_editable(self, request):
        """Return the list of fields that are editable in the list view."""
        return ()
    
    def get_search_help_text(self, request):
        """Return help text for the search functionality."""
        return "Search by tag name, object ID, or RGB color."
    
    def get_sortable_by(self, request):
        """Return the list of fields that are sortable in the list view."""
        return self.sortable_by if hasattr(self, 'sortable_by') else ()
    
    def get_tag_list(self, request):
        """Return JSON list of all Tag records"""
        from django.http import JsonResponse
        
        tags = Tag.objects.all().values('code', 'name')[:1000]  # Limit to 1000 records
        return JsonResponse({
            'tags': list(tags)
        })
    
    def create_tag(self, request):
        """Create a new Tag record via AJAX"""
        from django.http import JsonResponse
        from django.views.decorators.csrf import csrf_exempt
        from django.utils.decorators import method_decorator
        import json
        import logging
        
        logger = logging.getLogger(__name__)
        
        if request.method == 'POST':
            try:
                logger.info(f"create_tag called with body: {request.body}")
                data = json.loads(request.body)
                logger.info(f"Parsed data: {data}")
                
                name = data.get('name', '').strip()
                rgb = data.get('rgb', '').strip()
                code = data.get('code', '').strip()
                
                if not name:
                    return JsonResponse({'success': False, 'error': 'Name is required'})
                
                if not rgb:
                    return JsonResponse({'success': False, 'error': 'RGB color is required'})
                
                # Generate code if not provided
                if not code:
                    # Use new format: '00' + tag name, with numbering for duplicates
                    base_code = '00' + name
                    code = base_code
                    logger.info(f"Starting code generation for '{name}', base_code: {base_code}")
                    
                    # Check if this code already exists, and find the next available number
                    counter = 0
                    while Tag.objects.filter(code=code).exists():
                        counter += 1
                        code = f'{counter:02d}{name}'  # 01X, 02X, 03X, etc.
                        logger.info(f"Code {base_code} exists, trying {code}")
                    
                    logger.info(f"Final generated code for '{name}': {code}")
                
                # Final check if the code already exists (double-check)
                if Tag.objects.filter(code=code).exists():
                    logger.error(f"Code '{code}' still exists after generation, this should not happen!")
                    return JsonResponse({
                        'success': False, 
                        'error': f'Tag with code "{code}" already exists. Please try again or provide a different code.'
                    })
                
                # Create the new Tag with transaction
                from django.db import transaction
                with transaction.atomic():
                    # Double-check the code is still available within the transaction
                    if Tag.objects.filter(code=code).exists():
                        logger.error(f"Code '{code}' exists within transaction, this indicates a race condition!")
                        return JsonResponse({
                            'success': False, 
                            'error': f'Tag with code "{code}" already exists. Please try again.'
                        })
                    
                    new_tag = Tag.objects.create(
                        code=code,
                        name=name,
                        rgb=rgb
                    )
                    logger.info(f"Successfully created tag '{name}' with code '{code}'")
                
                response_data = {
                    'success': True,
                    'tag_code': new_tag.code,
                    'tag': {
                        'code': new_tag.code,
                        'name': new_tag.name,
                        'rgb': new_tag.rgb
                    },
                    'message': f'Tag "{name}" created successfully'
                }
                logger.info(f"Returning success response: {response_data}")
                return JsonResponse(response_data)
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error: {e}")
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                logger.error(f"Exception in create_tag: {e}")
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
    
    def link_tag(self, request):
        """AJAX view to link a Tag record"""
        from django.http import JsonResponse
        import json
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                source_tag_id = data.get('source_tag_id')
                target_tag_id = data.get('target_tag_id')
                
                if not source_tag_id or not target_tag_id:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the source Tag (the one we're adding the link to)
                try:
                    source_tag = Tag.objects.get(id=source_tag_id)
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Source Tag with code "{source_tag_id}" not found.'})
                
                # Get the target Tag (the one we're linking to)
                try:
                    target_tag = Tag.objects.get(id=target_tag_id)
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Target Tag with code "{target_tag_id}" not found.'})
                
                # Check if the link already exists and count instances
                instance_count = 0
                if source_tag.fileable_under:
                    # Count existing instances of this target_tag_id
                    import re
                    pattern = rf'\[object=tag_{target_tag_id}_(\d+)\]'
                    existing_instances = re.findall(pattern, source_tag.fileable_under)
                    if existing_instances:
                        instance_count = max(int(inst) for inst in existing_instances) + 1
                    else:
                        instance_count = 1
                else:
                    instance_count = 1
                
                # Add the new link in proper hyperlink format with three components: table_code_instance
                new_link = f'[object=tag_{target_tag_id}_{instance_count}]{target_tag.name}[/object]'
                
                if source_tag.fileable_under:
                    new_fileable_under = source_tag.fileable_under + ',' + new_link
                else:
                    new_fileable_under = new_link
                
                source_tag.fileable_under = new_fileable_under
                source_tag.save()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Successfully linked "{target_tag.name}" to "{source_tag.name}"'
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
    
    def remove_tag_link(self, request):
        """AJAX view to remove a Tag link"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                source_tag_id = data.get('source_tag_id')
                target_tag_id = data.get('target_tag_id')
                instance = data.get('instance')
                
                if not source_tag_id or not target_tag_id or instance is None:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the source Tag
                try:
                    source_tag = Tag.objects.get(id=source_tag_id)
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Source Tag with code "{source_tag_id}" not found.'})
                
                # Get the target Tag name for the response message
                try:
                    target_tag = Tag.objects.get(id=target_tag_id)
                    target_name = target_tag.name
                except Tag.DoesNotExist:
                    target_name = f"Tag {target_tag_id}"
                
                if not source_tag.fileable_under:
                    return JsonResponse({'success': False, 'error': 'No links to remove'})
                
                # Remove the specific link with the given instance
                pattern = rf'\[object=tag_{target_tag_id}_{instance}\][^[]*\[/object\]'
                new_fileable_under = re.sub(pattern, '', source_tag.fileable_under)
                
                # Clean up any double commas that might result from removal
                new_fileable_under = re.sub(r',,+', ',', new_fileable_under)
                new_fileable_under = new_fileable_under.strip(',')
                
                if new_fileable_under == source_tag.fileable_under:
                    return JsonResponse({'success': False, 'error': f'Link to "{target_name}" (instance {instance}) not found'})
                
                source_tag.fileable_under = new_fileable_under
                source_tag.save()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Successfully removed link to "{target_name}" (instance {instance}) from "{source_tag.name}"'
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
    
    def get_tag_links(self, request):
        """Return JSON list of links for a specific Tag"""
        from django.http import JsonResponse
        import re
        
        if request.method == 'GET':
            try:
                tag_code = request.GET.get('tag_code')
                if not tag_code:
                    return JsonResponse({'success': False, 'error': 'Missing tag_code parameter'})
                
                try:
                    tag = Tag.objects.get(id=tag_code)
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Tag with code "{tag_code}" not found.'})
                
                if not tag.fileable_under:
                    return JsonResponse({'success': True, 'links': []})
                
                # Parse hyperlinks to get object names and their instances
                pattern = r'\[object=tag_([^_]+)_(\d+)\](.*?)\[/object\]'
                matches = re.findall(pattern, tag.fileable_under)
                
                links = []
                for code, instance, name in matches:
                    # Get the tag to get its RGB color
                    try:
                        t = Tag.objects.get(id=code)
                        rgb_color = t.rgb if t.rgb else '#666666'
                    except Tag.DoesNotExist:
                        rgb_color = '#666666'
                    
                    links.append({
                        'code': code,
                        'instance': instance,
                        'name': name,
                        'rgb': rgb_color
                    })
                
                return JsonResponse({
                    'success': True,
                    'links': links
                })
                
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only GET method allowed'})
    
    def search_ps_by_hyperlink(self, request):
        """Redirect to PS changelist with filter for tag hyperlinks"""
        from django.shortcuts import redirect
        
        tag_code = request.GET.get('tag_code', '').strip()
        if not tag_code:
            # If no tag ID, redirect to PS changelist without filter
            return redirect('admin:core_ps_changelist')
        
        # Get the tag name for display
        try:
            tag = Tag.objects.get(id=tag_code)
            tag_name = tag.name
        except Tag.DoesNotExist:
            tag_name = f"Tag {tag_code}"
        
        # Search pattern for any hyperlink containing this tag ID
        search_pattern = f'tag_{tag_code}_'
        
        # Redirect to PS changelist with search filter
        ps_changelist_url = reverse('admin:core_ps_changelist')
        filter_url = f"{ps_changelist_url}?q={search_pattern}"
        
        return redirect(filter_url)

    def update_rgb(self, request):
        """Update RGB color for a Tag via AJAX"""
        from django.http import JsonResponse
        import json
        import logging
        
        logger = logging.getLogger(__name__)
        
        if request.method == 'POST':
            try:
                logger.info(f"Raw request body: {request.body}")
                logger.info(f"Request headers: {dict(request.headers)}")
                
                data = json.loads(request.body)
                logger.info(f"Parsed JSON data: {data}")
                
                tag_code = data.get('tag_code')
                rgb = data.get('rgb')
                
                logger.info(f"Extracted tag_code: {tag_code}, rgb: {rgb}")
                
                if not tag_code or not rgb:
                    logger.error(f"Missing data - tag_code: {tag_code}, rgb: {rgb}")
                    return JsonResponse({'success': False, 'error': 'Missing tag_code or rgb'})
                
                # Get the Tag and update its RGB
                try:
                    tag = Tag.objects.get(id=tag_code)
                    tag.rgb = rgb
                    tag.save()
                    
                    return JsonResponse({
                        'success': True,
                        'message': f'RGB updated to {rgb}'
                    })
                    
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Tag with code {tag_code} not found'})
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
    
    def clean_fileable_under(self, value):
        """Validate that fileable_under entries only reference other Tag records"""
        if not value:
            return value
        
        # Parse the fileable_under value to extract object IDs
        import re
        pattern = r'\[object=([^\]]+)\]'
        matches = re.findall(pattern, value)
        
        for match in matches:
            object_specs = [obj.strip() for obj in match.split('|')]
            for obj_spec in object_specs:
                obj_parts = obj_spec.split('_')
                if len(obj_parts) >= 2:
                    table_name = obj_parts[0]
                    code = obj_parts[1]
                    
                    # Check if the table name is 'tag' and the object exists
                    if table_name.lower() != 'tag':
                        raise forms.ValidationError(f"Fileable-under can only reference Tag records, not {table_name}")
                    
                    # Check if the referenced object exists
                    try:
                        Tag.objects.get(id=code)
                    except Tag.DoesNotExist:
                        raise forms.ValidationError(f"Referenced Tag with code '{code}' does not exist")
        
        return value
    
    def rgb_display(self, obj):
        """Display RGB value as a single color square that opens dropdown when clicked"""
        colors = [
            ('#FF0000', 'Red'),
            ('#00FF00', 'Green'), 
            ('#0000FF', 'Blue'),
            ('#FFFF00', 'Yellow'),
            ('#FF00FF', 'Magenta'),
            ('#00FFFF', 'Cyan'),
            ('#FFA500', 'Orange'),
            ('#800080', 'Purple'),
            ('#008000', 'Dark Green'),
            ('#000080', 'Navy'),
            ('#800000', 'Maroon'),
            ('#808000', 'Olive'),
            ('#008080', 'Teal'),
            ('#C0C0C0', 'Silver'),
            ('#808080', 'Gray'),
            ('#000000', 'Black'),
            ('#FFFFFF', 'White'),
            # Additional colors
            ('#FF4500', 'Orange Red'),
            ('#FF6347', 'Tomato'),
            ('#FF7F50', 'Coral'),
            ('#FF8C00', 'Dark Orange'),
            ('#FFD700', 'Gold'),
            ('#FFC0CB', 'Pink'),
            ('#FFB6C1', 'Light Pink'),
            ('#F0E68C', 'Khaki'),
            ('#F5F5DC', 'Beige'),
            ('#E6E6FA', 'Lavender'),
            ('#DDA0DD', 'Plum'),
            ('#D3D3D3', 'Light Gray'),
            ('#A9A9A9', 'Dark Gray')
        ]
        
        # Create custom dropdown options with colored divs
        dropdown_options = ''
        for color, name in colors:
            dropdown_options += f'''
                <div onclick="event.preventDefault(); event.stopPropagation(); selectColor('{obj.code}', '{color}')" 
                     onmousedown="event.preventDefault(); event.stopPropagation();"
                     style="background-color: {color}; 
                            color: {'white' if color in ['#FF0000', '#0000FF', '#FF00FF', '#800080', '#008000', '#000080', '#800000', '#808000', '#008080', '#808080', '#000000', '#FF4500', '#FF6347', '#FF7F50', '#FF8C00', '#FFD700', '#FFC0CB', '#FFB6C1', '#F0E68C', '#F5F5DC', '#E6E6FA', '#DDA0DD', '#D3D3D3', '#A9A9A9'] else 'black'}; 
                            padding: 8px 12px; 
                            cursor: pointer; 
                            border-bottom: 1px solid #eee; 
                            font-weight: bold; 
                            font-size: 12px; 
                            display: flex; 
                            align-items: center; 
                            gap: 8px;
                            user-select: none;">
                    <div style="width: 16px; height: 16px; background-color: {color}; border: 1px solid #ccc; border-radius: 2px;"></div>
                    {name} ({color})
                </div>
            '''
        
        html_content = f'''
            <div data-tag-code="{obj.code}" style="display: flex; align-items: center; gap: 8px; width: 100%; position: relative;">
                <div class="rgb-color-square-clickable" 
                     onclick="event.preventDefault(); event.stopPropagation(); toggleColorDropdown('{obj.code}')" 
                     onmousedown="event.preventDefault(); event.stopPropagation();"
                     style="background-color: {obj.rgb or '#ccc'}; 
                            width: 32px; 
                            height: 32px; 
                            border: 2px solid #ccc; 
                            border-radius: 4px; 
                            box-shadow: 0 1px 3px rgba(0,0,0,0.2); 
                            cursor: pointer; 
                            position: relative;
                            flex-shrink: 0;">
                </div>
                <span class="rgb-code-text" style="min-width: 90px;">
                    {obj.rgb or 'None'}
                </span>
                <div id="color-dropdown-{obj.code}" 
                     style="display: none; position: absolute; top: 100%; left: 50%; transform: translateX(-50%); background: white; border: 1px solid #ccc; border-radius: 4px; z-index: 1000; box-shadow: 0 2px 8px rgba(0,0,0,0.2); min-width: 140px; max-height: 300px; overflow-y: auto;"
                     onmousedown="event.preventDefault(); event.stopPropagation();">
                    {dropdown_options}
                </div>
            </div>
        '''
        
        return mark_safe(html_content)
    rgb_display.short_description = 'Color'
    rgb_display.admin_order_field = 'rgb'

    def get_export_fields(self):
        """Custom export fields for Tag model."""
        return {
            'code': 'Code',
            'name': 'Name',
            'fileable_under': 'Fileable Under',
            'rgb': 'RGB',
            'url': 'URL'
        }
    
    def get_export_field_values(self, obj):
        """Custom field values for Tag export."""
        return [
            obj.code,
            obj.name,
            obj.fileable_under or '',
            obj.rgb or '',
            obj.url or ''
        ]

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
        
        # Available columns for Tag
        available_columns = {
            'code': 'Object ID (Unique Identifier)',
            'name': 'Name',
            'fileable_under': 'Fileable Under',
            'rgb': 'RGB',
            'url': 'URL'
        }
        
        # If this is a POST request with column selection
        if request.method == 'POST' and 'columns' in request.POST:
            selected_columns = request.POST.getlist('columns')
            include_id = request.POST.get('include_id') == 'on'
            
            # Always include the unique identifier if requested or if it's selected
            if include_id or 'code' in selected_columns:
                if 'code' not in selected_columns:
                    selected_columns.insert(0, 'code')
            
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
            'title': f'Select Columns for Tag Export',
            'queryset': queryset,
            'available_columns': available_columns,
            'model_type': 'Tag',
            'site_title': self.admin_site.site_title,
            'site_header': self.admin_site.site_header,
        }
        
        return render(request, 'admin/select_columns_export.html', context)
    export_selected_columns_to_csv.short_description = "Export selected records with column selection"

    def bulk_export_selected(self, request, queryset):
        """Bulk export selected records to CSV"""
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
            writer.writerow(['code', 'name', 'fileable_under', 'rgb', 'url'])
            for obj in queryset:
                writer.writerow([obj.code, obj.name, obj.fileable_under or '', obj.rgb or '', obj.url or ''])
        
        # Read the file and return as response
        with open(temp_file.name, 'r', encoding='utf-8') as f:
            response = HttpResponse(f.read(), content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="tag_bulk_export_{len(queryset)}_records.csv"'
        
        # Clean up temporary file
        os.unlink(temp_file.name)
        
        messages.success(request, f'Successfully exported {len(queryset)} Tag records to CSV')
        return response
    bulk_export_selected.short_description = "Bulk export selected records to CSV"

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

    def name_hyperlink(self, obj):
        """Display name as a link to search-by-hyperlink page"""
        from django.utils.html import mark_safe
        from django.urls import reverse
        
        # Create URL for search-by-hyperlink
        search_url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={obj.code}'
        
        # Return the name as a clickable link
        return mark_safe(f'<a href="{search_url}" style="text-decoration: none; color: inherit;">{obj.name}</a>')
    name_hyperlink.short_description = 'Name'
    name_hyperlink.admin_order_field = 'name'
    
    def change_button(self, obj):
        """Display Change and Delete buttons that link to the tag's change form and delete confirmation"""
        from django.utils.html import mark_safe
        from django.urls import reverse
        
        # Create URLs for the change form and delete confirmation
        change_url = reverse('admin:core_tag_change', args=[obj.id])
        delete_url = reverse('admin:core_tag_delete', args=[obj.id])
        
        # Return styled buttons side by side
        return mark_safe(f'<div style="display: flex; gap: 4px;"><a href="{change_url}" class="button" style="background: #007cba; color: white; padding: 4px 8px; text-decoration: none; border-radius: 3px; font-size: 12px;">Change</a><a href="{delete_url}" class="button" style="background: #dc3545; color: white; padding: 4px 8px; text-decoration: none; border-radius: 3px; font-size: 12px;">Delete</a></div>')
    change_button.short_description = 'Actions'
    
    def name_with_hyperlinks(self, obj):
        html, object_names = self._parse_hyperlinks(obj.name, 'tag')
        names_html = ''
        if object_names:
            # Group hyperlinks by RGB color
            color_groups = {}
            for obj_info in object_names:
                rgb = obj_info['rgb']
                if rgb not in color_groups:
                    color_groups[rgb] = []
                color_groups[rgb].append(obj_info)
            
            # Create HTML for each color group
            color_lines = []
            for rgb, objects in color_groups.items():
                color_line = '<div class="color-line" style="margin-bottom: 4px;">' + ''.join(
                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;" data-table="{n.get("table_name", "")}" data-code="{n.get("code", "")}" data-instance="{n.get("instance", "")}" data-snippet="{n.get("snippet", "")}">{n["name"]}</a>' for n in objects
                ) + '</div>'
                color_lines.append(color_line)
            
            names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
        return mark_safe(html + names_html)
    name_with_hyperlinks.short_description = 'Name'
    name_with_hyperlinks.admin_order_field = 'name'

    def _parse_hyperlinks(self, text, current_table=None):
        """Parse hyperlinks using the shared utility class."""
        return HyperlinkUtils.parse_hyperlinks(text)

    # Remove custom changelist_view to let Django handle e=1 parameter natively


    


class QUAdmin(AdminDynPaginationMixin, ExportMixin, admin.ModelAdmin):
    list_display = ('name', 'answer_toggle')
    list_filter = ('name',)
    search_fields = ('name', 'answer')
    list_per_page = 25
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv']
    actions_on_top = True
    
    # Permission methods - staff can view, only superusers can modify QU records
    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
    
    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
                    path('get_tag_list/', self.get_tag_list, name='get_tag_list'),
        path('add_tag_to_answer/', self.add_tag_to_answer, name='add_tag_to_answer'),
        path('add_multiple_tags_to_answer/', self.add_multiple_tags_to_answer, name='add_multiple_tags_to_answer'),
        path('add_multiple_hyperlinks_to_answer/', self.add_multiple_hyperlinks_to_answer, name='add_multiple_hyperlinks_to_answer'),
        path('remove_tag_from_answer/', self.remove_tag_from_answer, name='remove_tag_from_answer'),
            path('get_answer_tags/', self.get_answer_tags, name='get_answer_tags'),
            path('get_ps_list/', self.get_ps_list, name='get_ps_list'),
            path('add_hyperlink_to_answer/', self.add_hyperlink_to_answer, name='add_hyperlink_to_answer'),
            path('remove_hyperlink_from_answer/', self.remove_hyperlink_from_answer, name='remove_hyperlink_from_answer'),
            path('save-inline/', self.admin_site.admin_view(self.save_inline), name='core_qu_save_inline'),
        ]
        return custom_urls + urls
    
    def get_queryset(self, request):
        """Apply custom filters from the filter panel"""
        queryset = super().get_queryset(request)
        
        # Apply custom filters
        name_filter = request.GET.get('name_filter')
        answer_filter = request.GET.get('answer_filter')
        
        if name_filter:
            queryset = queryset.filter(name__icontains=name_filter)
        
        if answer_filter:
            queryset = queryset.filter(answer__icontains=answer_filter)
        
        return queryset
    
    def get_date_hierarchy(self, request):
        """Return the date hierarchy for this model."""
        return None
    
    def get_list_max_show_all(self, request):
        """Return the maximum number of items to show when 'Show all' is selected."""
        return 2000
    
    def get_list_editable(self, request):
        """Return the list of fields that are editable in the list view."""
        return []
    
    def get_search_help_text(self, request):
        """Return help text for the search functionality."""
        return "Search by question name or answer content."
    
    def get_sortable_by(self, request):
        """Return the list of fields that are sortable in the list view."""
        return self.sortable_by if hasattr(self, 'sortable_by') else ()
    
    def get_form(self, request, obj=None, **kwargs):
        from .widgets import HyperlinkTextareaWidget
        from django import forms
        
        # Create a custom form class
        class QUFormWithHyperlinks(forms.ModelForm):
            class Meta:
                model = QU
                fields = '__all__'
                widgets = {
                    'answer': HyperlinkTextareaWidget(attrs={'rows': 10}, model_name='QU'),
                }
        

        return QUFormWithHyperlinks
    

    class Media:
        css = {
            'all': ('admin/css/ps_toggle.css', 'admin/css/hyperlink_widget.css', 'admin/css/hyperlink_preview.css', 'admin/css/fileable_under_widget.css',)
        }
        js = ('admin/js/ps_toggle.js', 'admin/js/hyperlink_widget.js', 'admin/js/hyperlink_preview.js', 'admin/js/tag_links.js', 'admin/js/qu_tag_links.js',)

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
                return redirect(reverse('admin:core_qu_change', args=[next_obj.id]))
            except (ValueError, IndexError):
                # If there's no next object, redirect to the changelist
                return redirect(reverse('admin:core_qu_changelist'))
        
        return super().response_change(request, obj)

    def save_inline(self, request):
        """Save inline edits via AJAX for QU records"""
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
            qu_id = data.get('ps_id')  # Using ps_id for consistency with the frontend
            field = data.get('field')
            value = data.get('value')
            
            logger.info(f"Saving inline edit: QU {qu_id}, field {field}")
            
            # Validate parameters
            if not all([qu_id, field, value is not None]):
                return JsonResponse({'success': False, 'error': 'Missing required parameters'})
            
            # Get the QU object
            try:
                qu_obj = self.model.objects.get(id=qu_id)
            except self.model.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'QU object not found'})
            
            # Update the field
            if field == 'answer':
                qu_obj.answer = value
                qu_obj.save()
                
                # Process the answer to show hyperlinks properly (same as detect broken hyperlinks)
                ps_admin = PSAdmin(PS, self.admin_site)
                text_with_links, object_names = ps_admin._parse_hyperlinks(qu_obj.answer, 'qu')
                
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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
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

    def changelist_view(self, request, extra_context=None):
        """Override changelist_view to handle filters and pagination"""
        # Hide main paginators when any filters are active
        has_name_filter = bool(request.GET.get('name_filter'))
        has_answer_filter = bool(request.GET.get('answer_filter'))
        
        extra_context = extra_context or {}
        extra_context['show_main_paginator'] = not (has_name_filter or has_answer_filter)
        
        # Get the queryset for the current page
        queryset = self.get_queryset(request)
        
        # Calculate the maximum name length for the current page
        max_name_length = 0
        if queryset.exists():
            max_name_length = max(len(obj.name) for obj in queryset)
        
        # Add the calculated width to extra_context
        extra_context = extra_context or {}
        extra_context['name_column_width'] = max_name_length
        
        # Add dynamic CSS to the context
        if max_name_length > 0:
            dynamic_css = f"""
            <style>
                /* Dynamic column width for name column */
                #result_list th.column-name,
                #result_list td.field-name,
                .column-name {{
                    width: {max_name_length + 2}ch !important;
                    min-width: {max_name_length + 2}ch !important;
                    max-width: {max_name_length + 2}ch !important;
                }}
            </style>
            """
            extra_context['dynamic_css'] = mark_safe(dynamic_css)
        
        return super().changelist_view(request, extra_context)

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

    def answer_toggle(self, obj):
        """Display answer with toggle functionality, hyperlink support, and tag management"""
        if not obj.answer:
            return '-'
        
        # Parse the answer content to extract tags section
        answer_content, tags_section = self._extract_tags_section(obj.answer)
        
        # Render the main content with toggle functionality
        main_content = self._render_toggle_column(answer_content, obj.id, 'answer', always_untoggled=True)
        
        # Parse and display tags with add/remove buttons
        tags_display = self._render_tags_section(obj.id, tags_section)
        
        # Combine main content and tags
        result = f'<div class="field-answer_toggle">{main_content}{tags_display}</div>'
        return mark_safe(result)
    
    answer_toggle.short_description = 'Answer'

    def _extract_tags_section(self, text):
        """Extract the #Tags: section from the answer content"""
        if not text:
            return text, ""
        
        import re
        
        # Look for #Tags: section at the end of the text
        pattern = r'(.*?)(\n#Tags:.*?)$'
        match = re.search(pattern, text, re.DOTALL)
        
        if match:
            # Preserve the original main content exactly as it was (don't strip)
            main_content = match.group(1)
            tags_section = match.group(2)
        else:
            # No tags section found, preserve the original text exactly
            main_content = text
            tags_section = ""
        
        # Create a clean version of main_content for display (without #Tags: sections)
        # but preserve the original content structure
        display_content = main_content
        
        # Remove any #Tags: sections from the display content to prevent toggle issues
        display_content = re.sub(r'\n#Tags:.*?(?=\n|$)', '', display_content, flags=re.DOTALL)
        display_content = re.sub(r'#Tags:.*?(?=\n|$)', '', display_content, flags=re.DOTALL)
        display_content = re.sub(r'\n\s*\n', '\n', display_content)  # Clean up double line breaks
        
        # Final cleanup: remove any lines that start with #Tags: anywhere in the display content
        lines = display_content.split('\n')
        cleaned_lines = []
        for line in lines:
            if not line.strip().startswith('#Tags:'):
                cleaned_lines.append(line)
        display_content = '\n'.join(cleaned_lines).strip()
        
        return display_content, tags_section

    def _render_tags_section(self, obj_id, tags_section):
        """Render the tags section with add/remove buttons"""
        if not tags_section:
            # No tags section exists, show just the add button
            return f'''
                <div class="field-tags-section" style="margin-top: 10px; padding: 10px; background: #f9f9f9; border-radius: 5px;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="color: #999;">No tags</span>
                        <button type="button" onclick="showAddOptions('{obj_id}')" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">+</button>
                        <button type="button" onclick="showRemoveOptions('{obj_id}')" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">-</button>
                    </div>
                </div>
            '''
        
        # Parse existing tags and hyperlinks (remove the #Tags: header from display)
        import re
        # Remove the #Tags: header from the tags_section for display purposes
        clean_tags_section = re.sub(r'^#Tags:\s*', '', tags_section.strip())
        
        # Parse tags
        tag_pattern = r'\[object=tag_(\d+)_(\d+)\](.*?)\[/object\]'
        tag_matches = re.findall(tag_pattern, clean_tags_section)
        
        # Parse PS hyperlinks
        ps_pattern = r'\[object=ps_(\d+)_(\d+)\](.*?)\[/object\]'
        ps_matches = re.findall(ps_pattern, clean_tags_section)
        
        # Build the display with colored links
        links = []
        
        # Process tags
        for code, instance, name in tag_matches:
            # Get the tag color
            try:
                from .models import Tag
                tag = Tag.objects.get(id=code)
                color = tag.rgb if tag.rgb else '#666666'
            except Tag.DoesNotExist:
                color = '#666666'
            
            # Create hyperlink to search-by-hyperlink (same as in fileable_under_display)
            from django.urls import reverse
            url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={code}'
            link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{name}</a>'
            links.append(link_html)
        
        # Process PS hyperlinks
        for ps_id, instance, name in ps_matches:
            # Create hyperlink to search-by-hyperlink for PS
            from django.urls import reverse
            url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=ps&code={ps_id}'
            link_html = f'<a href="{url}" target="_blank" style="color: #007cba; text-decoration: none; font-weight: bold;">{name}</a>'
            links.append(link_html)
        
        # Join all links
        links_html = ' '.join(links) if links else '<span style="color: #999;">No tags</span>'
        
        return f'''
            <div class="field-tags-section" style="margin-top: 10px; padding: 10px; background: #f9f9f9; border-radius: 5px;">
                <div style="display: flex; align-items: center; gap: 8px;">
                    {links_html}
                    <button type="button" onclick="showAddOptions('{obj_id}')" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">+</button>
                    <button type="button" onclick="showRemoveOptions('{obj_id}')" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">-</button>
                </div>
            </div>
        '''

    def _render_toggle_column(self, text, obj_id, col_name, always_untoggled=True):
        if not text:
            return '-'
        
        # Parse hyperlinks in the text
        text_with_links, object_names = self._parse_hyperlinks(text, 'qu')
        
        # Clean the content while preserving line breaks
        import re
        # Remove leading/trailing whitespace but preserve internal line breaks
        text_with_links = text_with_links.strip()  # Remove leading/trailing whitespace
        # Normalize internal whitespace - preserve line breaks but remove excessive spaces
        text_with_links = re.sub(r'[ \t]+', ' ', text_with_links)  # Replace multiple spaces/tabs with single space
        
        names_html = ''
        if object_names:
            names_html = '<div class="linked-names-below">' + ''.join(
                f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline;">{n["name"]}</a>' for n in object_names
            ) + '</div>'
        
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
            item_content_with_links, item_object_names = self._parse_hyperlinks(item_content, 'qu')
            # Clean the content while preserving line breaks
            import re
            # Remove leading/trailing whitespace but preserve internal line breaks
            item_content_with_links = item_content_with_links.strip()  # Remove leading/trailing whitespace
            # Normalize internal whitespace - preserve line breaks but remove excessive spaces
            item_content_with_links = re.sub(r'[ \t]+', ' ', item_content_with_links)  # Replace multiple spaces/tabs with single space
            
            item_names_html = ''
            if item_object_names:
                item_names_html = '<div class="linked-names-below">' + ''.join(
                    f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline;">{n["name"]}</a>' for n in item_object_names
                ) + '</div>'
            
            # All headers should be toggle buttons (collapsed by default)
            html_parts.append(f'<div class="toggle-content" data-id="{col_name}-{obj_id}-{i}"><button type="button" class="toggle-header-btn">{item_name}</button><div class="toggle-full" style="display:none;">{item_content_with_links}</div></div>')
        
        html_parts_str = "".join(html_parts)
        result = f'<div class="toggle-group">{html_parts_str}{names_html}</div>'
        return mark_safe(result)

    def _split_sections(self, text):
        """Split text into sections based on # markers"""
        if not text:
            return []
        
        # Split by # but keep the # in the result
        sections = []
        lines = text.split('\n')
        current_section = []
        
        for line in lines:
            if line.strip().startswith('#'):
                if current_section:
                    sections.append('\n'.join(current_section))
                current_section = [line]
            else:
                current_section.append(line)
        
        if current_section:
            sections.append('\n'.join(current_section))
        
        return sections

    def _parse_hyperlinks(self, text, current_table=None):
        """Parse hyperlinks using the shared utility class."""
        return HyperlinkUtils.parse_hyperlinks(text)

    def get_export_fields(self):
        """Custom export fields for QU model."""
        return {
            'id': 'ID',
            'name': 'Name',
            'answer': 'Answer'
        }
    
    def get_export_field_values(self, obj):
        """Custom field values for QU export."""
        return [
            obj.id,
            obj.name,
            obj.answer
        ]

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
        
        # Available columns for QU
        available_columns = {
            'id': 'ID (Primary Key)',
            'name': 'Name',
            'answer': 'Answer'
        }
        
        # If this is a POST request with column selection
        if request.method == 'POST' and 'columns' in request.POST:
            selected_columns = request.POST.getlist('columns')
            include_id = request.POST.get('include_id') == 'on'
            
            # Always include the unique identifier if requested or if it's selected
            if include_id or 'id' in selected_columns:
                if 'id' not in selected_columns:
                    selected_columns.insert(0, 'id')
            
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
            'title': f'Select Columns for QU Export',
            'queryset': queryset,
            'available_columns': available_columns,
            'model_type': 'QU',
            'site_title': self.admin_site.site_title,
            'site_header': self.admin_site.site_header,
        }
        
        return render(request, 'admin/select_columns_export.html', context)
    export_selected_columns_to_csv.short_description = "Export selected records with column selection"

    def get_tag_list(self, request):
        """Return JSON list of all Tag records"""
        from django.http import JsonResponse
        from django.views.decorators.csrf import csrf_exempt
        from django.utils.decorators import method_decorator
        
        @method_decorator(csrf_exempt, name='dispatch')
        class CSRFExemptView:
            pass
        
        try:
            tags = Tag.objects.all().values('code', 'name', 'rgb')[:1000]  # Limit to 1000 records
            return JsonResponse({
                'success': True,
                'tags': list(tags)
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })

    def add_tag_to_answer(self, request):
        """AJAX view to add a tag to a QU answer"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                tag_code = data.get('tag_code')
                
                if not qu_id or not tag_code:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Get the tag
                try:
                    tag = Tag.objects.get(id=tag_code)
                except Tag.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'Tag with code "{tag_code}" not found.'})
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                # Check if tag already exists
                if tags_section:
                    pattern = rf'\[object=tag_{tag_code}_(\d+)\]'
                    existing_instances = re.findall(pattern, tags_section)
                    if existing_instances:
                        return JsonResponse({'success': False, 'error': f'Tag "{tag.name}" is already added to this answer.'})
                
                # Count instances for this tag
                instance_count = 1
                if tags_section:
                    pattern = rf'\[object=tag_{tag_code}_(\d+)\]'
                    existing_instances = re.findall(pattern, tags_section)
                    if existing_instances:
                        instance_count = max(int(inst) for inst in existing_instances) + 1
                
                # Create the new tag link
                new_tag_link = f'[object=tag_{tag_code}_{instance_count}]{tag.name}[/object]'
                
                # Update the answer content
                if tags_section:
                    # Tags section exists, add to it
                    if tags_section.endswith('\n'):
                        new_tags_section = tags_section.rstrip() + ' ' + new_tag_link + '\n'
                    else:
                        new_tags_section = tags_section + ' ' + new_tag_link + '\n'
                else:
                    # No tags section, create one
                    new_tags_section = f'\n#Tags: {new_tag_link}\n'
                
                # Combine content and tags
                new_answer = answer_content + new_tags_section
                
                # Save the updated answer
                qu.answer = new_answer
                qu.save()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Successfully added tag "{tag.name}" to answer'
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def add_multiple_tags_to_answer(self, request):
        """AJAX view to add multiple tags to a QU answer in a single operation"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                tag_ids = data.get('tag_ids', [])
                
                if not qu_id or not tag_ids:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                # Process each tag
                added_tags = []
                skipped_tags = []
                
                for tag_code in tag_ids:
                    # Get the tag
                    try:
                        tag = Tag.objects.get(id=tag_code)
                    except Tag.DoesNotExist:
                        skipped_tags.append(f'Tag with code "{tag_code}" not found.')
                        continue
                    
                    # Check if tag already exists
                    if tags_section:
                        pattern = rf'\[object=tag_{tag_code}_(\d+)\]'
                        existing_instances = re.findall(pattern, tags_section)
                        if existing_instances:
                            skipped_tags.append(f'Tag "{tag.name}" is already added.')
                            continue
                    
                    # Count instances for this tag
                    instance_count = 1
                    if tags_section:
                        pattern = rf'\[object=tag_{tag_code}_(\d+)\]'
                        existing_instances = re.findall(pattern, tags_section)
                        if existing_instances:
                            instance_count = max(int(inst) for inst in existing_instances) + 1
                    
                    # Create the new tag link
                    new_tag_link = f'[object=tag_{tag_code}_{instance_count}]{tag.name}[/object]'
                    
                    # Add to tags section
                    if tags_section:
                        # Remove the #Tags: header temporarily to add the new tag
                        clean_tags_section = re.sub(r'^#Tags:\s*', '', tags_section)
                        tags_section = f'\n#Tags: {clean_tags_section.strip()} {new_tag_link}\n'
                    else:
                        tags_section = f'\n#Tags: {new_tag_link}\n'
                    
                    added_tags.append(tag.name)
                
                # Combine content and tags
                new_answer = answer_content + tags_section
                
                # Save the updated answer
                qu.answer = new_answer
                qu.save()
                
                # Prepare response message
                if added_tags and skipped_tags:
                    message = f'Successfully added: {", ".join(added_tags)}. Skipped: {", ".join(skipped_tags)}'
                elif added_tags:
                    message = f'Successfully added tags: {", ".join(added_tags)}'
                else:
                    message = f'No tags were added. Skipped: {", ".join(skipped_tags)}'
                
                return JsonResponse({
                    'success': True, 
                    'message': message,
                    'added_count': len(added_tags),
                    'skipped_count': len(skipped_tags)
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def remove_tag_from_answer(self, request):
        """AJAX view to remove a tag from a QU answer"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                tag_code = data.get('tag_code')
                instance = data.get('instance')
                
                if not qu_id or not tag_code or instance is None:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Get the tag name for the response message
                try:
                    tag = Tag.objects.get(id=tag_code)
                    tag_name = tag.name
                except Tag.DoesNotExist:
                    tag_name = f"Tag {tag_code}"
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                if not tags_section:
                    return JsonResponse({'success': False, 'error': 'No tags to remove'})
                
                # Remove the specific tag instance
                pattern = rf'\[object=tag_{tag_code}_{instance}\][^[]*\[/object\]'
                new_tags_section = re.sub(pattern, '', tags_section)
                
                # Clean up any double spaces that might result from removal
                new_tags_section = re.sub(r' +', ' ', new_tags_section)
                new_tags_section = new_tags_section.strip()
                
                # Check if any tags remain
                if not re.search(r'\[object=tag_', new_tags_section):
                    # No tags left, remove the entire #Tags: section
                    new_answer = answer_content
                else:
                    # Tags remain, update the section
                    new_answer = answer_content + '\n' + new_tags_section + '\n'
                
                # Save the updated answer
                qu.answer = new_answer
                qu.save()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Successfully removed tag "{tag_name}" (instance {instance}) from answer'
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def get_answer_tags(self, request):
        """Return JSON list of tags for a specific QU answer"""
        from django.http import JsonResponse
        import re
        
        if request.method == 'GET':
            try:
                qu_id = request.GET.get('qu_id')
                if not qu_id:
                    return JsonResponse({'success': False, 'error': 'Missing qu_id parameter'})
                
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Extract tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                if not tags_section:
                    return JsonResponse({'success': True, 'tags': []})
                
                # Parse hyperlinks to get object names and their instances
                pattern = r'\[object=tag_([^_]+)_(\d+)\](.*?)\[/object\]'
                matches = re.findall(pattern, tags_section)
                
                tags = []
                for code, instance, name in matches:
                    # Get the tag to get its RGB color
                    try:
                        tag = Tag.objects.get(id=code)
                        rgb_color = tag.rgb if tag.rgb else '#666666'
                    except Tag.DoesNotExist:
                        rgb_color = '#666666'
                    
                    tags.append({
                        'code': code,
                        'instance': instance,
                        'name': name,
                        'rgb': rgb_color
                    })
                
                return JsonResponse({
                    'success': True,
                    'tags': tags
                })
                
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only GET method allowed'})

    def get_ps_list(self, request):
        """Return JSON list of PS records for hyperlink search"""
        from django.http import JsonResponse
        
        try:
            search_term = request.GET.get('search', '').strip()
            
            if search_term:
                # Search PS records by name
                ps_records = PS.objects.filter(name__icontains=search_term).values('id', 'name')[:50]
            else:
                # Return empty list if no search term
                ps_records = []
            
            return JsonResponse({
                'success': True,
                'ps_records': list(ps_records)
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })

    def add_hyperlink_to_answer(self, request):
        """AJAX view to add a hyperlink to a QU answer"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                ps_id = data.get('ps_id')
                text_to_link = data.get('text_to_link')
                
                if not qu_id or not ps_id or not text_to_link:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Get the PS record
                try:
                    ps = PS.objects.get(id=ps_id)
                except PS.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'PS with id "{ps_id}" not found.'})
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                # Check if the text already has a hyperlink in the tags section
                pattern = rf'\[object=ps_{ps_id}_\d+\]{re.escape(text_to_link)}\[/object\]'
                if tags_section and re.search(pattern, tags_section):
                    return JsonResponse({'success': False, 'error': f'Text "{text_to_link}" already has a hyperlink to this PS record.'})
                
                # Count instances for this PS in the tags section
                instance_count = 1
                pattern = rf'\[object=ps_{ps_id}_(\d+)\]'
                existing_instances = re.findall(pattern, tags_section) if tags_section else []
                if existing_instances:
                    instance_count = max(int(inst) for inst in existing_instances) + 1
                
                # Create the hyperlink
                hyperlink = f'[object=ps_{ps_id}_{instance_count}]{text_to_link}[/object]'
                
                # Update the tags section
                if tags_section:
                    # Tags section exists, add to it
                    # Remove the #Tags: header temporarily to add the new hyperlink
                    clean_tags_section = re.sub(r'^#Tags:\s*', '', tags_section)
                    new_tags_section = f'\n#Tags: {clean_tags_section.strip()} {hyperlink}\n'
                else:
                    # No tags section, create one
                    new_tags_section = f'\n#Tags: {hyperlink}\n'
                
                # Combine content and tags
                new_answer = answer_content + new_tags_section
                
                # Save the updated answer
                qu.answer = new_answer
                qu.save()
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Successfully added hyperlink to "{text_to_link}"'
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def add_multiple_hyperlinks_to_answer(self, request):
        """AJAX view to add multiple PS hyperlinks to a QU answer in a single operation"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                hyperlinks = data.get('hyperlinks', [])  # Array of {ps_id, text_to_link}
                
                if not qu_id or not hyperlinks:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                # Process each hyperlink
                added_hyperlinks = []
                skipped_hyperlinks = []
                
                for hyperlink_data in hyperlinks:
                    ps_id = hyperlink_data.get('ps_id')
                    text_to_link = hyperlink_data.get('text_to_link')
                    
                    if not ps_id or not text_to_link:
                        skipped_hyperlinks.append(f'Missing ps_id or text_to_link')
                        continue
                    
                    # Get the PS record
                    try:
                        ps = PS.objects.get(id=ps_id)
                    except PS.DoesNotExist:
                        skipped_hyperlinks.append(f'PS with id "{ps_id}" not found.')
                        continue
                    
                    # Check if the text already has a hyperlink in the tags section
                    pattern = rf'\[object=ps_{ps_id}_\d+\]{re.escape(text_to_link)}\[/object\]'
                    if tags_section and re.search(pattern, tags_section):
                        skipped_hyperlinks.append(f'Text "{text_to_link}" already has a hyperlink to this PS record.')
                        continue
                    
                    # Count instances for this PS in the tags section
                    instance_count = 1
                    pattern = rf'\[object=ps_{ps_id}_(\d+)\]'
                    existing_instances = re.findall(pattern, tags_section) if tags_section else []
                    if existing_instances:
                        instance_count = max(int(inst) for inst in existing_instances) + 1
                    
                    # Create the hyperlink
                    hyperlink = f'[object=ps_{ps_id}_{instance_count}]{text_to_link}[/object]'
                    
                    # Add to tags section
                    if tags_section:
                        # Remove the #Tags: header temporarily to add the new hyperlink
                        clean_tags_section = re.sub(r'^#Tags:\s*', '', tags_section)
                        tags_section = f'\n#Tags: {clean_tags_section.strip()} {hyperlink}\n'
                    else:
                        tags_section = f'\n#Tags: {hyperlink}\n'
                    
                    added_hyperlinks.append(text_to_link)
                
                # Combine content and tags
                new_answer = answer_content + tags_section
                
                # Save the updated answer
                qu.answer = new_answer
                qu.save()
                
                # Prepare response message
                if added_hyperlinks and skipped_hyperlinks:
                    message = f'Successfully added: {", ".join(added_hyperlinks)}. Skipped: {", ".join(skipped_hyperlinks)}'
                elif added_hyperlinks:
                    message = f'Successfully added hyperlinks: {", ".join(added_hyperlinks)}'
                else:
                    message = f'No hyperlinks were added. Skipped: {", ".join(skipped_hyperlinks)}'
                
                return JsonResponse({
                    'success': True, 
                    'message': message,
                    'added_count': len(added_hyperlinks),
                    'skipped_count': len(skipped_hyperlinks)
                })
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def remove_hyperlink_from_answer(self, request):
        """AJAX view to remove a hyperlink from a QU answer"""
        from django.http import JsonResponse
        import json
        import re
        
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                text_to_unlink = data.get('text_to_unlink')
                
                if not qu_id or not text_to_unlink:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': f'QU with id "{qu_id}" not found.'})
                
                # Extract current content and tags section
                answer_content, tags_section = self._extract_tags_section(qu.answer)
                
                if not tags_section:
                    return JsonResponse({'success': False, 'error': f'No tags section found in answer'})
                
                # Find and remove the hyperlink from tags section
                pattern = rf'\[object=ps_[^_]+_\d+\]{re.escape(text_to_unlink)}\[/object\]'
                if re.search(pattern, tags_section):
                    new_tags_section = re.sub(pattern, text_to_unlink, tags_section)
                    
                    # Clean up the tags section if it's empty
                    if re.sub(r'#Tags:\s*', '', new_tags_section).strip() == '':
                        # No tags left, remove the entire tags section
                        new_answer = answer_content
                    else:
                        # Combine content and updated tags
                        new_answer = answer_content + new_tags_section
                    
                    # Save the updated answer
                    qu.answer = new_answer
                    qu.save()
                    
                    return JsonResponse({
                        'success': True, 
                        'message': f'Successfully removed hyperlink from "{text_to_unlink}"'
                    })
                else:
                    return JsonResponse({'success': False, 'error': f'No hyperlink found for text "{text_to_unlink}"'})
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})


class ImportExportLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'status', 'message')
    readonly_fields = ('timestamp', 'user', 'action', 'status', 'message', 'details')
    search_fields = ('user__username', 'action', 'status', 'message', 'details')
    list_filter = ('action', 'status', 'user')
    ordering = ('-timestamp',)
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

class BatchTagLogAdmin(admin.ModelAdmin):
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
    list_display = ('user', 'formatted_timestamp', 'command_type', 'tag_names_preview', 'snippets_preview', 'results_summary', 're_execute_button')
    readonly_fields = ('timestamp', 'user', 'command_type', 'tag_codes', 'tag_names', 'snippets', 'total_ps_processed', 'total_tags_added', 'total_tags_removed', 'total_skipped', 'details', 'execution_time_ms')
    search_fields = ('user__username', 'command_type', 'tag_names', 'snippets', 'details')
    list_filter = ('command_type', 'user', 'timestamp')
    ordering = ('-timestamp',)
    list_per_page = 25
    change_list_template = 'admin/core/batchtagcommandlog/change_list.html'
    
    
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
    
    def results_summary(self, obj):
        """Show a summary of results"""
        if obj.command_type == 'add':
            return f"Added: {obj.total_tags_added}, Skipped: {obj.total_skipped}"
        else:
            return f"Removed: {obj.total_tags_removed}, Skipped: {obj.total_skipped}"
    results_summary.short_description = 'Results'
    
    def re_execute_button(self, obj):
        """Show re-execute buttons"""
        if obj.can_re_execute():
            return format_html(
                '<div style="display: flex; gap: 5px; flex-wrap: wrap;">'
                '<button onclick="previewReExecute({})" class="button" style="background: #28a745; color: white; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-size: 12px; font-weight: 500; border: 1px solid #1e7e34; display: inline-block; transition: all 0.2s ease; cursor: pointer;" onmouseover="this.style.background=\'#218838\'; this.style.transform=\'translateY(-1px)\';" onmouseout="this.style.background=\'#28a745\'; this.style.transform=\'translateY(0)\';">Preview & Re-execute</button>'
                '<button onclick="reExecuteForAllFilters({})" class="button" style="background: #007cba; color: white; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-size: 12px; font-weight: 500; border: 1px solid #005a87; display: inline-block; transition: all 0.2s ease; cursor: pointer;" onmouseover="this.style.background=\'#005a87\'; this.style.transform=\'translateY(-1px)\';" onmouseout="this.style.background=\'#007cba\'; this.style.transform=\'translateY(0)\';">Apply to All PS Filters</button>'
                '</div>', 
                obj.id, obj.id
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
            path('re-execute/<int:command_id>/', self.re_execute_view, name='re_execute'),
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
            
            if command_log.command_type == 'add':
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
            
            elif command_log.command_type == 'remove':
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
        re_execute_all_id = request.GET.get('re_execute_all')
        
        if re_execute_id:
            try:
                command_log = BatchTagCommandLog.objects.get(id=re_execute_id)
                if command_log.can_re_execute():
                    # Re-execute the command with original filters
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
        
        elif re_execute_all_id:
            try:
                command_log = BatchTagCommandLog.objects.get(id=re_execute_all_id)
                if command_log.can_re_execute():
                    # Re-execute the command for ALL PS entries (ignore original filters)
                    success, message = self.re_execute_command_for_all(request, command_log)
                    if success:
                        self.message_user(request, f"Command re-executed for ALL PS entries successfully: {message}")
                    else:
                        self.message_user(request, f"Failed to re-execute command for all PS entries: {message}", level='ERROR')
                else:
                    missing_tags = command_log.get_missing_tags()
                    self.message_user(request, f"Cannot re-execute: missing tags {', '.join(missing_tags)}", level='ERROR')
            except BatchTagCommandLog.DoesNotExist:
                self.message_user(request, "Command not found", level='ERROR')
        
        return super().changelist_view(request, extra_context)
    
    def get_ps_records_for_filters(self, text_filters):
        """Get PS records that match the given text filters"""
        from core.models import PS
        
        if not text_filters:
            # If no filters, return all PS records
            return PS.objects.all()
        
        # Filter PS records by name prefixes
        from django.db.models import Q
        query = Q()
        for filter_name in text_filters:
            query |= Q(name__startswith=filter_name)
        
        return PS.objects.filter(query)
    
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
            if command_log.command_type == 'add':
                return self.re_execute_add_command(request, command_log, tags)
            elif command_log.command_type == 'remove':
                return self.re_execute_remove_command(request, command_log, tags)
            else:
                return False, "Unknown command type"
                
        except Exception as e:
            return False, str(e)
    
    def re_execute_command_for_all(self, request, command_log):
        """Re-execute a batch tagging command for ALL PS entries (ignore original filters)"""
        from core.models import PS, Tag
        import time
        
        start_time = time.time()
        
        try:
            # Get tag objects
            tags = Tag.objects.filter(code__in=command_log.tag_codes)
            if tags.count() != len(command_log.tag_codes):
                return False, "Some tags no longer exist"
            
            # Execute the command for ALL PS entries (ignore original filters)
            if command_log.command_type == 'add':
                return self.re_execute_add_command_for_all(request, command_log, tags)
            elif command_log.command_type == 'remove':
                return self.re_execute_remove_command_for_all(request, command_log, tags)
            else:
                return False, "Unknown command type"
                
        except Exception as e:
            return False, str(e)
    
    def re_execute_add_command_for_all(self, request, command_log, tags):
        """Re-execute an add command for ALL PS entries"""
        from core.models import PS, BatchTagCommandLog
        import time
        
        start_time = time.time()
        updated_count = 0
        total_tags_added = 0
        total_skipped = 0
        
        # Process ALL PS records (ignore original filters)
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            # Use the existing batch tag service to add annotations
            from core.services.batch_tag_service import BatchTagService
            batch_service = BatchTagService()
            
            # Generate Morpheus data for snippets if available
            morpheus_data = None
            if command_log.snippets:
                try:
                    from core.services.morpheus_service import MorpheusService
                    morpheus_service = MorpheusService()
                    
                    # Generate Morpheus analysis for all unique snippets
                    disambiguation_data = {}
                    analysis_data = {}
                    
                    for snippet in command_log.snippets:
                        if snippet:  # Skip empty snippets
                            try:
                                # Analyze the snippet with Morpheus
                                result = morpheus_service.analyze_greek_form(snippet)
                                if result['success']:
                                    # Store disambiguation data
                                    if result.get('disambiguation'):
                                        disambiguation_data.update(result['disambiguation'])
                                    
                                    # Store analysis data
                                    if result.get('analysis'):
                                        analysis_data.update(result['analysis'])
                                        
                            except Exception as e:
                                logger.warning(f"Failed to analyze snippet '{snippet}' with Morpheus: {e}")
                    
                    # Create morpheus_data structure
                    if disambiguation_data or analysis_data:
                        morpheus_data = {
                            'disambiguation': disambiguation_data,
                            'analysis': analysis_data
                        }
                        
                except Exception as e:
                    logger.warning(f"Failed to generate Morpheus data: {e}")
            
            annotations_added, skipped_count = batch_service._add_annotations_to_record(
                ps, 
                tags, 
                'ps',  # model_name
                request.user,
                command_log.snippets,
                morpheus_data=morpheus_data
            )
            
            total_tags_added += annotations_added
            total_skipped += skipped_count
            
            if annotations_added > 0 or skipped_count > 0:
                updated_count += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='add',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            text_filters=[],  # Empty filters means all PS entries
            total_ps_processed=updated_count,
            total_tags_added=total_tags_added,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id} for ALL PS entries (ignoring original filters)',
            execution_time_ms=execution_time
        )
        
        return True, f"Re-executed for ALL PS entries. Added {total_tags_added} tags, skipped {total_skipped} duplicates, processed {updated_count} PS records."
    
    def re_execute_remove_command_for_all(self, request, command_log, tags):
        """Re-execute a remove command for ALL PS entries"""
        from core.models import PS, BatchTagCommandLog
        import time
        
        start_time = time.time()
        updated_count = 0
        total_tags_removed = 0
        total_skipped = 0
        
        # Process ALL PS records (ignore original filters)
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            # Use the existing batch tag service to remove annotations
            from core.services.batch_tag_service import BatchTagService
            batch_service = BatchTagService()
            
            annotations_removed, skipped_count = batch_service._remove_annotations_from_record(
                ps, 
                tags, 
                command_log.snippets, 
                request.user
            )
            
            total_tags_removed += annotations_removed
            total_skipped += skipped_count
            
            if annotations_removed > 0 or skipped_count > 0:
                updated_count += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='remove',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            text_filters=[],  # Empty filters means all PS entries
            total_ps_processed=updated_count,
            total_tags_removed=total_tags_removed,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id} for ALL PS entries (ignoring original filters)',
            execution_time_ms=execution_time
        )
        
        return True, f"Re-executed for ALL PS entries. Removed {total_tags_removed} tags, skipped {total_skipped} duplicates, processed {updated_count} PS records."
    
    def re_execute_add_command(self, request, command_log, tags):
        """Re-execute an add command"""
        from core.models import PS, BatchTagLog
        import re
        import time
        
        start_time = time.time()
        updated_count = 0
        total_tags_added = 0
        total_skipped = 0
        
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            text = ps.content_text
            modified = False
            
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
                        # Log this as a skipped partial word match
                        for tag in tags:
                            BatchTagLog.objects.create(
                                user=request.user,
                                action='skip',
                                tag_name=tag.name,
                                snippet=matched_text,
                                ps_name=ps.name,
                                details=f'Re-executed command - Skipped: Partial word match for snippet "{snippet}" in "{matched_text}"'
                            )
                        total_skipped += len(tags)
                        continue
                    
                    # Check for existing tags and filter out duplicates
                    has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                        text, matched_text, tags
                    )
                    
                    # Skip if no new tags to add (all are duplicates)
                    if not new_tags_to_add:
                        # Log skipped action
                        for tag in tags:
                            BatchTagLog.objects.create(
                                user=request.user,
                                action='skip',
                                tag_name=tag.name,
                                snippet=matched_text,
                                ps_name=ps.name,
                                details=f'Re-executed command - Skipped: All tags already exist for snippet "{matched_text}"'
                            )
                        total_skipped += len(tags)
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
                        
                        text = text.replace(existing_hyperlink, new_hyperlink)
                        modified = True
                        
                        # Log each tag addition
                        for tag in new_tags_to_add:
                            BatchTagLog.objects.create(
                                user=request.user,
                                action='add',
                                tag_name=tag.name,
                                snippet=matched_text,
                                ps_name=ps.name,
                                details=f'Re-executed command - Added to existing hyperlink. Original: {existing_hyperlink}, New: {new_hyperlink}'
                            )
                        total_tags_added += len(new_tags_to_add)
                    else:
                        # Additional check: if there's already a hyperlink for this exact snippet, skip it
                        exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                        if re.search(exact_hyperlink_pattern, text):
                            # Log skipped action
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Re-executed command - Skipped: Hyperlink already exists for snippet "{matched_text}"'
                                )
                            total_skipped += len(tags)
                            continue
                        
                        # Create new hyperlink with only the new tags
                        object_list = [f'Tag_{tag.code}_1' for tag in new_tags_to_add]
                        objects_str = '|'.join(object_list)
                        new_hyperlink = f'[object={objects_str}]{matched_text}[/object]'
                        
                        # Replace the snippet with the hyperlink
                        text = text[:start_pos] + new_hyperlink + text[end_pos:]
                        modified = True
                        
                        # Log each tag addition
                        for tag in new_tags_to_add:
                            BatchTagLog.objects.create(
                                user=request.user,
                                action='add',
                                tag_name=tag.name,
                                snippet=matched_text,
                                ps_name=ps.name,
                                details=f'Re-executed command - Created new hyperlink: {new_hyperlink}'
                            )
                        total_tags_added += len(new_tags_to_add)
            
            if modified:
                ps.content_text = text
                ps.save()
                updated_count += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='add',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            total_ps_processed=updated_count,
            total_tags_added=total_tags_added,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id}',
            execution_time_ms=execution_time
        )
        
        if updated_count == 0 and total_tags_added == 0:
            return True, f"Nothing to execute - all {total_skipped} operations were skipped (tags already exist or no valid matches found)"
        else:
            return True, f"Updated {updated_count} PS records, added {total_tags_added} tags, skipped {total_skipped}"
    
    def re_execute_remove_command(self, request, command_log, tags):
        """Re-execute a remove command"""
        from core.models import PS, BatchTagLog
        import re
        import time
        
        start_time = time.time()
        updated_count = 0
        total_tags_removed = 0
        total_skipped = 0
        
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            text = ps.content_text
            modified = False
            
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
                    # Log the tag removals
                    for tag in tags_to_remove:
                        BatchTagLog.objects.create(
                            user=request.user,
                            action='remove',
                            tag_name=tag.name,
                            snippet=hyperlink_text,
                            ps_name=ps.name,
                            details=f'Re-executed command - Removed from hyperlink: {match.group(0)}'
                        )
                    
                    # Remove these tags from the objects list
                    objects_list = objects_str.split('|')
                    for tag in tags_to_remove:
                        tag_pattern = f'Tag_{tag.code}_1'
                        objects_list = [obj for obj in objects_list if obj != tag_pattern]
                    
                    if len(objects_list) > 0:
                        # Update the hyperlink with remaining tags
                        new_objects_str = '|'.join(objects_list)
                        new_hyperlink = f'[object={new_objects_str}]{hyperlink_text}[/object]'
                        text = text.replace(match.group(0), new_hyperlink)
                    else:
                        # Remove the entire hyperlink if no tags remain
                        text = text.replace(match.group(0), hyperlink_text)
                    
                    modified = True
                    total_tags_removed += len(tags_to_remove)
            
            if modified:
                ps.content_text = text
                ps.save()
                updated_count += 1
        
        execution_time = int((time.time() - start_time) * 1000)
        
        # Create new command log entry for the re-execution
        BatchTagCommandLog.objects.create(
            user=request.user,
            command_type='remove',
            tag_codes=command_log.tag_codes,
            tag_names=command_log.tag_names,
            snippets=command_log.snippets,
            total_ps_processed=updated_count,
            total_tags_removed=total_tags_removed,
            total_skipped=total_skipped,
            details=f'Re-execution of command {command_log.id}',
            execution_time_ms=execution_time
        )
        
        if updated_count == 0 and total_tags_removed == 0:
            return True, f"Nothing to execute - all {total_skipped} operations were skipped (tags not found or no valid matches)"
        else:
            return True, f"Updated {updated_count} PS records, removed {total_tags_removed} tags, skipped {total_skipped}"
    
# Custom Admin Site with Import/Export functionality
class CustomAdminSite(admin.AdminSite):
    site_header = 'Malaf'
    site_title = 'Malaf Admin'

    def index(self, request, extra_context=None):
        """
        Display the main admin index page with our custom template.
        """
        context = {
            **self.each_context(request),
            **(extra_context or {}),
        }
        
        request.current_app = self.name
        
        return TemplateResponse(
            request,
            'admin/custom_index.html',  # Use our custom template
            context,
        )

    def each_context(self, request):
        """Add custom context for admin pages"""
        context = super().each_context(request)
        
        # Add custom CSS and JavaScript to all admin pages
        context['extra_css'] = '''
        <style>
            /* Hide the navigation sidebar and its toggle button on ALL admin pages */
            #nav-sidebar,
            #toggle-nav-sidebar {
                display: none !important;
                visibility: hidden !important;
                opacity: 0 !important;
                width: 0 !important;
                height: 0 !important;
                position: absolute !important;
                left: -9999px !important;
            }
            
            /* Adjust the main content area to use full width on ALL admin pages */
            .main > .content {
                max-width: 100% !important;
                width: 100% !important;
                margin-left: 0 !important;
                padding-left: 0 !important;
            }
            
            .main.shifted > .content {
                max-width: 100% !important;
                margin-left: 0 !important;
                padding-left: 0 !important;
            }
            
            /* Custom header styling */
            #header {
                background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%) !important;
                color: white !important;
            }
            
            #header a:link, #header a:visited {
                color: white !important;
            }
            
            /* Custom navigation buttons */
            .header-nav {
                display: flex !important;
                align-items: center !important;
                gap: 15px !important;
                margin-left: auto !important;
            }
            
            .header-nav a {
                background: rgba(255, 255, 255, 0.1) !important;
                color: white !important;
                padding: 8px 16px !important;
                border-radius: 4px !important;
                text-decoration: none !important;
                transition: background-color 0.3s ease !important;
                border: 1px solid rgba(255, 255, 255, 0.2) !important;
            }
            
            .header-nav a:hover {
                background: rgba(255, 255, 255, 0.2) !important;
                color: white !important;
            }
            
            /* Branding area */
            #branding {
                display: flex !important;
                align-items: center !important;
                justify-content: space-between !important;
                width: 100% !important;
            }
            
            #site-name {
                display: flex !important;
                align-items: center !important;
            }
            
            #site-name img {
                height: 32px !important;
                width: auto !important;
                border-radius: 4px !important;
                margin-right: 10px !important;
            }
        </style>
        '''
        
        # No longer need to inject navigation via JavaScript since it's now in base_site.html
        context['extra_js'] = ''
        
        return context

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('export-csv/', self.admin_view(self.export_csv_view), name='export_csv'),
            path('import-csv/', self.admin_view(self.import_csv_view), name='import_csv'),
            path('import-csv-upload/', self.admin_view(self.import_csv_upload_view), name='import_csv_upload'),
            path('import-interactive/', self.admin_view(self.import_interactive_view), name='import_interactive'),
            path('import-interactive-upload/', self.admin_view(self.import_interactive_upload_view), name='import_interactive_upload'),
            path('export-columns/', self.admin_view(self.export_columns_view), name='export_columns'),
            path('export-columns-upload/', self.admin_view(self.export_columns_upload_view), name='export_columns_upload'),
            path('import-columns/', self.admin_view(self.import_columns_view), name='import_columns'),

            path('export-without-hyperlinks-upload/', self.admin_view(self.export_without_hyperlinks_upload_view), name='export_without_hyperlinks_upload'),
            path('export-csv-upload/', self.admin_view(self.export_csv_upload_view), name='export_csv_upload'),
            path('download-csv/<str:model_name>/', self.admin_view(self.download_csv_view), name='download_csv'),
            path('hyperlink-options/', self.admin_view(self.hyperlink_options_view), name='hyperlink_options'),
            path('detect-broken-hyperlinks/', self.admin_view(self.detect_broken_hyperlinks_view), name='detect_broken_hyperlinks'),
            path('create-record/', self.admin_view(self.create_record_view), name='create_record'),

            path('import-export-tools/', self.admin_view(self.import_export_tools_view), name='import_export_tools'),

            path('tag-options/', self.admin_view(self.tag_options_view), name='tag_options'),
            path('create-tag/', self.admin_view(self.create_tag_view), name='create_tag'),
            path('tag-visualization/', self.admin_view(self.tag_visualization_view), name='tag_visualization'),
            path('api/tag-visualization-data/', self.admin_view(self.get_tag_visualization_data), name='tag_visualization_data'),
            path('logout/', self.admin_view(self.logout_view), name='logout'),
            # Auto Tag URLs (renamed from batch-tag)
            path('auto/', self.admin_view(batch_tag_view), name='auto_tag'),
            path('auto/preview/', self.admin_view(batch_tag_preview_view), name='auto_tag_preview'),
            path('auto/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='auto_tag_remove_preview'),
            path('auto/add/', self.admin_view(self.batch_tag_add_view), name='auto_tag_add'),
            path('auto/remove/', self.admin_view(batch_tag_remove_view), name='auto_tag_remove'),
            path('auto/tokenize/', self.admin_view(batch_tag_tokenize_view), name='auto_tag_tokenize'),
            path('auto/stop/', self.admin_view(batch_tag_stop_view), name='auto_tag_stop'),
            path('auto/multiple-batch/', self.admin_view(batch_tag_multiple_batch_view), name='auto_tag_multiple_batch'),
            path('auto/text-filters/', self.admin_view(batch_tag_text_filters_view), name='auto_tag_text_filters'),
            path('auto/undo-list/', self.admin_view(batch_tag_undo_list_view), name='auto_tag_undo_list'),
            path('auto/undo/', self.admin_view(batch_tag_undo_view), name='auto_tag_undo'),
            
            # Semi Tag URLs (single-batch operations)
            path('semi/', self.admin_view(batch_tag_view), name='semi_tag'),
            path('semi/preview/', self.admin_view(batch_tag_preview_view), name='semi_tag_preview'),
            path('semi/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='semi_tag_remove_preview'),
            path('semi/add/', self.admin_view(self.batch_tag_add_view), name='semi_tag_add'),
            path('semi/remove/', self.admin_view(batch_tag_remove_view), name='semi_tag_remove'),
            path('semi/tokenize/', self.admin_view(batch_tag_tokenize_view), name='semi_tag_tokenize'),
            path('semi/stop/', self.admin_view(batch_tag_stop_view), name='semi_tag_stop'),
            path('semi/text-filters/', self.admin_view(batch_tag_text_filters_view), name='semi_tag_text_filters'),
            path('semi/undo-list/', self.admin_view(batch_tag_undo_list_view), name='semi_tag_undo_list'),
            path('semi/undo/', self.admin_view(batch_tag_undo_view), name='semi_tag_undo'),

            # Dedicated Batch Remove page (separate from semi page)
            path('semi-remove/', self.admin_view(self.batch_tag_remove_page_view), name='semi_tag_remove_page'),

            path('interactive-tagging/', self.admin_view(self.interactive_tagging_view), name='interactive_tagging'),
            path('apply-interactive-changes/', self.admin_view(self.apply_interactive_changes), name='apply_interactive_changes'),
            path('cleanup-duplicate-tags/', self.admin_view(self.cleanup_duplicate_tags_view), name='cleanup_duplicate_tags'),
            path('create-backup/', self.admin_view(self.create_manual_backup_view), name='create_backup'),

        ]
        final_urls = custom_urls + urls
        return final_urls

    def batch_tag_remove_page_view(self, request):
        """Dedicated page to perform batch remove operations only."""
        from django.shortcuts import render
        from core.models import Tag, PS, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        from django.utils import timezone

        available_tags = Tag.objects.all().order_by('name')
        batch_tag_service = BatchTagService()

        try:
            annotated_records = UnifiedAnnotation.objects.filter(source_type='ps').values('source_id').distinct().count()
        except Exception:
            annotated_records = 0

        context = {
            **self.each_context(request),
            'available_tags': available_tags,
            'total_ps_records': PS.objects.count(),
            'total_tags': Tag.objects.count(),
            'tagged_records': annotated_records,
            'current_date': timezone.now(),
            'title': 'Batch Remove Tags',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }

        return render(request, 'admin/batch_remove.html', context)

    def export_csv_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def import_csv_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def create_manual_backup_view(self, request):
        """Create a manual backup of the database"""
        import os
        import shutil
        from datetime import datetime
        from django.conf import settings
        from django.shortcuts import render
        from django.contrib import messages
        
        if request.method == 'POST':
            try:
                # Create backups directory if it doesn't exist
                backup_dir = 'backups'
                if not os.path.exists(backup_dir):
                    os.makedirs(backup_dir)
                
                # Create timestamped backup filename
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_filename = f'malaf_db_{timestamp}.sqlite3.gz'
                backup_path = os.path.join(backup_dir, backup_filename)
                
                # Get database path
                db_path = settings.DATABASES['default']['NAME']
                
                # Create compressed backup
                import gzip
                with open(db_path, 'rb') as f_in:
                    with gzip.open(backup_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                
                messages.success(request, f'Backup created successfully: {backup_filename}')
                
            except Exception as e:
                messages.error(request, f'Error creating backup: {str(e)}')
        
        context = {
            'title': 'Create Manual Backup',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        
        return render(request, 'admin/create_backup.html', context)

    def import_interactive_view(self, request):
        """Interactive import with duplicate handling"""
        import csv
        import os
        import glob
        from django.conf import settings
        from django.shortcuts import render
        from django.http import JsonResponse
        from .models import ImportExportLog, PS, Tag, QU
        
        if request.method == 'POST':
            action = request.POST.get('action')
            
            if action == 'scan':
                # Scan for duplicates and return them
                duplicates = self.scan_for_duplicates(request)
                return JsonResponse({'duplicates': duplicates})
            
            elif action == 'import':
                # Perform the actual import
                update_choices = request.POST.get('update_choices', '{}')
                field_choices = request.POST.get('field_choices', '{}')
                import json
                update_choices = json.loads(update_choices)
                field_choices = json.loads(field_choices)
                
                result = self.perform_interactive_import(update_choices, field_choices, request)
                return JsonResponse(result)
        
        # GET request - show the interactive import form
        context = {
            'title': 'Interactive CSV Import',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        
        # Add uploaded files information if available
        if 'uploaded_files' in request.session:
            context['uploaded_files'] = request.session['uploaded_files']
            context['clear_existing'] = request.session.get('clear_existing', False)
        
        return render(request, 'admin/interactive_import.html', context)
    
    def scan_for_duplicates(self, request=None):
        """Scan CSV files for potential duplicates"""
        import csv
        import os
        import glob
        from django.conf import settings
        
        duplicates = {
            'ps': [],
            'tag': [],
            'qu': []
        }
        
        # Determine input directory - check session first, then fall back to imports
        input_dir = 'imports'
        if request and 'uploaded_files_dir' in request.session:
            input_dir = request.session['uploaded_files_dir']
        
        # Scan PS duplicates
        ps_file = self.find_latest_csv(input_dir, 'PS')
        if ps_file and os.path.exists(ps_file):
            with open(ps_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = PS.objects.filter(name=row['name']).first()
                        if existing:
                            duplicates['ps'].append({
                                'row': row_num,
                                'name': row['name'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'content_text': existing.content_text or '',
                                    'translations': existing.translations or ''
                                },
                                'new_data': {
                                    'content_text': row.get('content_text', '') or '',
                                    'translations': row.get('translations', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        # Scan Tag duplicates
        tag_file = self.find_latest_csv(input_dir, 'Tag')
        if tag_file and os.path.exists(tag_file):
            with open(tag_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = Tag.objects.filter(code=row['code']).first()
                        if existing:
                            duplicates['tag'].append({
                                'row': row_num,
                                'code': row['code'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'name': existing.name or '',
                                    'fileable_under': existing.fileable_under or '',
                                    'rgb': existing.rgb or '',
                                    'url': existing.url or ''
                                },
                                'new_data': {
                                    'name': row.get('name', '') or '',
                                    'fileable_under': row.get('fileable_under', '') or '',
                                    'rgb': row.get('rgb', '') or '',
                                    'url': row.get('url', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        # Scan QU duplicates
        qu_file = self.find_latest_csv(input_dir, 'QU')
        if qu_file and os.path.exists(qu_file):
            with open(qu_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = QU.objects.filter(name=row['name']).first()
                        if existing:
                            duplicates['qu'].append({
                                'row': row_num,
                                'name': row['name'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'name': existing.name or '',
                                    'answer': existing.answer or ''
                                },
                                'new_data': {
                                    'name': row.get('name', '') or '',
                                    'answer': row.get('answer', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        return duplicates
    
    def perform_interactive_import(self, update_choices, field_choices=None, request=None):
        """Perform import with user choices for duplicates"""
        import csv
        import os
        import glob
        from django.conf import settings
        from core.models import PS, PS2, Tag, QU
        
        if field_choices is None:
            field_choices = {}
        
        results = {
            'imported': {'ps': 0, 'tag': 0, 'qu': 0},
            'updated': {'ps': 0, 'tag': 0, 'qu': 0},
            'skipped': {'ps': 0, 'tag': 0, 'qu': 0},
            'errors': []
        }
        
        # Determine input directory - check session first, then fall back to imports
        input_dir = 'imports'
        if request and 'uploaded_files_dir' in request.session:
            input_dir = request.session['uploaded_files_dir']
        
        # Import PS
        ps_file = self.find_latest_csv(input_dir, 'PS')
        if ps_file and os.path.exists(ps_file):
            with open(ps_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = PS.objects.filter(name=row['name']).first()
                        if existing:
                            choice_key = f"ps_{row_num}"
                            if choice_key in update_choices and update_choices[choice_key]:
                                # Update existing record based on field choices
                                updated = False
                                for field in ['content_text', 'translations']:
                                    field_action_key = f"ps_{row_num}_{field}_action"
                                    if field_action_key in field_choices:
                                        action = field_choices[field_action_key]
                                        new_value = row.get(field, '') or ''
                                        current_value = getattr(existing, field) or ''
                                        
                                        if action == 'overwrite':
                                            setattr(existing, field, new_value)
                                            updated = True
                                        elif action == 'append':
                                            if current_value and new_value:
                                                combined_value = f"{current_value}\n{new_value}"
                                            elif new_value:
                                                combined_value = new_value
                                            else:
                                                combined_value = current_value
                                            setattr(existing, field, combined_value)
                                            updated = True
                                        # 'skip' action does nothing
                                
                                # Handle PS2 fields (editions, commentaries)
                                ps2_updated = False
                                if row.get('editions') or row.get('commentaries'):
                                    ps2, created = PS2.objects.get_or_create(name=existing.name)
                                    
                                    for field in ['editions', 'commentaries']:
                                        field_action_key = f"ps_{row_num}_{field}_action"
                                        if field_action_key in field_choices:
                                            action = field_choices[field_action_key]
                                            new_value = row.get(field, '') or ''
                                            current_value = getattr(ps2, field) or ''
                                            
                                            if action == 'overwrite':
                                                setattr(ps2, field, new_value)
                                                ps2_updated = True
                                            elif action == 'append':
                                                if current_value and new_value:
                                                    combined_value = f"{current_value}\n{new_value}"
                                                elif new_value:
                                                    combined_value = new_value
                                                else:
                                                    combined_value = current_value
                                                setattr(ps2, field, combined_value)
                                                ps2_updated = True
                                            # 'skip' action does nothing
                                    
                                    if ps2_updated:
                                        ps2.save()
                                
                                if updated or ps2_updated:
                                    existing.save()
                                    results['updated']['ps'] += 1
                                else:
                                    results['skipped']['ps'] += 1
                            else:
                                results['skipped']['ps'] += 1
                        else:
                            # Create new record
                            PS.objects.create(
                                name=row['name'],
                                content_text=row.get('content_text', '') or None,
                                name_sort=row.get('name_sort', '') or None,
                                translations=row.get('translations', '') or None
                            )
                            # Create PS2 record for editions and commentaries
                            if row.get('editions') or row.get('commentaries'):
                                PS2.objects.create(
                                    name=row['name'],
                                    editions=row.get('editions', '') or None,
                                    commentaries=row.get('commentaries', '') or None
                                )
                            results['imported']['ps'] += 1
                    except Exception as e:
                        results['errors'].append(f"PS row {row_num}: {str(e)}")
        
        # Import Tag
        tag_file = self.find_latest_csv(input_dir, 'Tag')
        if tag_file and os.path.exists(tag_file):
            with open(tag_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = Tag.objects.filter(code=row['code']).first()
                        if existing:
                            choice_key = f"tag_{row_num}"
                            if choice_key in update_choices and update_choices[choice_key]:
                                # Update existing record based on field choices
                                updated = False
                                for field in ['name', 'fileable_under', 'rgb', 'url']:
                                    field_action_key = f"tag_{row_num}_{field}_action"
                                    if field_action_key in field_choices:
                                        action = field_choices[field_action_key]
                                        new_value = row.get(field, '') or ''
                                        current_value = getattr(existing, field) or ''
                                        
                                        if action == 'overwrite':
                                            setattr(existing, field, new_value)
                                            updated = True
                                        elif action == 'append':
                                            if current_value and new_value:
                                                combined_value = f"{current_value}\n{new_value}"
                                            elif new_value:
                                                combined_value = new_value
                                            else:
                                                combined_value = current_value
                                            setattr(existing, field, combined_value)
                                            updated = True
                                        # 'skip' action does nothing
                                
                                if updated:
                                    existing.save()
                                    results['updated']['tag'] += 1
                                else:
                                    results['skipped']['tag'] += 1
                            else:
                                results['skipped']['tag'] += 1
                        else:
                            # Create new record
                            Tag.objects.create(
                                code=row['code'],
                                name=row['name'],
                                fileable_under=row.get('fileable_under', '') or None,
                                rgb=row.get('rgb', '') or None,
                                url=row.get('url', '') or None
                            )
                            results['imported']['tag'] += 1
                    except Exception as e:
                        results['errors'].append(f"Tag row {row_num}: {str(e)}")
        
        # Import QU (no duplicates to handle)
        qu_file = self.find_latest_csv(input_dir, 'QU')
        if qu_file and os.path.exists(qu_file):
            with open(qu_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    try:
                        QU.objects.create(
                            name=row['name'],
                            answer=row['answer']
                        )
                        results['imported']['qu'] += 1
                    except Exception as e:
                        results['errors'].append(f"QU: {str(e)}")
        
        return results
    
    def find_latest_csv(self, directory, model_name):
        """Find the most recent CSV file for a given model"""
        import os
        import glob
        
        pattern = os.path.join(directory, f'{model_name}_*.csv')
        files = glob.glob(pattern)
        if not files:
            return None
        # Return the most recent file (highest timestamp)
        return max(files, key=os.path.getctime)

    def download_csv_view(self, request, model_name):
        """Download CSV file for a specific model"""
        import os
        import glob
        
        try:
            # Find the most recent CSV file for the model
            if model_name == 'ps':
                pattern = 'exports/PS_*.csv'
            elif model_name == 'tag':
                pattern = 'exports/Tag_*.csv'
            elif model_name == 'qu':
                pattern = 'exports/QU_*.csv'
            else:
                messages.error(request, 'Invalid model name')
                return redirect('admin:core_ps_changelist')
            
            files = glob.glob(pattern)
            if not files:
                messages.error(request, f'No CSV files found for {model_name}')
                return redirect('admin:core_ps_changelist')
            
            # Get the most recent file
            filename = max(files, key=os.path.getctime)
            
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{os.path.basename(filename)}"'
            
            with open(filename, 'r', encoding='utf-8') as csvfile:
                response.write(csvfile.read())
            
            return response
            
        except Exception as e:
            messages.error(request, f'Download failed: {str(e)}')
            return redirect('admin:core_ps_changelist')

    def export_columns_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def import_columns_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def export_without_hyperlinks_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def hyperlink_options_view(self, request):
        """AJAX view to get hyperlink options for a field"""
        from .views import hyperlink_options_view
        return hyperlink_options_view(request)
    
    def detect_broken_hyperlinks_view(self, request):
        """Detect and display broken hyperlinks in PS and QU models"""
        from django.shortcuts import render
        from core.models import PS, QU, Tag
        import re
        
        broken_hyperlinks = []
        
        def analyze_hyperlink_structure(text, model_name, record_id, record_name, field_name):
            """Analyze text for broken hyperlink structures"""
            issues = []
            
            # First, validate the overall structure by checking tag balance
            open_tags = text.count('[object=')
            close_tags = text.count('[/object]')
            if open_tags != close_tags:
                issues.append(f'Unclosed hyperlink tags (found {open_tags} opening tags, {close_tags} closing tags)')
            
            # Find all hyperlinks and analyze their structure
            pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
            matches = list(re.finditer(pattern, text))
            
            for i, match in enumerate(matches):
                objects_str = match.group(1)
                hyperlink_text = match.group(2)
                start_pos = match.start()
                end_pos = match.end()
                
                # Check for malformed object strings
                if not objects_str or objects_str.strip() == '':
                    issues.append(f'Empty object list at position {start_pos}')
                
                # Check for invalid tag references
                objects_list = objects_str.split('|')
                for obj in objects_list:
                    if obj.startswith('Tag_'):
                        # Remove Tag_ prefix and any instance number (_1, _2, _3, etc.)
                        tag_code = obj.replace('Tag_', '').replace('_1', '').replace('_2', '').replace('_3', '').replace('_4', '').replace('_5', '')
                        try:
                            Tag.objects.get(id=tag_code)
                        except Tag.DoesNotExist:
                            issues.append(f'Tag {tag_code} does not exist')
                    elif obj.startswith('PS_'):
                        ps_id = obj.replace('PS_', '').replace('_1', '')
                        try:
                            PS.objects.get(id=ps_id)
                        except PS.DoesNotExist:
                            issues.append(f'PS {ps_id} does not exist')
                    elif obj.startswith('QU_'):
                        qu_id = obj.replace('QU_', '').replace('_1', '')
                        try:
                            QU.objects.get(id=qu_id)
                        except QU.DoesNotExist:
                            issues.append(f'QU {qu_id} does not exist')
                
                # Check for truly broken patterns (not just multiple tags)
                # Look for the specific broken pattern: [object=...]text[/object] text [object=...]text[/object][/object]
                # This pattern has an extra closing tag at the end
                if i < len(matches) - 1:
                    next_match = matches[i + 1]
                    # Check if there's an extra [/object] between this hyperlink and the next one
                    between_text = text[end_pos:next_match.start()]
                    if between_text.count('[/object]') > 0:
                        # This might be a broken structure, but let's be more specific
                        # Look for the exact broken pattern
                        broken_pattern = r'\[object=[^\]]+\][^[]*\[/object\][^[]*\[object=[^\]]+\][^[]*\[/object\]\[/object\]'
                        if re.search(broken_pattern, text):
                            issues.append('Broken hyperlink structure with extra closing tag detected')
            
            # Check for specific broken patterns that indicate structural issues
            # Pattern 1: Multiple [object= tags without proper closing
            # Pattern 2: Extra [/object] tags that don't match opening tags
            # Pattern 3: Nested hyperlinks that are actually broken (not just multiple tags)
            
            # Look for the specific broken pattern you mentioned:
            # [object=Tag_TAG1754663624620_1]ἀκμάζοντος[/object] τοῦ [object=Tag_8550_1]σίτου[/object][/object]
            # This has an extra [/object] at the end
            broken_pattern = r'\[object=[^\]]+\][^[]*\[/object\][^[]*\[object=[^\]]+\][^[]*\[/object\]\[/object\]'
            if re.search(broken_pattern, text):
                issues.append('Broken hyperlink structure with extra closing tag detected')
            
            # Check for overlapping hyperlinks that are actually broken
            # Look for patterns like: [object=...]text[object=...]text[/object][/object]
            # This is different from valid multiple tags which would be: [object=...|...]text[/object]
            overlapping_broken_pattern = r'\[object=[^\]]+\][^[]*\[object=[^\]]+\][^[]*\[/object\][^[]*\[/object\]'
            if re.search(overlapping_broken_pattern, text):
                issues.append('Overlapping hyperlink structure detected')
            
            # Check for unclosed hyperlinks by analyzing the structure more carefully
            # Count opening and closing tags in sequence
            tag_positions = []
            for match in re.finditer(r'\[object=|\[/object\]', text):
                tag_positions.append((match.start(), match.group()))
            
            # Analyze tag balance
            stack = []
            for pos, tag in tag_positions:
                if tag == '[object=':
                    stack.append(pos)
                elif tag == '[/object]':
                    if not stack:
                        issues.append(f'Unmatched closing tag at position {pos}')
                    else:
                        stack.pop()
            
            if stack:
                issues.append(f'Unclosed hyperlink tags at positions: {stack}')
            
            return issues
        
        # Check PS content_text field
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            issues = analyze_hyperlink_structure(ps.content_text, 'PS', ps.id, ps.name, 'content_text')
            
            if issues:
                # Process the content_text to show hyperlinks properly
                ps_admin = PSAdmin(PS, self)
                text_with_links, object_names = ps_admin._parse_hyperlinks(ps.content_text, 'ps')
                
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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    
                    names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                
                # Create the content HTML
                content_html = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
                
                broken_hyperlinks.append({
                    'model': 'PS',
                    'record_id': ps.id,
                    'record_name': ps.name,
                    'field': 'content_text',
                    'content_text': ps.content_text,
                    'processed_html': content_html,
                    'issues': issues
                })
        
        # Check QU answer field
        for qu in QU.objects.all():
            if not qu.answer:
                continue
            
            issues = analyze_hyperlink_structure(qu.answer, 'QU', qu.id, qu.name, 'answer')
            
            if issues:
                # Process the answer to show hyperlinks properly
                ps_admin = PSAdmin(PS, self)
                text_with_links, object_names = ps_admin._parse_hyperlinks(qu.answer, 'qu')
                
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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    
                    names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                
                # Create the content HTML
                content_html = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
                
                broken_hyperlinks.append({
                    'model': 'QU',
                    'record_id': qu.id,
                    'record_name': qu.name,
                    'field': 'answer',
                    'content_text': qu.answer,
                    'processed_html': content_html,
                    'issues': issues
                })
        
        # Sort by model, then by record name
        broken_hyperlinks.sort(key=lambda x: (x['model'], x['record_name']))
        
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
            'broken_hyperlinks': broken_hyperlinks,
            'total_broken': len(broken_hyperlinks),
            'ps_broken': len([h for h in broken_hyperlinks if h['model'] == 'PS']),
            'qu_broken': len([h for h in broken_hyperlinks if h['model'] == 'QU']),
        }
        
        return render(request, 'admin/detect_broken_hyperlinks.html', context)

    def create_record_view(self, request):
        """AJAX view to create a new record"""
        from .views import create_record_view
        return create_record_view(request)



    def import_export_tools_view(self, request):
        """Import/Export Tools page"""
        from django.shortcuts import render
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        return render(request, 'admin/import_export_tools.html', context)

    def import_csv_upload_view(self, request):
        """Handle CSV import with file upload"""
        from django.http import JsonResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        files = request.FILES.getlist('files')
        clear_existing = request.POST.get('clear_existing') == 'on'
        
        if not files:
            return JsonResponse({'success': False, 'message': 'No files uploaded'})
        
        try:
            # Create temporary directory for uploaded files
            with tempfile.TemporaryDirectory() as temp_dir:
                # Save uploaded files to temporary directory
                saved_files = []
                for uploaded_file in files:
                    if uploaded_file.name.endswith('.csv'):
                        file_path = os.path.join(temp_dir, uploaded_file.name)
                        with open(file_path, 'wb+') as destination:
                            for chunk in uploaded_file.chunks():
                                destination.write(chunk)
                        saved_files.append(file_path)
                
                if not saved_files:
                    return JsonResponse({'success': False, 'message': 'No valid CSV files found'})
                
                # Run import command with temporary directory
                cmd = ['python3', 'manage.py', 'import_csv', '--input-dir', temp_dir]
                if clear_existing:
                    cmd.append('--clear-existing')
                
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    file_names = [os.path.basename(f) for f in saved_files]
                    msg = f'Data imported successfully from uploaded files: {", ".join(file_names)}'
                    
                    ImportExportLog.objects.create(
                        user=user,
                        action='import',
                        status='success',
                        message=msg,
                        details=result.stdout
                    )
                    
                    return JsonResponse({
                        'success': True, 
                        'message': msg,
                        'output': result.stdout
                    })
                else:
                    msg = f'Import failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='import',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Import failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='import',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def import_interactive_upload_view(self, request):
        """Handle interactive CSV import with file upload"""
        from django.http import JsonResponse
        from django.conf import settings
        import os
        import tempfile
        import shutil
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        # Define user variable early to avoid UnboundLocalError
        user = request.user if request.user.is_authenticated else None
        files = request.FILES.getlist('files')
        clear_existing = request.POST.get('clear_existing') == 'on'
        
        if not files:
            return JsonResponse({'success': False, 'message': 'No files uploaded'})
        
        try:
            # Create a persistent directory for uploaded files
            upload_dir = os.path.join(settings.BASE_DIR, 'temp', 'upload')
            os.makedirs(upload_dir, exist_ok=True)
            
            # Clean up any existing files in the temp directory
            for existing_file in os.listdir(upload_dir):
                file_path = os.path.join(upload_dir, existing_file)
                if os.path.isfile(file_path):
                    os.remove(file_path)
            
            # Save uploaded files to the directory
            saved_files = []
            for uploaded_file in files:
                if uploaded_file.name.endswith('.csv'):
                    file_path = os.path.join(upload_dir, uploaded_file.name)
                    with open(file_path, 'wb+') as destination:
                        for chunk in uploaded_file.chunks():
                            destination.write(chunk)
                    saved_files.append(file_path)
            
            if not saved_files:
                return JsonResponse({'success': False, 'message': 'No valid CSV files found'})
            
            # Store uploaded files in session for interactive import
            request.session['uploaded_files_dir'] = upload_dir
            request.session['uploaded_files'] = [os.path.basename(f) for f in saved_files]
            request.session['clear_existing'] = clear_existing
            
            msg = f'Files uploaded successfully: {", ".join(request.session["uploaded_files"])}'
            
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='success',
                message=msg,
                details=f'Files ready for interactive import: {", ".join(saved_files)}'
            )
            
            return JsonResponse({
                'success': True, 
                'message': msg,
                'redirect_url': '/admin/import-interactive/'
            })
            
        except Exception as e:
            msg = f'Upload failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def export_csv_upload_view(self, request):
        """Handle CSV export with file download"""
        from django.http import JsonResponse, HttpResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        
        try:
            # Create a temporary directory for the export
            with tempfile.TemporaryDirectory() as temp_dir:
                # Run the export command with custom output directory
                result = subprocess.run([
                    'python3', 'manage.py', 'export_csv', '--output-dir', temp_dir
                ], capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    # Find the exported files in the temp directory
                    exported_files = []
                    for pattern in ['PS_*.csv', 'Tag_*.csv', 'QU_*.csv']:
                        files = os.path.join(temp_dir, pattern)
                        import glob
                        files = glob.glob(files)
                        if files:
                            latest_file = max(files, key=os.path.getctime)
                            exported_files.append(latest_file)
                    
                    if exported_files:
                        # Create a zip file containing all exported files
                        import zipfile
                        import io
                        
                        zip_buffer = io.BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            for file_path in exported_files:
                                file_name = os.path.basename(file_path)
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    zip_file.writestr(file_name, f.read())
                        
                        zip_buffer.seek(0)
                        
                        # Create HTTP response with the zip file
                        response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                        
                        # Generate timestamp for filename
                        from django.utils import timezone
                        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
                        filename = f'malaf_export_{timestamp}.zip'
                        
                        response['Content-Disposition'] = f'attachment; filename="{filename}"'
                        
                        # Log the export
                        file_list = ', '.join([os.path.basename(f) for f in exported_files])
                        msg = f'Data exported successfully. Files: {file_list}'
                        
                        ImportExportLog.objects.create(
                            user=user,
                            action='export',
                            status='success',
                            message=msg,
                            details=result.stdout
                        )
                        
                        return response
                    else:
                        msg = 'Export completed but no files found'
                        ImportExportLog.objects.create(
                            user=user,
                            action='export',
                            status='error',
                            message=msg,
                            details=result.stdout
                        )
                        return JsonResponse({'success': False, 'message': msg})
                else:
                    msg = f'Export failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='export',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Export failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='export',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def export_columns_upload_view(self, request):
        """Handle column-based export with file download"""
        from django.http import JsonResponse, HttpResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        
        # Get export options
        include_id = request.POST.get('include_id') == 'true'
        export_ps = request.POST.get('export_ps') == 'true'
        export_tags = request.POST.get('export_tags') == 'true'
        export_qu = request.POST.get('export_qu') == 'true'
        
        if not any([export_ps, export_tags, export_qu]):
            return JsonResponse({'success': False, 'message': 'Please select at least one data type to export'})
        
        try:
            # Create a temporary directory for the export
            with tempfile.TemporaryDirectory() as temp_dir:
                # Build command based on selected options
                cmd = ['python3', 'manage.py', 'export_columns', '--output-dir', temp_dir]
                
                if include_id:
                    cmd.append('--include-id')
                
                if export_ps:
                    cmd.extend(['--model', 'ps'])
                if export_tags:
                    cmd.extend(['--model', 'tag'])
                if export_qu:
                    cmd.extend(['--model', 'qu'])
                
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    # Find the exported files in the temp directory
                    exported_files = []
                    for pattern in ['PS_*.csv', 'Tag_*.csv', 'QU_*.csv']:
                        files = os.path.join(temp_dir, pattern)
                        import glob
                        files = glob.glob(files)
                        if files:
                            latest_file = max(files, key=os.path.getctime)
                            exported_files.append(latest_file)
                    
                    if exported_files:
                        # Create a zip file containing all exported files
                        import zipfile
                        import io
                        
                        zip_buffer = io.BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            for file_path in exported_files:
                                file_name = os.path.basename(file_path)
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    zip_file.writestr(file_name, f.read())
                        
                        zip_buffer.seek(0)
                        
                        # Create HTTP response with the zip file
                        response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                        
                        # Generate timestamp for filename
                        from django.utils import timezone
                        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
                        
                        # Create descriptive filename based on selected models
                        selected_models = []
                        if export_ps:
                            selected_models.append('PS')
                        if export_tags:
                            selected_models.append('Tag')
                        if export_qu:
                            selected_models.append('QU')
                        
                        models_str = '_'.join(selected_models)
                        filename = f'malaf_columns_{models_str}_{timestamp}.zip'
                        
                        response['Content-Disposition'] = f'attachment; filename="{filename}"'
                        
                        # Log the export
                        file_list = ', '.join([os.path.basename(f) for f in exported_files])
                        msg = f'Column export completed successfully. Files: {file_list}'
                        
                        ImportExportLog.objects.create(
                            user=user,
                            action='export_columns',
                            status='success',
                            message=msg,
                            details=result.stdout
                        )
                        
                        return response
                    else:
                        msg = 'Export completed but no files found'
                        ImportExportLog.objects.create(
                            user=user,
                            action='export_columns',
                            status='error',
                            message=msg,
                            details=result.stdout
                        )
                        return JsonResponse({'success': False, 'message': msg})
                else:
                    msg = f'Export failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='export_columns',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Export failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='export_columns',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})


    def tag_options_view(self, request):
        """AJAX view to get tag options for a field"""
        from .views import tag_options_view
        return tag_options_view(request)

    def create_tag_view(self, request):
        """Create a new tag"""
        from django.shortcuts import render, redirect
        from django.http import JsonResponse
        from .models import Tag
        import json
        
        if request.method == 'POST':
            # Check if this is an AJAX request
            if request.headers.get('content-type') == 'application/json':
                try:
                    data = json.loads(request.body)
                    name = data.get('name', '').strip()
                    rgb = data.get('rgb', '#000000').strip()
                    
                    if not name:
                        return JsonResponse({'success': False, 'error': 'Name is required'})
                    
                    # Generate code
                    base_code = '00' + name
                    code = base_code
                    counter = 0
                    while Tag.objects.filter(code=code).exists():
                        counter += 1
                        code = f'{counter:02d}{name}'
                    
                    # Create the tag
                    tag = Tag.objects.create(
                        code=code,
                        name=name,
                        rgb=rgb
                    )
                    
                    return JsonResponse({
                        'success': True,
                        'code': tag.code,
                        'name': tag.name,
                        'rgb': tag.rgb
                    })
                    
                except json.JSONDecodeError:
                    return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
                except Exception as e:
                    return JsonResponse({'success': False, 'error': str(e)})
            
            # Handle form-based request
            name = request.POST.get('name')
            fileable_under = request.POST.get('fileable_under')
            rgb = request.POST.get('rgb', '#000000')
            
            if name:
                # Generate code
                base_code = '00' + name
                code = base_code
                counter = 0
                while Tag.objects.filter(code=code).exists():
                    counter += 1
                    code = f'{counter:02d}{name}'
                
                Tag.objects.create(
                    code=code,
                    name=name,
                    fileable_under=fileable_under,
                    rgb=rgb
                )
                messages.success(request, f'Tag "{name}" created successfully!')
                return redirect('admin:core_tag_changelist')
        
        return render(request, 'admin/create_tag.html', {
            'site_title': self.site_title,
            'site_header': self.site_header,
        })

    def tag_visualization_view(self, request):
        """Tag visualization page with interactive network graph"""
        from django.shortcuts import render
        
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        return render(request, 'admin/tag_visualization.html', context)

    def batch_tag_add_view(self, request):
        """Handle batch tag addition with support for both old and new formats"""
        from core.models import PS, Tag, BatchTagLog, BatchTagCommandLog
        from django.contrib import messages
        from django.http import JsonResponse
        from django.utils import timezone
        import re
        import json
        
        if request.method == 'POST':
            # Check if this is a JSON request (new format with selected actions)
            if request.content_type == 'application/json':
                try:
                    data = json.loads(request.body)
                    selected_actions = data.get('selected_actions', [])
                    selected_tags = data.get('selected_tags', [])
                    
                    # Handle selected_actions format using the fixed function
                    if selected_actions:
                        from core.admin.views.batch_tag_views import _handle_selected_actions
                        return _handle_selected_actions(request, data, selected_actions, selected_tags)
                    
                    # Handle old format (form POST)
                    selected_tags = request.POST.get('selected_tags', '').split(',')
                    snippets = request.POST.get('snippets', '').split('\n')
                    case_sensitive = request.POST.get('case_sensitive', 'true').lower() == 'true'
                    
                    if not selected_tags or not selected_tags[0]:
                        messages.error(request, 'Please select at least one tag.')
                        return redirect('admin:batch_tag')
                    
                    if not snippets or not snippets[0].strip():
                        messages.error(request, 'Please enter at least one snippet.')
                        return redirect('admin:batch_tag')
                    
                    # Get tag objects
                    try:
                        tags = Tag.objects.filter(code__in=selected_tags)
                        if not tags.exists():
                            messages.error(request, 'Selected tags not found.')
                            return redirect('admin:batch_tag')
                    except Exception as e:
                        messages.error(request, f'Error retrieving tags: {str(e)}')
                        return redirect('admin:batch_tag')
                    
                    # Process snippets
                    snippets = [s.strip() for s in snippets if s.strip()]
                    updated_count = 0
                    
                    for ps in PS.objects.all():
                        if not ps.content_text:
                            continue
                        
                        text = ps.content_text
                        modified = False
                        
                        for snippet in snippets:
                            # Create simple pattern for exact matching
                            pattern_str = self.create_simple_pattern(snippet, case_sensitive)
                            # Use case sensitivity based on user choice
                            flags = 0 if case_sensitive else re.IGNORECASE
                            pattern = re.compile(pattern_str, flags)
                            
                            # Normalize text for matching if case insensitive
                            normalized_text = self.normalize_text_for_matching(text, case_sensitive)
                            matches = pattern.finditer(normalized_text)
                            
                            for match in matches:
                                matched_text = match.group(0)
                                start_pos = match.start()
                                end_pos = match.end()
                                
                                # Additional check to ensure it's a whole word match
                                if not self.is_whole_word_match(text, start_pos, end_pos, snippet):
                                    # Log this as a skipped partial word match
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: Partial word match for snippet "{snippet}" in "{matched_text}"'
                                        )
                                    continue
                                
                                # Check for existing tags and filter out duplicates
                                # Use the original snippet text, not the matched_text (which might be normalized)
                                has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                                    text, snippet, tags, case_sensitive
                                )
                                
                                # Skip if no new tags to add (all are duplicates)
                                if not new_tags_to_add:
                                    # Log skipped action
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: All tags already exist for snippet "{matched_text}"'
                                        )
                                    continue
                                
                                # Additional check: if there's already a hyperlink for this exact snippet, skip it
                                exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                if re.search(exact_hyperlink_pattern, text):
                                    # Log skipped action - hyperlink already exists
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: Hyperlink already exists for snippet "{matched_text}"'
                                        )
                                    continue
                                
                                if has_existing:
                                    # Add new tags to existing hyperlink
                                    for tag in new_tags_to_add:
                                        # Find the existing hyperlink and add the new tag
                                        existing_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                        match_obj = re.search(existing_hyperlink_pattern, text)
                                        if match_obj:
                                            existing_tags_str = match_obj.group(1)
                                            # Add the new tag to existing tags
                                            updated_tags = existing_tags_str + ',' + tag.code
                                            # Replace the existing hyperlink with updated one
                                            updated_hyperlink = f'[object={updated_tags}]{matched_text}[/object]'
                                            text = text.replace(match_obj.group(0), updated_hyperlink)
                                            modified = True
                                            
                                            # Log the action
                                            BatchTagLog.objects.create(
                                                user=request.user,
                                                action='add',
                                                tag_name=tag.name,
                                                snippet=matched_text,
                                                ps_name=ps.name,
                                                details=f'Batch tagging - Added tag to existing hyperlink for snippet "{matched_text}"'
                                            )
                                else:
                                    # Create new hyperlink with all tags
                                    tag_codes = [tag.code for tag in new_tags_to_add]
                                    hyperlink = f'[object={",".join(tag_codes)}]{matched_text}[/object]'
                                    text = text[:start_pos] + hyperlink + text[end_pos:]
                                    modified = True
                                    
                                    # Log the action
                                    for tag in new_tags_to_add:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='add',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Created new hyperlink for snippet "{matched_text}"'
                                        )
                        
                        if modified:
                            ps.content_text = text
                            ps.save()
                            updated_count += 1
                    
                    # Log the batch command
                    import time
                    start_time = time.time()
                    
                    # Collect tag and snippet information
                    tag_codes = set()
                    tag_names = set()
                    snippets = set()
                    
                    for snippet in snippets:
                        snippets.add(snippet)
                    
                    # Get tag information from selected_tags
                    for tag in tags:
                        tag_codes.add(tag.code)
                        tag_names.add(tag.name)
                    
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
                            total_tags_added=len(tags) * len(snippets),  # Approximate
                            total_skipped=0,  # Approximate
                            details=f'Batch tag addition command executed',
                            execution_time_ms=execution_time
                        )
                    
                    messages.success(request, f'Successfully updated {updated_count} PS records with batch tags.')
                    return redirect('admin:batch_tag')
                    
                except json.JSONDecodeError:
                    return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
                except Exception as e:
                    return JsonResponse({'success': False, 'error': str(e)})
            
            # Handle old format (form POST)
            selected_tags = request.POST.get('selected_tags', '').split(',')
            snippets = request.POST.get('snippets', '').split('\n')
            case_sensitive = request.POST.get('case_sensitive', 'true').lower() == 'true'
            
            if not selected_tags or not selected_tags[0]:
                messages.error(request, 'Please select at least one tag.')
                return redirect('admin:batch_tag')
            
            if not snippets or not snippets[0].strip():
                messages.error(request, 'Please enter at least one snippet.')
                return redirect('admin:batch_tag')
            
            # Get tag objects
            try:
                tags = Tag.objects.filter(code__in=selected_tags)
                if not tags.exists():
                    messages.error(request, 'Selected tags not found.')
                    return redirect('admin:batch_tag')
            except Exception as e:
                messages.error(request, f'Error retrieving tags: {str(e)}')
                return redirect('admin:batch_tag')
            
            # Process snippets
            snippets = [s.strip() for s in snippets if s.strip()]
            updated_count = 0
            
            for ps in PS.objects.all():
                if not ps.content_text:
                    continue
                
                text = ps.content_text
                modified = False
                
                for snippet in snippets:
                    # Create simple pattern for exact matching
                    pattern_str = self.create_simple_pattern(snippet, case_sensitive)
                    # Use case sensitivity based on user choice
                    flags = 0 if case_sensitive else re.IGNORECASE
                    pattern = re.compile(pattern_str, flags)
                    
                    # Normalize text for matching if case insensitive
                    normalized_text = self.normalize_text_for_matching(text, case_sensitive)
                    matches = pattern.finditer(normalized_text)
                    
                    for match in matches:
                        matched_text = match.group(0)
                        start_pos = match.start()
                        end_pos = match.end()
                        
                        # Additional check to ensure it's a whole word match
                        if not self.is_whole_word_match(text, start_pos, end_pos, snippet):
                            # Log this as a skipped partial word match
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: Partial word match for snippet "{snippet}" in "{matched_text}"'
                                )
                            continue
                        
                        # Check for existing tags and filter out duplicates
                        # Use the original snippet text, not the matched_text (which might be normalized)
                        has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                            text, snippet, tags, case_sensitive
                        )
                        
                        # Skip if no new tags to add (all are duplicates)
                        if not new_tags_to_add:
                            # Log skipped action
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: All tags already exist for snippet "{matched_text}"'
                                )
                            continue
                        
                        # Additional check: if there's already a hyperlink for this exact snippet, skip it
                        exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                        if re.search(exact_hyperlink_pattern, text):
                            # Log skipped action - hyperlink already exists
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: Hyperlink already exists for snippet "{matched_text}"'
                                )
                            continue
                        
                        if has_existing:
                            # Add new tags to existing hyperlink
                            for tag in new_tags_to_add:
                                # Find the existing hyperlink and add the new tag
                                existing_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                match_obj = re.search(existing_hyperlink_pattern, text)
                                if match_obj:
                                    existing_tags_str = match_obj.group(1)
                                    # Add the new tag to existing tags
                                    updated_tags = existing_tags_str + ',' + tag.code
                                    # Replace the existing hyperlink with updated one
                                    updated_hyperlink = f'[object={updated_tags}]{matched_text}[/object]'
                                    text = text.replace(match_obj.group(0), updated_hyperlink)
                                    modified = True
                                    
                                    # Log the action
                                    BatchTagLog.objects.create(
                                        user=request.user,
                                        action='add',
                                        tag_name=tag.name,
                                        snippet=matched_text,
                                        ps_name=ps.name,
                                        details=f'Batch tagging - Added tag to existing hyperlink for snippet "{matched_text}"'
                                    )
                        else:
                            # Create new hyperlink with all tags
                            tag_codes = [tag.code for tag in new_tags_to_add]
                            hyperlink = f'[object={",".join(tag_codes)}]{matched_text}[/object]'
                            text = text[:start_pos] + hyperlink + text[end_pos:]
                            modified = True
                            
                            # Log the action
                            for tag in new_tags_to_add:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='add',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Created new hyperlink for snippet "{matched_text}"'
                                )
                
                if modified:
                    ps.content_text = text
                    ps.save()
                    updated_count += 1
            
            # Log the batch command
            import time
            start_time = time.time()
            
            # Collect tag and snippet information
            tag_codes = set()
            tag_names = set()
            snippets = set()
            
            for snippet in snippets:
                snippets.add(snippet)
            
            # Get tag information from selected_tags
            for tag in tags:
                tag_codes.add(tag.code)
                tag_names.add(tag.name)
            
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
                    total_tags_added=len(tags) * len(snippets),  # Approximate
                    total_skipped=0,  # Approximate
                    details=f'Batch tag addition command executed',
                    execution_time_ms=execution_time
                )
            
            messages.success(request, f'Successfully updated {updated_count} PS records with batch tags.')
            return redirect('admin:batch_tag')
        
        return redirect('admin:batch_tag')
class CustomAdminSite(admin.AdminSite):
    site_header = 'Malaf'
    site_title = 'Malaf Admin'

    def index(self, request, extra_context=None):
        """
        Display the main admin index page with our custom template.
        """
        context = {
            **self.each_context(request),
            **(extra_context or {}),
        }
        
        request.current_app = self.name
        
        return TemplateResponse(
            request,
            'admin/custom_index.html',  # Use our custom template
            context,
        )

    def each_context(self, request):
        """Add custom context for admin pages"""
        context = super().each_context(request)
        
        # Add custom CSS and JavaScript to all admin pages
        context['extra_css'] = '''
        <style>
            /* Hide the navigation sidebar and its toggle button on ALL admin pages */
            #nav-sidebar,
            #toggle-nav-sidebar {
                display: none !important;
                visibility: hidden !important;
                opacity: 0 !important;
                width: 0 !important;
                height: 0 !important;
                position: absolute !important;
                left: -9999px !important;
            }
            
            /* Adjust the main content area to use full width on ALL admin pages */
            .main > .content {
                max-width: 100% !important;
                width: 100% !important;
                margin-left: 0 !important;
                padding-left: 0 !important;
            }
            
            .main.shifted > .content {
                max-width: 100% !important;
                margin-left: 0 !important;
                padding-left: 0 !important;
            }
            
            /* Custom header styling */
            #header {
                background: linear-gradient(135deg, #2c3e50 0%, #34495e 100%) !important;
                color: white !important;
            }
            
            #header a:link, #header a:visited {
                color: white !important;
            }
            
            /* Custom navigation buttons */
            .header-nav {
                display: flex !important;
                align-items: center !important;
                gap: 15px !important;
                margin-left: auto !important;
            }
            
            .header-nav a {
                background: rgba(255, 255, 255, 0.1) !important;
                color: white !important;
                padding: 8px 16px !important;
                border-radius: 4px !important;
                text-decoration: none !important;
                transition: background-color 0.3s ease !important;
                border: 1px solid rgba(255, 255, 255, 0.2) !important;
            }
            
            .header-nav a:hover {
                background: rgba(255, 255, 255, 0.2) !important;
                color: white !important;
            }
            
            /* Branding area */
            #branding {
                display: flex !important;
                align-items: center !important;
                justify-content: space-between !important;
                width: 100% !important;
            }
            
            #site-name {
                display: flex !important;
                align-items: center !important;
            }
            
            #site-name img {
                height: 32px !important;
                width: auto !important;
                border-radius: 4px !important;
                margin-right: 10px !important;
            }
        </style>
        '''
        
        # No longer need to inject navigation via JavaScript since it's now in base_site.html
        context['extra_js'] = ''
        
        return context

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('export-csv/', self.admin_view(self.export_csv_view), name='export_csv'),
            path('import-csv/', self.admin_view(self.import_csv_view), name='import_csv'),
            path('import-csv-upload/', self.admin_view(self.import_csv_upload_view), name='import_csv_upload'),
            path('import-interactive/', self.admin_view(self.import_interactive_view), name='import_interactive'),
            path('import-interactive-upload/', self.admin_view(self.import_interactive_upload_view), name='import_interactive_upload'),
            path('export-columns/', self.admin_view(self.export_columns_view), name='export_columns'),
            path('export-columns-upload/', self.admin_view(self.export_columns_upload_view), name='export_columns_upload'),
            path('import-columns/', self.admin_view(self.import_columns_view), name='import_columns'),

            path('export-without-hyperlinks-upload/', self.admin_view(self.export_without_hyperlinks_upload_view), name='export_without_hyperlinks_upload'),
            path('export-csv-upload/', self.admin_view(self.export_csv_upload_view), name='export_csv_upload'),
            path('download-csv/<str:model_name>/', self.admin_view(self.download_csv_view), name='download_csv'),
            path('hyperlink-options/', self.admin_view(self.hyperlink_options_view), name='hyperlink_options'),
            path('detect-broken-hyperlinks/', self.admin_view(self.detect_broken_hyperlinks_view), name='detect_broken_hyperlinks'),
            path('create-record/', self.admin_view(self.create_record_view), name='create_record'),

            path('import-export-tools/', self.admin_view(self.import_export_tools_view), name='import_export_tools'),

            path('tag-options/', self.admin_view(self.tag_options_view), name='tag_options'),
            path('create-tag/', self.admin_view(self.create_tag_view), name='create_tag'),
            path('tag-visualization/', self.admin_view(self.tag_visualization_view), name='tag_visualization'),
            path('api/tag-visualization-data/', self.admin_view(self.get_tag_visualization_data), name='tag_visualization_data'),
            path('logout/', self.admin_view(self.logout_view), name='logout'),
            # Auto Tag URLs (renamed from batch-tag)
            path('auto/', self.admin_view(batch_tag_view), name='auto_tag'),
            path('auto/preview/', self.admin_view(batch_tag_preview_view), name='auto_tag_preview'),
            path('auto/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='auto_tag_remove_preview'),
            path('auto/add/', self.admin_view(self.batch_tag_add_view), name='auto_tag_add'),
            path('auto/remove/', self.admin_view(batch_tag_remove_view), name='auto_tag_remove'),
            path('auto/tokenize/', self.admin_view(batch_tag_tokenize_view), name='auto_tag_tokenize'),
            path('auto/stop/', self.admin_view(batch_tag_stop_view), name='auto_tag_stop'),
            path('auto/multiple-batch/', self.admin_view(batch_tag_multiple_batch_view), name='auto_tag_multiple_batch'),
            path('auto/text-filters/', self.admin_view(batch_tag_text_filters_view), name='auto_tag_text_filters'),
            path('auto/undo-list/', self.admin_view(batch_tag_undo_list_view), name='auto_tag_undo_list'),
            path('auto/undo/', self.admin_view(batch_tag_undo_view), name='auto_tag_undo'),
            
            # Semi Tag URLs (single-batch operations)
            path('semi/', self.admin_view(batch_tag_view), name='semi_tag'),
            path('semi/preview/', self.admin_view(batch_tag_preview_view), name='semi_tag_preview'),
            path('semi/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='semi_tag_remove_preview'),
            path('semi/add/', self.admin_view(self.batch_tag_add_view), name='semi_tag_add'),
            path('semi/remove/', self.admin_view(batch_tag_remove_view), name='semi_tag_remove'),
            path('semi/tokenize/', self.admin_view(batch_tag_tokenize_view), name='semi_tag_tokenize'),
            path('semi/stop/', self.admin_view(batch_tag_stop_view), name='semi_tag_stop'),
            path('semi/text-filters/', self.admin_view(batch_tag_text_filters_view), name='semi_tag_text_filters'),
            path('semi/undo-list/', self.admin_view(batch_tag_undo_list_view), name='semi_tag_undo_list'),
            path('semi/undo/', self.admin_view(batch_tag_undo_view), name='semi_tag_undo'),

            # Dedicated Batch Remove page (separate from semi page)
            path('semi-remove/', self.admin_view(self.batch_tag_remove_page_view), name='semi_tag_remove_page'),

            path('interactive-tagging/', self.admin_view(self.interactive_tagging_view), name='interactive_tagging'),
            path('apply-interactive-changes/', self.admin_view(self.apply_interactive_changes), name='apply_interactive_changes'),
            path('cleanup-duplicate-tags/', self.admin_view(self.cleanup_duplicate_tags_view), name='cleanup_duplicate_tags'),
            path('create-backup/', self.admin_view(self.create_manual_backup_view), name='create_backup'),

        ]
        final_urls = custom_urls + urls
        return final_urls

    def batch_tag_remove_page_view(self, request):
        """Dedicated page to perform batch remove operations only."""
        from django.shortcuts import render
        from core.models import Tag, PS, UnifiedAnnotation
        from core.services.batch_tag_service import BatchTagService
        from django.utils import timezone

        available_tags = Tag.objects.all().order_by('name')
        batch_tag_service = BatchTagService()

        try:
            annotated_records = UnifiedAnnotation.objects.filter(source_type='ps').values('source_id').distinct().count()
        except Exception:
            annotated_records = 0

        context = {
            **self.each_context(request),
            'available_tags': available_tags,
            'total_ps_records': PS.objects.count(),
            'total_tags': Tag.objects.count(),
            'tagged_records': annotated_records,
            'current_date': timezone.now(),
            'title': 'Batch Remove Tags',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }

        return render(request, 'admin/batch_remove.html', context)

    def export_csv_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def import_csv_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def create_manual_backup_view(self, request):
        """Create a manual backup of the database"""
        import os
        import shutil
        from datetime import datetime
        from django.conf import settings
        from django.shortcuts import render
        from django.contrib import messages
        
        if request.method == 'POST':
            try:
                # Create backups directory if it doesn't exist
                backup_dir = 'backups'
                if not os.path.exists(backup_dir):
                    os.makedirs(backup_dir)
                
                # Create timestamped backup filename
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_filename = f'malaf_db_{timestamp}.sqlite3.gz'
                backup_path = os.path.join(backup_dir, backup_filename)
                
                # Get database path
                db_path = settings.DATABASES['default']['NAME']
                
                # Create compressed backup
                import gzip
                with open(db_path, 'rb') as f_in:
                    with gzip.open(backup_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                
                messages.success(request, f'Backup created successfully: {backup_filename}')
                
            except Exception as e:
                messages.error(request, f'Error creating backup: {str(e)}')
        
        context = {
            'title': 'Create Manual Backup',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        
        return render(request, 'admin/create_backup.html', context)

    def import_interactive_view(self, request):
        """Interactive import with duplicate handling"""
        import csv
        import os
        import glob
        from django.conf import settings
        from django.shortcuts import render
        from django.http import JsonResponse
        from .models import ImportExportLog, PS, Tag, QU
        
        if request.method == 'POST':
            action = request.POST.get('action')
            
            if action == 'scan':
                # Scan for duplicates and return them
                duplicates = self.scan_for_duplicates(request)
                return JsonResponse({'duplicates': duplicates})
            
            elif action == 'import':
                # Perform the actual import
                update_choices = request.POST.get('update_choices', '{}')
                field_choices = request.POST.get('field_choices', '{}')
                import json
                update_choices = json.loads(update_choices)
                field_choices = json.loads(field_choices)
                
                result = self.perform_interactive_import(update_choices, field_choices, request)
                return JsonResponse(result)
        
        # GET request - show the interactive import form
        context = {
            'title': 'Interactive CSV Import',
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        
        # Add uploaded files information if available
        if 'uploaded_files' in request.session:
            context['uploaded_files'] = request.session['uploaded_files']
            context['clear_existing'] = request.session.get('clear_existing', False)
        
        return render(request, 'admin/interactive_import.html', context)
    
    def scan_for_duplicates(self, request=None):
        """Scan CSV files for potential duplicates"""
        import csv
        import os
        import glob
        from django.conf import settings
        
        duplicates = {
            'ps': [],
            'tag': [],
            'qu': []
        }
        
        # Determine input directory - check session first, then fall back to imports
        input_dir = 'imports'
        if request and 'uploaded_files_dir' in request.session:
            input_dir = request.session['uploaded_files_dir']
        
        # Scan PS duplicates
        ps_file = self.find_latest_csv(input_dir, 'PS')
        if ps_file and os.path.exists(ps_file):
            with open(ps_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = PS.objects.filter(name=row['name']).first()
                        if existing:
                            duplicates['ps'].append({
                                'row': row_num,
                                'name': row['name'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'content_text': existing.content_text or '',
                                    'translations': existing.translations or ''
                                },
                                'new_data': {
                                    'content_text': row.get('content_text', '') or '',
                                    'translations': row.get('translations', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        # Scan Tag duplicates
        tag_file = self.find_latest_csv(input_dir, 'Tag')
        if tag_file and os.path.exists(tag_file):
            with open(tag_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = Tag.objects.filter(code=row['code']).first()
                        if existing:
                            duplicates['tag'].append({
                                'row': row_num,
                                'code': row['code'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'name': existing.name or '',
                                    'fileable_under': existing.fileable_under or '',
                                    'rgb': existing.rgb or '',
                                    'url': existing.url or ''
                                },
                                'new_data': {
                                    'name': row.get('name', '') or '',
                                    'fileable_under': row.get('fileable_under', '') or '',
                                    'rgb': row.get('rgb', '') or '',
                                    'url': row.get('url', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        # Scan QU duplicates
        qu_file = self.find_latest_csv(input_dir, 'QU')
        if qu_file and os.path.exists(qu_file):
            with open(qu_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = QU.objects.filter(name=row['name']).first()
                        if existing:
                            duplicates['qu'].append({
                                'row': row_num,
                                'name': row['name'],
                                'existing_id': existing.id,
                                'existing_data': {
                                    'name': existing.name or '',
                                    'answer': existing.answer or ''
                                },
                                'new_data': {
                                    'name': row.get('name', '') or '',
                                    'answer': row.get('answer', '') or ''
                                }
                            })
                    except Exception as e:
                        continue
        
        return duplicates
    
    def perform_interactive_import(self, update_choices, field_choices=None, request=None):
        """Perform import with user choices for duplicates"""
        import csv
        import os
        import glob
        from django.conf import settings
        from core.models import PS, PS2, Tag, QU
        
        if field_choices is None:
            field_choices = {}
        
        results = {
            'imported': {'ps': 0, 'tag': 0, 'qu': 0},
            'updated': {'ps': 0, 'tag': 0, 'qu': 0},
            'skipped': {'ps': 0, 'tag': 0, 'qu': 0},
            'errors': []
        }
        
        # Determine input directory - check session first, then fall back to imports
        input_dir = 'imports'
        if request and 'uploaded_files_dir' in request.session:
            input_dir = request.session['uploaded_files_dir']
        
        # Import PS
        ps_file = self.find_latest_csv(input_dir, 'PS')
        if ps_file and os.path.exists(ps_file):
            with open(ps_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = PS.objects.filter(name=row['name']).first()
                        if existing:
                            choice_key = f"ps_{row_num}"
                            if choice_key in update_choices and update_choices[choice_key]:
                                # Update existing record based on field choices
                                updated = False
                                for field in ['content_text', 'translations']:
                                    field_action_key = f"ps_{row_num}_{field}_action"
                                    if field_action_key in field_choices:
                                        action = field_choices[field_action_key]
                                        new_value = row.get(field, '') or ''
                                        current_value = getattr(existing, field) or ''
                                        
                                        if action == 'overwrite':
                                            setattr(existing, field, new_value)
                                            updated = True
                                        elif action == 'append':
                                            if current_value and new_value:
                                                combined_value = f"{current_value}\n{new_value}"
                                            elif new_value:
                                                combined_value = new_value
                                            else:
                                                combined_value = current_value
                                            setattr(existing, field, combined_value)
                                            updated = True
                                        # 'skip' action does nothing
                                
                                # Handle PS2 fields (editions, commentaries)
                                ps2_updated = False
                                if row.get('editions') or row.get('commentaries'):
                                    ps2, created = PS2.objects.get_or_create(name=existing.name)
                                    
                                    for field in ['editions', 'commentaries']:
                                        field_action_key = f"ps_{row_num}_{field}_action"
                                        if field_action_key in field_choices:
                                            action = field_choices[field_action_key]
                                            new_value = row.get(field, '') or ''
                                            current_value = getattr(ps2, field) or ''
                                            
                                            if action == 'overwrite':
                                                setattr(ps2, field, new_value)
                                                ps2_updated = True
                                            elif action == 'append':
                                                if current_value and new_value:
                                                    combined_value = f"{current_value}\n{new_value}"
                                                elif new_value:
                                                    combined_value = new_value
                                                else:
                                                    combined_value = current_value
                                                setattr(ps2, field, combined_value)
                                                ps2_updated = True
                                            # 'skip' action does nothing
                                    
                                    if ps2_updated:
                                        ps2.save()
                                
                                if updated or ps2_updated:
                                    existing.save()
                                    results['updated']['ps'] += 1
                                else:
                                    results['skipped']['ps'] += 1
                            else:
                                results['skipped']['ps'] += 1
                        else:
                            # Create new record
                            PS.objects.create(
                                name=row['name'],
                                content_text=row.get('content_text', '') or None,
                                name_sort=row.get('name_sort', '') or None,
                                translations=row.get('translations', '') or None
                            )
                            # Create PS2 record for editions and commentaries
                            if row.get('editions') or row.get('commentaries'):
                                PS2.objects.create(
                                    name=row['name'],
                                    editions=row.get('editions', '') or None,
                                    commentaries=row.get('commentaries', '') or None
                                )
                            results['imported']['ps'] += 1
                    except Exception as e:
                        results['errors'].append(f"PS row {row_num}: {str(e)}")
        
        # Import Tag
        tag_file = self.find_latest_csv(input_dir, 'Tag')
        if tag_file and os.path.exists(tag_file):
            with open(tag_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = Tag.objects.filter(code=row['code']).first()
                        if existing:
                            choice_key = f"tag_{row_num}"
                            if choice_key in update_choices and update_choices[choice_key]:
                                # Update existing record based on field choices
                                updated = False
                                for field in ['name', 'fileable_under', 'rgb', 'url']:
                                    field_action_key = f"tag_{row_num}_{field}_action"
                                    if field_action_key in field_choices:
                                        action = field_choices[field_action_key]
                                        new_value = row.get(field, '') or ''
                                        current_value = getattr(existing, field) or ''
                                        
                                        if action == 'overwrite':
                                            setattr(existing, field, new_value)
                                            updated = True
                                        elif action == 'append':
                                            if current_value and new_value:
                                                combined_value = f"{current_value}\n{new_value}"
                                            elif new_value:
                                                combined_value = new_value
                                            else:
                                                combined_value = current_value
                                            setattr(existing, field, combined_value)
                                            updated = True
                                        # 'skip' action does nothing
                                
                                if updated:
                                    existing.save()
                                    results['updated']['tag'] += 1
                                else:
                                    results['skipped']['tag'] += 1
                            else:
                                results['skipped']['tag'] += 1
                        else:
                            # Create new record
                            Tag.objects.create(
                                code=row['code'],
                                name=row['name'],
                                fileable_under=row.get('fileable_under', '') or None,
                                rgb=row.get('rgb', '') or None,
                                url=row.get('url', '') or None
                            )
                            results['imported']['tag'] += 1
                    except Exception as e:
                        results['errors'].append(f"Tag row {row_num}: {str(e)}")
        
        # Import QU (no duplicates to handle)
        qu_file = self.find_latest_csv(input_dir, 'QU')
        if qu_file and os.path.exists(qu_file):
            with open(qu_file, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    try:
                        QU.objects.create(
                            name=row['name'],
                            answer=row['answer']
                        )
                        results['imported']['qu'] += 1
                    except Exception as e:
                        results['errors'].append(f"QU: {str(e)}")
        
        return results
    
    def find_latest_csv(self, directory, model_name):
        """Find the most recent CSV file for a given model"""
        import os
        import glob
        
        pattern = os.path.join(directory, f'{model_name}_*.csv')
        files = glob.glob(pattern)
        if not files:
            return None
        # Return the most recent file (highest timestamp)
        return max(files, key=os.path.getctime)

    def download_csv_view(self, request, model_name):
        """Download CSV file for a specific model"""
        import os
        import glob
        
        try:
            # Find the most recent CSV file for the model
            if model_name == 'ps':
                pattern = 'exports/PS_*.csv'
            elif model_name == 'tag':
                pattern = 'exports/Tag_*.csv'
            elif model_name == 'qu':
                pattern = 'exports/QU_*.csv'
            else:
                messages.error(request, 'Invalid model name')
                return redirect('admin:core_ps_changelist')
            
            files = glob.glob(pattern)
            if not files:
                messages.error(request, f'No CSV files found for {model_name}')
                return redirect('admin:core_ps_changelist')
            
            # Get the most recent file
            filename = max(files, key=os.path.getctime)
            
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{os.path.basename(filename)}"'
            
            with open(filename, 'r', encoding='utf-8') as csvfile:
                response.write(csvfile.read())
            
            return response
            
        except Exception as e:
            messages.error(request, f'Download failed: {str(e)}')
            return redirect('admin:core_ps_changelist')

    def export_columns_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def import_columns_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def export_without_hyperlinks_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def hyperlink_options_view(self, request):
        """AJAX view to get hyperlink options for a field"""
        from .views import hyperlink_options_view
        return hyperlink_options_view(request)
    
    def detect_broken_hyperlinks_view(self, request):
        """Detect and display broken hyperlinks in PS and QU models"""
        from django.shortcuts import render
        from core.models import PS, QU, Tag
        import re
        
        broken_hyperlinks = []
        
        def analyze_hyperlink_structure(text, model_name, record_id, record_name, field_name):
            """Analyze text for broken hyperlink structures"""
            issues = []
            
            # First, validate the overall structure by checking tag balance
            open_tags = text.count('[object=')
            close_tags = text.count('[/object]')
            if open_tags != close_tags:
                issues.append(f'Unclosed hyperlink tags (found {open_tags} opening tags, {close_tags} closing tags)')
            
            # Find all hyperlinks and analyze their structure
            pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
            matches = list(re.finditer(pattern, text))
            
            for i, match in enumerate(matches):
                objects_str = match.group(1)
                hyperlink_text = match.group(2)
                start_pos = match.start()
                end_pos = match.end()
                
                # Check for malformed object strings
                if not objects_str or objects_str.strip() == '':
                    issues.append(f'Empty object list at position {start_pos}')
                
                # Check for invalid tag references
                objects_list = objects_str.split('|')
                for obj in objects_list:
                    if obj.startswith('Tag_'):
                        # Remove Tag_ prefix and any instance number (_1, _2, _3, etc.)
                        tag_code = obj.replace('Tag_', '').replace('_1', '').replace('_2', '').replace('_3', '').replace('_4', '').replace('_5', '')
                        try:
                            Tag.objects.get(id=tag_code)
                        except Tag.DoesNotExist:
                            issues.append(f'Tag {tag_code} does not exist')
                    elif obj.startswith('PS_'):
                        ps_id = obj.replace('PS_', '').replace('_1', '')
                        try:
                            PS.objects.get(id=ps_id)
                        except PS.DoesNotExist:
                            issues.append(f'PS {ps_id} does not exist')
                    elif obj.startswith('QU_'):
                        qu_id = obj.replace('QU_', '').replace('_1', '')
                        try:
                            QU.objects.get(id=qu_id)
                        except QU.DoesNotExist:
                            issues.append(f'QU {qu_id} does not exist')
                
                # Check for truly broken patterns (not just multiple tags)
                # Look for the specific broken pattern: [object=...]text[/object] text [object=...]text[/object][/object]
                # This pattern has an extra closing tag at the end
                if i < len(matches) - 1:
                    next_match = matches[i + 1]
                    # Check if there's an extra [/object] between this hyperlink and the next one
                    between_text = text[end_pos:next_match.start()]
                    if between_text.count('[/object]') > 0:
                        # This might be a broken structure, but let's be more specific
                        # Look for the exact broken pattern
                        broken_pattern = r'\[object=[^\]]+\][^[]*\[/object\][^[]*\[object=[^\]]+\][^[]*\[/object\]\[/object\]'
                        if re.search(broken_pattern, text):
                            issues.append('Broken hyperlink structure with extra closing tag detected')
            
            # Check for specific broken patterns that indicate structural issues
            # Pattern 1: Multiple [object= tags without proper closing
            # Pattern 2: Extra [/object] tags that don't match opening tags
            # Pattern 3: Nested hyperlinks that are actually broken (not just multiple tags)
            
            # Look for the specific broken pattern you mentioned:
            # [object=Tag_TAG1754663624620_1]ἀκμάζοντος[/object] τοῦ [object=Tag_8550_1]σίτου[/object][/object]
            # This has an extra [/object] at the end
            broken_pattern = r'\[object=[^\]]+\][^[]*\[/object\][^[]*\[object=[^\]]+\][^[]*\[/object\]\[/object\]'
            if re.search(broken_pattern, text):
                issues.append('Broken hyperlink structure with extra closing tag detected')
            
            # Check for overlapping hyperlinks that are actually broken
            # Look for patterns like: [object=...]text[object=...]text[/object][/object]
            # This is different from valid multiple tags which would be: [object=...|...]text[/object]
            overlapping_broken_pattern = r'\[object=[^\]]+\][^[]*\[object=[^\]]+\][^[]*\[/object\][^[]*\[/object\]'
            if re.search(overlapping_broken_pattern, text):
                issues.append('Overlapping hyperlink structure detected')
            
            # Check for unclosed hyperlinks by analyzing the structure more carefully
            # Count opening and closing tags in sequence
            tag_positions = []
            for match in re.finditer(r'\[object=|\[/object\]', text):
                tag_positions.append((match.start(), match.group()))
            
            # Analyze tag balance
            stack = []
            for pos, tag in tag_positions:
                if tag == '[object=':
                    stack.append(pos)
                elif tag == '[/object]':
                    if not stack:
                        issues.append(f'Unmatched closing tag at position {pos}')
                    else:
                        stack.pop()
            
            if stack:
                issues.append(f'Unclosed hyperlink tags at positions: {stack}')
            
            return issues
        
        # Check PS content_text field
        for ps in PS.objects.all():
            if not ps.content_text:
                continue
            
            issues = analyze_hyperlink_structure(ps.content_text, 'PS', ps.id, ps.name, 'content_text')
            
            if issues:
                # Process the content_text to show hyperlinks properly
                ps_admin = PSAdmin(PS, self)
                text_with_links, object_names = ps_admin._parse_hyperlinks(ps.content_text, 'ps')
                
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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    
                    names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                
                # Create the content HTML
                content_html = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
                
                broken_hyperlinks.append({
                    'model': 'PS',
                    'record_id': ps.id,
                    'record_name': ps.name,
                    'field': 'content_text',
                    'content_text': ps.content_text,
                    'processed_html': content_html,
                    'issues': issues
                })
        
        # Check QU answer field
        for qu in QU.objects.all():
            if not qu.answer:
                continue
            
            issues = analyze_hyperlink_structure(qu.answer, 'QU', qu.id, qu.name, 'answer')
            
            if issues:
                # Process the answer to show hyperlinks properly
                ps_admin = PSAdmin(PS, self)
                text_with_links, object_names = ps_admin._parse_hyperlinks(qu.answer, 'qu')
                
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
                            f'<a href="{n["url"]}" target="_blank" class="content-hyperlink linked-name-below" data-snippet="{n["snippet"]}" data-code="{n["code"]}" style="color: {n["rgb"]}; font-weight: bold; text-decoration: underline; margin-right: 8px;">{n["name"]}</a>' for n in objects
                        ) + '</div>'
                        color_lines.append(color_line)
                    
                    names_html = '<div class="linked-names-below">' + ''.join(color_lines) + '</div>'
                
                # Create the content HTML
                content_html = f'<div class="toggle-group">{text_with_links}{names_html}</div>'
                
                broken_hyperlinks.append({
                    'model': 'QU',
                    'record_id': qu.id,
                    'record_name': qu.name,
                    'field': 'answer',
                    'content_text': qu.answer,
                    'processed_html': content_html,
                    'issues': issues
                })
        
        # Sort by model, then by record name
        broken_hyperlinks.sort(key=lambda x: (x['model'], x['record_name']))
        
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
            'broken_hyperlinks': broken_hyperlinks,
            'total_broken': len(broken_hyperlinks),
            'ps_broken': len([h for h in broken_hyperlinks if h['model'] == 'PS']),
            'qu_broken': len([h for h in broken_hyperlinks if h['model'] == 'QU']),
        }
        
        return render(request, 'admin/detect_broken_hyperlinks.html', context)

    def create_record_view(self, request):
        """AJAX view to create a new record"""
        from .views import create_record_view
        return create_record_view(request)



    def import_export_tools_view(self, request):
        """Import/Export Tools page"""
        from django.shortcuts import render
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        return render(request, 'admin/import_export_tools.html', context)

    def import_csv_upload_view(self, request):
        """Handle CSV import with file upload"""
        from django.http import JsonResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        files = request.FILES.getlist('files')
        clear_existing = request.POST.get('clear_existing') == 'on'
        
        if not files:
            return JsonResponse({'success': False, 'message': 'No files uploaded'})
        
        try:
            # Create temporary directory for uploaded files
            with tempfile.TemporaryDirectory() as temp_dir:
                # Save uploaded files to temporary directory
                saved_files = []
                for uploaded_file in files:
                    if uploaded_file.name.endswith('.csv'):
                        file_path = os.path.join(temp_dir, uploaded_file.name)
                        with open(file_path, 'wb+') as destination:
                            for chunk in uploaded_file.chunks():
                                destination.write(chunk)
                        saved_files.append(file_path)
                
                if not saved_files:
                    return JsonResponse({'success': False, 'message': 'No valid CSV files found'})
                
                # Run import command with temporary directory
                cmd = ['python3', 'manage.py', 'import_csv', '--input-dir', temp_dir]
                if clear_existing:
                    cmd.append('--clear-existing')
                
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    file_names = [os.path.basename(f) for f in saved_files]
                    msg = f'Data imported successfully from uploaded files: {", ".join(file_names)}'
                    
                    ImportExportLog.objects.create(
                        user=user,
                        action='import',
                        status='success',
                        message=msg,
                        details=result.stdout
                    )
                    
                    return JsonResponse({
                        'success': True, 
                        'message': msg,
                        'output': result.stdout
                    })
                else:
                    msg = f'Import failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='import',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Import failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='import',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def import_interactive_upload_view(self, request):
        """Handle interactive CSV import with file upload"""
        from django.http import JsonResponse
        from django.conf import settings
        import os
        import tempfile
        import shutil
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        # Define user variable early to avoid UnboundLocalError
        user = request.user if request.user.is_authenticated else None
        files = request.FILES.getlist('files')
        clear_existing = request.POST.get('clear_existing') == 'on'
        
        if not files:
            return JsonResponse({'success': False, 'message': 'No files uploaded'})
        
        try:
            # Create a persistent directory for uploaded files
            upload_dir = os.path.join(settings.BASE_DIR, 'temp', 'upload')
            os.makedirs(upload_dir, exist_ok=True)
            
            # Clean up any existing files in the temp directory
            for existing_file in os.listdir(upload_dir):
                file_path = os.path.join(upload_dir, existing_file)
                if os.path.isfile(file_path):
                    os.remove(file_path)
            
            # Save uploaded files to the directory
            saved_files = []
            for uploaded_file in files:
                if uploaded_file.name.endswith('.csv'):
                    file_path = os.path.join(upload_dir, uploaded_file.name)
                    with open(file_path, 'wb+') as destination:
                        for chunk in uploaded_file.chunks():
                            destination.write(chunk)
                    saved_files.append(file_path)
            
            if not saved_files:
                return JsonResponse({'success': False, 'message': 'No valid CSV files found'})
            
            # Store uploaded files in session for interactive import
            request.session['uploaded_files_dir'] = upload_dir
            request.session['uploaded_files'] = [os.path.basename(f) for f in saved_files]
            request.session['clear_existing'] = clear_existing
            
            msg = f'Files uploaded successfully: {", ".join(request.session["uploaded_files"])}'
            
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='success',
                message=msg,
                details=f'Files ready for interactive import: {", ".join(saved_files)}'
            )
            
            return JsonResponse({
                'success': True, 
                'message': msg,
                'redirect_url': '/admin/import-interactive/'
            })
            
        except Exception as e:
            msg = f'Upload failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def export_csv_upload_view(self, request):
        """Handle CSV export with file download"""
        from django.http import JsonResponse, HttpResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        
        try:
            # Create a temporary directory for the export
            with tempfile.TemporaryDirectory() as temp_dir:
                # Run the export command with custom output directory
                result = subprocess.run([
                    'python3', 'manage.py', 'export_csv', '--output-dir', temp_dir
                ], capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    # Find the exported files in the temp directory
                    exported_files = []
                    for pattern in ['PS_*.csv', 'Tag_*.csv', 'QU_*.csv']:
                        files = os.path.join(temp_dir, pattern)
                        import glob
                        files = glob.glob(files)
                        if files:
                            latest_file = max(files, key=os.path.getctime)
                            exported_files.append(latest_file)
                    
                    if exported_files:
                        # Create a zip file containing all exported files
                        import zipfile
                        import io
                        
                        zip_buffer = io.BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            for file_path in exported_files:
                                file_name = os.path.basename(file_path)
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    zip_file.writestr(file_name, f.read())
                        
                        zip_buffer.seek(0)
                        
                        # Create HTTP response with the zip file
                        response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                        
                        # Generate timestamp for filename
                        from django.utils import timezone
                        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
                        filename = f'malaf_export_{timestamp}.zip'
                        
                        response['Content-Disposition'] = f'attachment; filename="{filename}"'
                        
                        # Log the export
                        file_list = ', '.join([os.path.basename(f) for f in exported_files])
                        msg = f'Data exported successfully. Files: {file_list}'
                        
                        ImportExportLog.objects.create(
                            user=user,
                            action='export',
                            status='success',
                            message=msg,
                            details=result.stdout
                        )
                        
                        return response
                    else:
                        msg = 'Export completed but no files found'
                        ImportExportLog.objects.create(
                            user=user,
                            action='export',
                            status='error',
                            message=msg,
                            details=result.stdout
                        )
                        return JsonResponse({'success': False, 'message': msg})
                else:
                    msg = f'Export failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='export',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Export failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='export',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})

    def export_columns_upload_view(self, request):
        """Handle column-based export with file download"""
        from django.http import JsonResponse, HttpResponse
        from django.conf import settings
        import os
        import tempfile
        import subprocess
        from .models import ImportExportLog
        
        if request.method != 'POST':
            return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
        
        user = request.user if request.user.is_authenticated else None
        
        # Get export options
        include_id = request.POST.get('include_id') == 'true'
        export_ps = request.POST.get('export_ps') == 'true'
        export_tags = request.POST.get('export_tags') == 'true'
        export_qu = request.POST.get('export_qu') == 'true'
        
        if not any([export_ps, export_tags, export_qu]):
            return JsonResponse({'success': False, 'message': 'Please select at least one data type to export'})
        
        try:
            # Create a temporary directory for the export
            with tempfile.TemporaryDirectory() as temp_dir:
                # Build command based on selected options
                cmd = ['python3', 'manage.py', 'export_columns', '--output-dir', temp_dir]
                
                if include_id:
                    cmd.append('--include-id')
                
                if export_ps:
                    cmd.extend(['--model', 'ps'])
                if export_tags:
                    cmd.extend(['--model', 'tag'])
                if export_qu:
                    cmd.extend(['--model', 'qu'])
                
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=settings.BASE_DIR)
                
                if result.returncode == 0:
                    # Find the exported files in the temp directory
                    exported_files = []
                    for pattern in ['PS_*.csv', 'Tag_*.csv', 'QU_*.csv']:
                        files = os.path.join(temp_dir, pattern)
                        import glob
                        files = glob.glob(files)
                        if files:
                            latest_file = max(files, key=os.path.getctime)
                            exported_files.append(latest_file)
                    
                    if exported_files:
                        # Create a zip file containing all exported files
                        import zipfile
                        import io
                        
                        zip_buffer = io.BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                            for file_path in exported_files:
                                file_name = os.path.basename(file_path)
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    zip_file.writestr(file_name, f.read())
                        
                        zip_buffer.seek(0)
                        
                        # Create HTTP response with the zip file
                        response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                        
                        # Generate timestamp for filename
                        from django.utils import timezone
                        timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
                        
                        # Create descriptive filename based on selected models
                        selected_models = []
                        if export_ps:
                            selected_models.append('PS')
                        if export_tags:
                            selected_models.append('Tag')
                        if export_qu:
                            selected_models.append('QU')
                        
                        models_str = '_'.join(selected_models)
                        filename = f'malaf_columns_{models_str}_{timestamp}.zip'
                        
                        response['Content-Disposition'] = f'attachment; filename="{filename}"'
                        
                        # Log the export
                        file_list = ', '.join([os.path.basename(f) for f in exported_files])
                        msg = f'Column export completed successfully. Files: {file_list}'
                        
                        ImportExportLog.objects.create(
                            user=user,
                            action='export_columns',
                            status='success',
                            message=msg,
                            details=result.stdout
                        )
                        
                        return response
                    else:
                        msg = 'Export completed but no files found'
                        ImportExportLog.objects.create(
                            user=user,
                            action='export_columns',
                            status='error',
                            message=msg,
                            details=result.stdout
                        )
                        return JsonResponse({'success': False, 'message': msg})
                else:
                    msg = f'Export failed: {result.stderr}'
                    ImportExportLog.objects.create(
                        user=user,
                        action='export_columns',
                        status='error',
                        message=msg,
                        details=result.stderr
                    )
                    return JsonResponse({'success': False, 'message': msg})
                    
        except Exception as e:
            msg = f'Export failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='export_columns',
                status='error',
                message=msg,
                details=str(e)
            )
            return JsonResponse({'success': False, 'message': msg})


    def tag_options_view(self, request):
        """AJAX view to get tag options for a field"""
        from .views import tag_options_view
        return tag_options_view(request)

    def create_tag_view(self, request):
        """Create a new tag"""
        from django.shortcuts import render, redirect
        from django.http import JsonResponse
        from .models import Tag
        import json
        
        if request.method == 'POST':
            # Check if this is an AJAX request
            if request.headers.get('content-type') == 'application/json':
                try:
                    data = json.loads(request.body)
                    name = data.get('name', '').strip()
                    rgb = data.get('rgb', '#000000').strip()
                    
                    if not name:
                        return JsonResponse({'success': False, 'error': 'Name is required'})
                    
                    # Generate code
                    base_code = '00' + name
                    code = base_code
                    counter = 0
                    while Tag.objects.filter(code=code).exists():
                        counter += 1
                        code = f'{counter:02d}{name}'
                    
                    # Create the tag
                    tag = Tag.objects.create(
                        code=code,
                        name=name,
                        rgb=rgb
                    )
                    
                    return JsonResponse({
                        'success': True,
                        'code': tag.code,
                        'name': tag.name,
                        'rgb': tag.rgb
                    })
                    
                except json.JSONDecodeError:
                    return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
                except Exception as e:
                    return JsonResponse({'success': False, 'error': str(e)})
            
            # Handle form-based request
            name = request.POST.get('name')
            fileable_under = request.POST.get('fileable_under')
            rgb = request.POST.get('rgb', '#000000')
            
            if name:
                # Generate code
                base_code = '00' + name
                code = base_code
                counter = 0
                while Tag.objects.filter(code=code).exists():
                    counter += 1
                    code = f'{counter:02d}{name}'
                
                Tag.objects.create(
                    code=code,
                    name=name,
                    fileable_under=fileable_under,
                    rgb=rgb
                )
                messages.success(request, f'Tag "{name}" created successfully!')
                return redirect('admin:core_tag_changelist')
        
        return render(request, 'admin/create_tag.html', {
            'site_title': self.site_title,
            'site_header': self.site_header,
        })

    def tag_visualization_view(self, request):
        """Tag visualization page with interactive network graph"""
        from django.shortcuts import render
        
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        return render(request, 'admin/tag_visualization.html', context)

    def batch_tag_add_view(self, request):
        """Handle batch tag addition with support for both old and new formats"""
        from core.models import PS, Tag, BatchTagLog, BatchTagCommandLog
        from django.contrib import messages
        from django.http import JsonResponse
        from django.utils import timezone
        import re
        import json
        
        if request.method == 'POST':
            # Check if this is a JSON request (new format with selected actions)
            if request.content_type == 'application/json':
                try:
                    data = json.loads(request.body)
                    selected_actions = data.get('selected_actions', [])
                    selected_tags = data.get('selected_tags', [])
                    
                    # Handle selected_actions format using the fixed function
                    if selected_actions:
                        from core.admin.views.batch_tag_views import _handle_selected_actions
                        return _handle_selected_actions(request, data, selected_actions, selected_tags)
                    
                    # Handle old format (form POST)
                    selected_tags = request.POST.get('selected_tags', '').split(',')
                    snippets = request.POST.get('snippets', '').split('\n')
                    case_sensitive = request.POST.get('case_sensitive', 'true').lower() == 'true'
                    
                    if not selected_tags or not selected_tags[0]:
                        messages.error(request, 'Please select at least one tag.')
                        return redirect('admin:batch_tag')
                    
                    if not snippets or not snippets[0].strip():
                        messages.error(request, 'Please enter at least one snippet.')
                        return redirect('admin:batch_tag')
                    
                    # Get tag objects
                    try:
                        tags = Tag.objects.filter(code__in=selected_tags)
                        if not tags.exists():
                            messages.error(request, 'Selected tags not found.')
                            return redirect('admin:batch_tag')
                    except Exception as e:
                        messages.error(request, f'Error retrieving tags: {str(e)}')
                        return redirect('admin:batch_tag')
                    
                    # Process snippets
                    snippets = [s.strip() for s in snippets if s.strip()]
                    updated_count = 0
                    
                    for ps in PS.objects.all():
                        if not ps.content_text:
                            continue
                        
                        text = ps.content_text
                        modified = False
                        
                        for snippet in snippets:
                            # Create simple pattern for exact matching
                            pattern_str = self.create_simple_pattern(snippet, case_sensitive)
                            # Use case sensitivity based on user choice
                            flags = 0 if case_sensitive else re.IGNORECASE
                            pattern = re.compile(pattern_str, flags)
                            
                            # Normalize text for matching if case insensitive
                            normalized_text = self.normalize_text_for_matching(text, case_sensitive)
                            matches = pattern.finditer(normalized_text)
                            
                            for match in matches:
                                matched_text = match.group(0)
                                start_pos = match.start()
                                end_pos = match.end()
                                
                                # Additional check to ensure it's a whole word match
                                if not self.is_whole_word_match(text, start_pos, end_pos, snippet):
                                    # Log this as a skipped partial word match
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: Partial word match for snippet "{snippet}" in "{matched_text}"'
                                        )
                                    continue
                                
                                # Check for existing tags and filter out duplicates
                                # Use the original snippet text, not the matched_text (which might be normalized)
                                has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                                    text, snippet, tags, case_sensitive
                                )
                                
                                # Skip if no new tags to add (all are duplicates)
                                if not new_tags_to_add:
                                    # Log skipped action
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: All tags already exist for snippet "{matched_text}"'
                                        )
                                    continue
                                
                                # Additional check: if there's already a hyperlink for this exact snippet, skip it
                                exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                if re.search(exact_hyperlink_pattern, text):
                                    # Log skipped action - hyperlink already exists
                                    for tag in tags:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='skip',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Skipped: Hyperlink already exists for snippet "{matched_text}"'
                                        )
                                    continue
                                
                                if has_existing:
                                    # Add new tags to existing hyperlink
                                    for tag in new_tags_to_add:
                                        # Find the existing hyperlink and add the new tag
                                        existing_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                        match_obj = re.search(existing_hyperlink_pattern, text)
                                        if match_obj:
                                            existing_tags_str = match_obj.group(1)
                                            # Add the new tag to existing tags
                                            updated_tags = existing_tags_str + ',' + tag.code
                                            # Replace the existing hyperlink with updated one
                                            updated_hyperlink = f'[object={updated_tags}]{matched_text}[/object]'
                                            text = text.replace(match_obj.group(0), updated_hyperlink)
                                            modified = True
                                            
                                            # Log the action
                                            BatchTagLog.objects.create(
                                                user=request.user,
                                                action='add',
                                                tag_name=tag.name,
                                                snippet=matched_text,
                                                ps_name=ps.name,
                                                details=f'Batch tagging - Added tag to existing hyperlink for snippet "{matched_text}"'
                                            )
                                else:
                                    # Create new hyperlink with all tags
                                    tag_codes = [tag.code for tag in new_tags_to_add]
                                    hyperlink = f'[object={",".join(tag_codes)}]{matched_text}[/object]'
                                    text = text[:start_pos] + hyperlink + text[end_pos:]
                                    modified = True
                                    
                                    # Log the action
                                    for tag in new_tags_to_add:
                                        BatchTagLog.objects.create(
                                            user=request.user,
                                            action='add',
                                            tag_name=tag.name,
                                            snippet=matched_text,
                                            ps_name=ps.name,
                                            details=f'Batch tagging - Created new hyperlink for snippet "{matched_text}"'
                                        )
                        
                        if modified:
                            ps.content_text = text
                            ps.save()
                            updated_count += 1
                    
                    # Log the batch command
                    import time
                    start_time = time.time()
                    
                    # Collect tag and snippet information
                    tag_codes = set()
                    tag_names = set()
                    snippets = set()
                    
                    for snippet in snippets:
                        snippets.add(snippet)
                    
                    # Get tag information from selected_tags
                    for tag in tags:
                        tag_codes.add(tag.code)
                        tag_names.add(tag.name)
                    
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
                            total_tags_added=len(tags) * len(snippets),  # Approximate
                            total_skipped=0,  # Approximate
                            details=f'Batch tag addition command executed',
                            execution_time_ms=execution_time
                        )
                    
                    messages.success(request, f'Successfully updated {updated_count} PS records with batch tags.')
                    return redirect('admin:batch_tag')
                    
                except json.JSONDecodeError:
                    return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
                except Exception as e:
                    return JsonResponse({'success': False, 'error': str(e)})
            
            # Handle old format (form POST)
            selected_tags = request.POST.get('selected_tags', '').split(',')
            snippets = request.POST.get('snippets', '').split('\n')
            case_sensitive = request.POST.get('case_sensitive', 'true').lower() == 'true'
            
            if not selected_tags or not selected_tags[0]:
                messages.error(request, 'Please select at least one tag.')
                return redirect('admin:batch_tag')
            
            if not snippets or not snippets[0].strip():
                messages.error(request, 'Please enter at least one snippet.')
                return redirect('admin:batch_tag')
            
            # Get tag objects
            try:
                tags = Tag.objects.filter(code__in=selected_tags)
                if not tags.exists():
                    messages.error(request, 'Selected tags not found.')
                    return redirect('admin:batch_tag')
            except Exception as e:
                messages.error(request, f'Error retrieving tags: {str(e)}')
                return redirect('admin:batch_tag')
            
            # Process snippets
            snippets = [s.strip() for s in snippets if s.strip()]
            updated_count = 0
            
            for ps in PS.objects.all():
                if not ps.content_text:
                    continue
                
                text = ps.content_text
                modified = False
                
                for snippet in snippets:
                    # Create simple pattern for exact matching
                    pattern_str = self.create_simple_pattern(snippet, case_sensitive)
                    # Use case sensitivity based on user choice
                    flags = 0 if case_sensitive else re.IGNORECASE
                    pattern = re.compile(pattern_str, flags)
                    
                    # Normalize text for matching if case insensitive
                    normalized_text = self.normalize_text_for_matching(text, case_sensitive)
                    matches = pattern.finditer(normalized_text)
                    
                    for match in matches:
                        matched_text = match.group(0)
                        start_pos = match.start()
                        end_pos = match.end()
                        
                        # Additional check to ensure it's a whole word match
                        if not self.is_whole_word_match(text, start_pos, end_pos, snippet):
                            # Log this as a skipped partial word match
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: Partial word match for snippet "{snippet}" in "{matched_text}"'
                                )
                            continue
                        
                        # Check for existing tags and filter out duplicates
                        # Use the original snippet text, not the matched_text (which might be normalized)
                        has_existing, existing_tags, new_tags_to_add = self.check_existing_tags_for_snippet(
                            text, snippet, tags, case_sensitive
                        )
                        
                        # Skip if no new tags to add (all are duplicates)
                        if not new_tags_to_add:
                            # Log skipped action
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: All tags already exist for snippet "{matched_text}"'
                                )
                            continue
                        
                        # Additional check: if there's already a hyperlink for this exact snippet, skip it
                        exact_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                        if re.search(exact_hyperlink_pattern, text):
                            # Log skipped action - hyperlink already exists
                            for tag in tags:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='skip',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Skipped: Hyperlink already exists for snippet "{matched_text}"'
                                )
                            continue
                        
                        if has_existing:
                            # Add new tags to existing hyperlink
                            for tag in new_tags_to_add:
                                # Find the existing hyperlink and add the new tag
                                existing_hyperlink_pattern = r'\[object=([^\]]*)\]' + re.escape(matched_text) + r'\[/object\]'
                                match_obj = re.search(existing_hyperlink_pattern, text)
                                if match_obj:
                                    existing_tags_str = match_obj.group(1)
                                    # Add the new tag to existing tags
                                    updated_tags = existing_tags_str + ',' + tag.code
                                    # Replace the existing hyperlink with updated one
                                    updated_hyperlink = f'[object={updated_tags}]{matched_text}[/object]'
                                    text = text.replace(match_obj.group(0), updated_hyperlink)
                                    modified = True
                                    
                                    # Log the action
                                    BatchTagLog.objects.create(
                                        user=request.user,
                                        action='add',
                                        tag_name=tag.name,
                                        snippet=matched_text,
                                        ps_name=ps.name,
                                        details=f'Batch tagging - Added tag to existing hyperlink for snippet "{matched_text}"'
                                    )
                        else:
                            # Create new hyperlink with all tags
                            tag_codes = [tag.code for tag in new_tags_to_add]
                            hyperlink = f'[object={",".join(tag_codes)}]{matched_text}[/object]'
                            text = text[:start_pos] + hyperlink + text[end_pos:]
                            modified = True
                            
                            # Log the action
                            for tag in new_tags_to_add:
                                BatchTagLog.objects.create(
                                    user=request.user,
                                    action='add',
                                    tag_name=tag.name,
                                    snippet=matched_text,
                                    ps_name=ps.name,
                                    details=f'Batch tagging - Created new hyperlink for snippet "{matched_text}"'
                                )
                
                if modified:
                    ps.content_text = text
                    ps.save()
                    updated_count += 1
            
            # Log the batch command
            import time
            start_time = time.time()
            
            # Collect tag and snippet information
            tag_codes = set()
            tag_names = set()
            snippets = set()
            
            for snippet in snippets:
                snippets.add(snippet)
            
            # Get tag information from selected_tags
            for tag in tags:
                tag_codes.add(tag.code)
                tag_names.add(tag.name)
            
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
                    total_tags_added=len(tags) * len(snippets),  # Approximate
                    total_skipped=0,  # Approximate
                    details=f'Batch tag addition command executed',
                    execution_time_ms=execution_time
                )
            
            messages.success(request, f'Successfully updated {updated_count} PS records with batch tags.')
            return redirect('admin:batch_tag')
        
        return redirect('admin:batch_tag')
