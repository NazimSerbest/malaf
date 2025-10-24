from django.contrib import admin
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db import models
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect, render
from django.http import HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from django.urls import path
from django import forms
from core.models import QU, Tag, PS, UnifiedAnnotation
from core.views import tag_options_view, create_tag_view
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

class QUAdmin(AdminDynPaginationMixin, admin.ModelAdmin):
    list_display = ('name_with_links', 'answer_toggle')
    list_filter = ('name',)
    search_fields = ('name', 'answer')
    list_per_page = 25
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv']
    actions_on_top = True
    
    # Permission methods - allow all staff members to access QU records
    def has_view_permission(self, request, obj=None):
        return request.user.is_staff
    
    def has_add_permission(self, request):
        return request.user.is_staff
    
    def has_change_permission(self, request, obj=None):
        return request.user.is_staff
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_staff
    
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
            path('add_qu_annotation/', self.add_qu_annotation, name='add_qu_annotation'),
            path('remove_qu_annotation/', self.remove_qu_annotation, name='remove_qu_annotation'),
            path('batch_add_annotations/', self.batch_add_annotations, name='batch_add_annotations'),
            path('get_unified_annotations/', self.get_unified_annotations, name='get_unified_annotations'),
            path('batch_remove_annotations/', self.batch_remove_annotations, name='batch_remove_annotations'),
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
        from core.widgets import HyperlinkTextareaWidget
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

    def name_with_links(self, obj):
        """Render the QU name with right-aligned action buttons, and hyperlinks grouped by RGB horizontally below."""
        # Extract the reverse call outside the f-string to avoid backslash issues
        qu_change_url = reverse('admin:core_qu_change', args=[obj.id])
        header_html = (
            f'<div class="qu-name-header" style="display: flex; align-items: center; justify-content: flex-start; gap: 10px;">'
            f'  <div class="qu-name"><a href="{qu_change_url}">{obj.name}</a></div>'
            f'  <div class="qu-name-actions" style="display: inline-flex; gap: 6px;">'
            f'    <button type="button" onclick="event.preventDefault(); event.stopPropagation(); showAddOptions(\'{obj.id}\')" '
            f'            title="Add" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: inline-flex; align-items: center; justify-content: center; font-weight: bold;">+</button>'
            f'    <button type="button" onclick="event.preventDefault(); event.stopPropagation(); quUnifiedRemoveOptions(\'{obj.id}\')" '
            f'            title="Remove" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: inline-flex; align-items: center; justify-content: center; font-weight: bold;">-</button>'
            f'  </div>'
            f'</div>'
        )
        
        # OPTIMIZATION: Use prefetched annotations if available, otherwise fallback to direct query
        if hasattr(obj, '_prefetched_annotations'):
            annotations = obj._prefetched_annotations
        else:
            annotations = UnifiedAnnotation.objects.filter(
                source_type='qu',
                source_id=obj.id
            )
        
        # OPTIMIZATION: Get all target IDs first to avoid N+1 queries
        tag_ids = []
        ps_ids = []
        for annotation in annotations:
            if annotation.target_type == 'tag' and annotation.target_id:
                tag_ids.append(annotation.target_id)
            elif annotation.target_type == 'ps' and annotation.target_id:
                ps_ids.append(annotation.target_id)
        
        # OPTIMIZATION: Fetch all Tag and PS objects in bulk
        tags_map = {}
        if tag_ids:
            tags_map = {tag.id: tag for tag in Tag.objects.filter(id__in=tag_ids)}
        
        ps_map = {}
        if ps_ids:
            ps_map = {ps.id: ps for ps in PS.objects.filter(id__in=ps_ids)}
        
        # Group links by RGB color
        color_to_links = {}
        for annotation in annotations:
            if annotation.target_type == 'tag' and annotation.target_id:
                tag_obj = tags_map.get(annotation.target_id)
                if tag_obj:
                    color = tag_obj.rgb if tag_obj.rgb else '#666666'
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={tag_obj.id}'
                    link_html = f'<a href="{url}" target="_blank" class="content-hyperlink" style="color: {color}; font-weight: bold; text-decoration: underline;">{tag_obj.name}</a>'
                    color_to_links.setdefault(color, []).append(link_html)
            elif annotation.target_type == 'ps' and annotation.target_id:
                ps_obj = ps_map.get(annotation.target_id)
                if ps_obj:
                    color = '#007cba'
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=ps&code={ps_obj.id}'
                    link_html = f'<a href="{url}" target="_blank" class="content-hyperlink" style="color: {color}; font-weight: bold; text-decoration: underline;">{ps_obj.name}</a>'
                    color_to_links.setdefault(color, []).append(link_html)

        if not color_to_links:
            return mark_safe(header_html)

        # Render color groups horizontally
        groups_html_parts = []
        for color, links in color_to_links.items():
            # Individual group shown inline with color indicator and links separated by commas
            group_html = (
                f'<div class="qu-link-group" style="display: inline-flex; align-items: center; gap: 6px; margin-right: 12px; margin-top: 6px; white-space: nowrap;">'
                f'<span class="qu-link-items">{", ".join(links)}</span>'
                f'</div>'
            )
            groups_html_parts.append(group_html)

        groups_container = '<div class="qu-name-links" style="display: block; margin-top: 6px;">' + ''.join(groups_html_parts) + '</div>'
        return mark_safe(header_html + groups_container)

    name_with_links.short_description = 'Name'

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
        """Display answer with toggle functionality only; hyperlinks are rendered under the name column."""
        if not obj.answer:
            return '-'
        # Get clean answer content without bracket markup
        clean_answer = self._get_clean_answer_content(obj.answer)
        # Render the main content with toggle functionality
        main_content = self._render_toggle_column(clean_answer, obj.id, 'answer', always_untoggled=True)
        return mark_safe(f'<div class="field-answer_toggle">{main_content}</div>')
    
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

    def _get_clean_answer_content(self, answer_text):
        """Get clean answer content without bracket markup"""
        if not answer_text:
            return answer_text
        
        import re
        
        # Remove all [object=...]...[/object] patterns
        content_text = re.sub(r'\[object=[^\]]+\](.*?)\[/object\]', r'\1', answer_text)
        
        # Remove #Tags: section if it exists
        content_text = re.sub(r'\n#Tags:.*$', '', content_text, flags=re.DOTALL)
        content_text = re.sub(r'#Tags:.*$', '', content_text, flags=re.DOTALL)
        
        # Clean up any double line breaks
        content_text = re.sub(r'\n\s*\n', '\n', content_text)
        
        return content_text.strip()

    def _render_tags_section(self, obj_id, tags_section):
        """Render the tags section with add/remove buttons using unified annotation system"""
        # Get annotations for this QU from UnifiedAnnotation model
        annotations = UnifiedAnnotation.objects.filter(
            source_type='qu',
            source_id=obj_id
        ).order_by('start_offset')
        
        # Build the display with colored links
        links = []
        for annotation in annotations:
            # Tag reference via unified annotations
            if annotation.target_type == 'tag' and annotation.target_id:
                try:
                    tag_obj = Tag.objects.get(id=annotation.target_id)
                    color = tag_obj.rgb if tag_obj.rgb else '#666666'
                    from django.urls import reverse
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=tag&code={tag_obj.id}'
                    link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{tag_obj.name}</a>'
                    links.append(link_html)
                except Tag.DoesNotExist:
                    pass
            # PS reference via unified annotations
            elif annotation.target_type == 'ps' and annotation.target_id:
                try:
                    ps_obj = PS.objects.get(id=annotation.target_id)
                    from django.urls import reverse
                    url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=ps&code={ps_obj.id}'
                    link_html = f'<a href="{url}" target="_blank" style="color: #007cba; text-decoration: none; font-weight: bold;">{ps_obj.name}</a>'
                    links.append(link_html)
                except PS.DoesNotExist:
                    pass
        
        # Join all links
        links_html = ' '.join(links) if links else '<span style="color: #999;">No tags</span>'
        
        return f'''
            <div class="field-tags-section" style="margin-top: 10px; padding: 10px; background: #f9f9f9; border-radius: 5px;">
                <div style="display: flex; align-items: center; gap: 8px;">
                    {links_html}
                    <button type="button" onclick="addQUAnnotation(\'{obj_id}\')" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">+</button>
                    <button type="button" onclick="removeQUAnnotation(\'{obj_id}\', event)" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">-</button>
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
            
            # All headers should be toggle buttons (collapsed by default) - horizontal layout
            html_parts.append(f'<div class="qu-toggle-header" data-qu-id="{obj_id}" data-section="answer" data-index="{i}" data-content="{item_content_with_links}">{item_name}</div>')
        
        html_parts_str = "".join(html_parts)
        result = f'<div class="toggle-group"><div class="qu-toggle-headers">{html_parts_str}</div>{names_html}</div>'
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
        """Parse hyperlinks in format [object=Table_Code_Instance]Snippet[/object] where Code is formatted as **Name for tags"""
        if not text:
            return text, []
        from core.models import Tag, PS, QU
        import re
        pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
        object_names = []
        seen_objects = set()  # Track seen objects to avoid duplicates
        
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
                        try:
                            # For tags, code should be in format **Name where * are digits
                            # Extract the actual tag name from the code
                            if code.startswith('00'):
                                tag_name = code[2:]  # Remove '00' prefix
                                ph = Tag.objects.get(name=tag_name)
                            else:
                                # Fallback: try to get by code directly
                                ph = Tag.objects.get(id=code)
                            
                            if ph.name:
                                # Use RGB if available, otherwise use a default color
                                rgb_color = ph.rgb if ph.rgb else '#666666'
                                colors_for_hyperlink.append(rgb_color)
                                hyperlink_objects.append({
                                    'name': ph.name, 
                                    'rgb': rgb_color, 
                                    'url': url,
                                    'unique_id': unique_id
                                })
                        except Tag.DoesNotExist:
                            pass
                    elif table_name.lower() == 'ps':
                        try:
                            ps = PS.objects.get(id=code)
                            if ps.name:
                                colors_for_hyperlink.append('#666666')  # Grey for PS
                                hyperlink_objects.append({
                                    'name': ps.name, 
                                    'rgb': '#666666', 
                                    'url': url,
                                    'unique_id': unique_id
                                })
                        except PS.DoesNotExist:
                            pass
                    elif table_name.lower() == 'qu':
                        try:
                            qu = QU.objects.get(id=code)
                            if qu.name:
                                colors_for_hyperlink.append('#666666')  # Grey for QU
                                hyperlink_objects.append({
                                    'name': qu.name, 
                                    'rgb': '#666666', 
                                    'url': url,
                                    'unique_id': unique_id
                                })
                        except QU.DoesNotExist:
                            pass
            
            # Add objects to the list only if not seen before
            for obj in hyperlink_objects:
                if obj['unique_id'] not in seen_objects:
                    object_names.append({
                        'name': obj['name'], 
                        'rgb': obj['rgb'], 
                        'url': obj['url']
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

    def _update_legacy_hyperlinks_in_answer(self, answer_text):
        """Update legacy hyperlink format to new format in Answer cell contents"""
        if not answer_text:
            return answer_text
        
        import re
        from core.models import Tag
        
        # Legacy pattern: [object=tag_Tag.Code_Instance]TagName[/object]
        # New pattern: [object=tag_00TagName_Instance]TagName[/object]
        legacy_pattern = r'\[object=tag_([^_]+)_(\d+)\](.*?)\[/object\]'
        
        def replace_legacy_hyperlink(match):
            legacy_code = match.group(1)  # This is the old Tag.Code format
            instance = match.group(2)
            snippet = match.group(3)  # This should be the TagName for QU and Tag
            
            # For QU and Tag, snippet should equal TagName
            # Try to find the tag by name first (since snippet = TagName)
            try:
                tag = Tag.objects.get(name=snippet)
                new_code = f"00{tag.name}"  # New format: 00 + TagName
                return f'[object=tag_{new_code}_{instance}]{snippet}[/object]'
            except Tag.DoesNotExist:
                # If not found by name, try to find by the legacy code
                try:
                    tag = Tag.objects.get(id=legacy_code)
                    new_code = f"00{tag.name}"
                    return f'[object=tag_{new_code}_{instance}]{snippet}[/object]'
                except Tag.DoesNotExist:
                    # If tag doesn't exist, keep the original format
                    return match.group(0)
        
        # Replace legacy tag hyperlinks
        updated_text = re.sub(legacy_pattern, replace_legacy_hyperlink, answer_text)
        
        return updated_text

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
            writer.writerow(['id', 'name', 'answer'])
            for obj in queryset:
                writer.writerow([obj.id, obj.name, obj.answer])
        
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
        
        try:
            # Tag model does not have 'code'; return id, name, rgb
            tags_qs = Tag.objects.all().only('id', 'name', 'rgb')[:1000]
            tags = [{
                'id': tag.id,
                'name': tag.name,
                'rgb': getattr(tag, 'rgb', None) or '#666666'
            } for tag in tags_qs]
            return JsonResponse({
                'success': True,
                'tags': tags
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

    def add_qu_annotation(self, request):
        """Add a new annotation to a QU record (UnifiedAnnotation)"""
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                annotation_type = data.get('annotation_type')
                target_id = data.get('target_id')
                
                if not qu_id or not annotation_type or not target_id:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': 'QU record not found'})
                
                # Create a new UnifiedAnnotation
                if annotation_type == 'tag':
                    try:
                        # Accept either numeric id or code for Tag
                        try:
                            tag = Tag.objects.get(id=int(target_id))
                        except (ValueError, TypeError, Tag.DoesNotExist):
                            tag = Tag.objects.get(code=str(target_id))
                        snippet_text = (qu.answer or '')
                        UnifiedAnnotation.objects.create(
                            source_type='qu',
                            source_id=qu.id,
                            source_name=qu.name,
                            target_type='tag',
                            target_id=tag.id,
                            target_name=tag.name,
                            start_offset=0,
                            end_offset=len(snippet_text),
                            snippet=snippet_text[:255],
                            annotation_type='Manual',
                            confidence=1.0,
                            created_by=request.user,
                            updated_by=request.user
                        )
                        return JsonResponse({'success': True, 'message': f'Tag annotation created: {qu.name} -> {tag.name}'})
                    except Tag.DoesNotExist:
                        return JsonResponse({'success': False, 'error': 'Tag not found'})

                elif annotation_type == 'ps':
                    try:
                        ps_record = PS.objects.get(id=target_id)
                        snippet_text = (qu.answer or '')
                        UnifiedAnnotation.objects.create(
                            source_type='qu',
                            source_id=qu.id,
                            source_name=qu.name,
                            target_type='ps',
                            target_id=ps_record.id,
                            target_name=ps_record.name,
                            start_offset=0,
                            end_offset=len(snippet_text),
                            snippet=snippet_text[:255],
                            annotation_type='Manual',
                            confidence=1.0,
                            created_by=request.user,
                            updated_by=request.user
                        )
                        return JsonResponse({'success': True, 'message': f'PS annotation created: {qu.name} -> {ps_record.name}'})
                    except PS.DoesNotExist:
                        return JsonResponse({'success': False, 'error': 'PS record not found'})
                
                else:
                    return JsonResponse({'success': False, 'error': 'Invalid annotation type'})
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})

    def batch_add_annotations(self, request):
        """Create multiple UnifiedAnnotation entries for selected tags and PS for a given QU."""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
        try:
            data = json.loads(request.body)
            qu_id = data.get('qu_id')
            tag_ids = data.get('tag_ids', [])
            ps_ids = data.get('ps_ids', [])

            if not qu_id:
                return JsonResponse({'success': False, 'error': 'Missing qu_id'})

            try:
                qu = QU.objects.get(id=qu_id)
            except QU.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'QU not found'})

            created_count = 0

            # Create tag annotations
            for tag_id in tag_ids:
                try:
                    tag = Tag.objects.get(id=tag_id)
                except Tag.DoesNotExist:
                    continue
                UnifiedAnnotation.objects.create(
                    source_type='qu',
                    source_id=qu.id,
                    source_name=qu.name,
                    target_type='tag',
                    target_id=tag.id,
                    target_name=tag.name,
                    start_offset=0,
                    end_offset=0,
                    snippet='',
                    annotation_type='Manual',
                    confidence=1.0,
                    created_by=request.user,
                    updated_by=request.user
                )
                created_count += 1

            # Create PS annotations
            for ps_id in ps_ids:
                try:
                    ps_obj = PS.objects.get(id=ps_id)
                except PS.DoesNotExist:
                    continue
                UnifiedAnnotation.objects.create(
                    source_type='qu',
                    source_id=qu.id,
                    source_name=qu.name,
                    target_type='ps',
                    target_id=ps_obj.id,
                    target_name=ps_obj.name,
                    start_offset=0,
                    end_offset=0,
                    snippet='',
                    annotation_type='Manual',
                    confidence=1.0,
                    created_by=request.user,
                    updated_by=request.user
                )
                created_count += 1

            return JsonResponse({'success': True, 'message': f'{created_count} annotation(s) created'})
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    def get_unified_annotations(self, request):
        """Return current UnifiedAnnotation entries for a given QU (both tags and PS)."""
        if request.method != 'GET':
            return JsonResponse({'success': False, 'error': 'Only GET method allowed'})
        qu_id = request.GET.get('qu_id')
        if not qu_id:
            return JsonResponse({'success': False, 'error': 'Missing qu_id'})
        try:
            annotations = UnifiedAnnotation.objects.filter(source_type='qu', source_id=qu_id).values(
                'id', 'target_type', 'target_id', 'target_name'
            )
            # enrich with rgb for tags
            ann_list = []
            for a in annotations:
                rgb = None
                if a['target_type'] == 'tag':
                    try:
                        tag = Tag.objects.only('rgb').get(id=a['target_id'])
                        rgb = tag.rgb
                    except Tag.DoesNotExist:
                        rgb = None
                ann_list.append({
                    'id': a['id'],
                    'target_type': a['target_type'],
                    'target_id': a['target_id'],
                    'target_name': a['target_name'],
                    'rgb': rgb or '#666666',
                })
            return JsonResponse({'success': True, 'annotations': ann_list})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    def batch_remove_annotations(self, request):
        """Remove selected UnifiedAnnotation entries by ids for a given QU."""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'error': 'Only POST method allowed'})
        try:
            data = json.loads(request.body)
            qu_id = data.get('qu_id')
            annotation_ids = data.get('annotation_ids', [])
            if not qu_id:
                return JsonResponse({'success': False, 'error': 'Missing qu_id'})
            if not annotation_ids:
                return JsonResponse({'success': False, 'error': 'No annotations selected'})
            # Limit deletion to this QU's annotations
            qs = UnifiedAnnotation.objects.filter(source_type='qu', source_id=qu_id, id__in=annotation_ids)
            deleted_count = qs.count()
            qs.delete()
            return JsonResponse({'success': True, 'message': f'{deleted_count} annotation(s) removed'})
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    def remove_qu_annotation(self, request):
        """Remove an annotation from a QU record (UnifiedAnnotation)"""
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                qu_id = data.get('qu_id')
                annotation_type = data.get('annotation_type')
                target_id = data.get('target_id')
                
                if not qu_id or not annotation_type or not target_id:
                    return JsonResponse({'success': False, 'error': 'Missing parameters'})
                
                # Get the QU record
                try:
                    qu = QU.objects.get(id=qu_id)
                except QU.DoesNotExist:
                    return JsonResponse({'success': False, 'error': 'QU record not found'})
                
                # Find and delete the annotation from UnifiedAnnotation
                if annotation_type == 'tag':
                    try:
                        # Accept either numeric id or code for Tag
                        try:
                            tag = Tag.objects.get(id=int(target_id))
                        except (ValueError, TypeError, Tag.DoesNotExist):
                            tag = Tag.objects.get(code=str(target_id))
                        annotations = UnifiedAnnotation.objects.filter(
                            source_type='qu', source_id=qu.id,
                            target_type='tag', target_id=tag.id
                        )
                    except Tag.DoesNotExist:
                        return JsonResponse({'success': False, 'error': 'Tag not found'})

                elif annotation_type == 'ps':
                    try:
                        ps_record = PS.objects.get(id=target_id)
                        annotations = UnifiedAnnotation.objects.filter(
                            source_type='qu', source_id=qu.id,
                            target_type='ps', target_id=ps_record.id
                        )
                    except PS.DoesNotExist:
                        return JsonResponse({'success': False, 'error': 'PS record not found'})
                
                else:
                    return JsonResponse({'success': False, 'error': 'Invalid annotation type'})
                
                if annotations.exists():
                    annotations.delete()
                    return JsonResponse({
                        'success': True, 
                        'message': f'Annotation removed successfully'
                    })
                else:
                    return JsonResponse({'success': False, 'error': 'Annotation not found'})
                
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'})