from django.contrib import admin
from django.utils.html import format_html, mark_safe
from django.urls import reverse
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect, render
from django.http import HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from django.urls import path
from django import forms
from core.models import PS2
from ..base import AdminDynPaginationMixin
import re
import logging

logger = logging.getLogger(__name__)


class PS2Admin(AdminDynPaginationMixin, admin.ModelAdmin):
    list_display = ('name', 'editions_preview', 'commentaries_preview')
    list_filter = ('name',)
    search_fields = ('name', 'editions', 'commentaries', 'translations')
    list_per_page = 25
    ordering = ('name',)
    
    # Use custom change list template
    change_list_template = 'admin/core/ps2/change_list.html'
    
    class Media:
        css = {
            'all': ('admin/css/ps2_admin.css', 'admin/css/ps_toggle.css', 'admin/css/hyperlink_widget.css', 'admin/css/hyperlink_preview.css',)
        }
        js = ('admin/js/ps2_hover_preview.js', 'admin/js/ps_toggle.js', 'admin/js/hyperlink_widget.js', 'admin/js/hyperlink_preview.js',)

    def get_form(self, request, obj=None, **kwargs):
        from core.widgets import HyperlinkTextareaWidget
        from django import forms
        
        # Create a custom form class with hyperlink widgets
        class PS2FormWithHyperlinks(forms.ModelForm):
            class Meta:
                model = PS2
                fields = '__all__'
                widgets = {
                    'editions': forms.Textarea(attrs={'rows': 10}),
                    'commentaries': HyperlinkTextareaWidget(attrs={'rows': 10}, model_name='PS2'),
                    'translations': forms.Textarea(attrs={'rows': 10}),
                }
        
        return PS2FormWithHyperlinks

    def editions_preview(self, obj):
        """Display editions with toggle functionality"""
        text = obj.editions if obj.editions else ''
        if not text:
            return '-'
        return mark_safe(self._render_toggle_column(text, obj.id, 'editions', always_untoggled=False))
    editions_preview.short_description = 'Editions'

    def commentaries_preview(self, obj):
        """Display commentaries with toggle functionality"""
        text = obj.commentaries if obj.commentaries else ''
        if not text:
            return '-'
        return mark_safe(self._render_toggle_column(text, obj.id, 'commentaries', always_untoggled=False))
    commentaries_preview.short_description = 'Commentaries'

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
        """Parse hyperlinks in format [object=Table_objectid_instance]HYPERLINK[/object]"""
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
                            ph = Tag.objects.get(id=code)
                            if ph.name:
                                # Use RGB if available, otherwise use a default color
                                rgb_color = ph.rgb if ph.rgb else '#666666'
                                colors_for_hyperlink.append(rgb_color)
                                hyperlink_objects.append({
                                    'name': ph.name, 
                                    'rgb': rgb_color, 
                                    'url': url,
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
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
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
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
                                    'unique_id': unique_id,
                                    'table_name': table_name,
                                    'code': code,
                                    'instance': instance
                                })
                        except QU.DoesNotExist:
                            pass
            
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

    def _render_toggle_column(self, text, obj_id, col_name, always_untoggled=True):
        import re
        
        if not text:
            return '-'
        
        # Parse hyperlinks in the text
        text_with_links, object_names = self._parse_hyperlinks(text, 'ps2')
        
        # Add inline-hyperlink class to content-hyperlink spans for hover functionality
        text_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', text_with_links)
        
        # Add object-id attributes to spans for matching
        for obj in object_names:
            if obj.get('code'):
                # Find spans that contain this object and add the data attribute
                pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                def replace_with_code(match):
                    span_content = match.group(1)
                    if span_content == obj['snippet']:
                        return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj["code"]}">{span_content}</span>'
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
            item_content_with_links, item_object_names = self._parse_hyperlinks(item_content, 'ps2')
            # Add inline-hyperlink class to content-hyperlink spans for hover functionality
            item_content_with_links = re.sub(r'<span class="content-hyperlink"', '<span class="content-hyperlink inline-hyperlink"', item_content_with_links)
            
            # Add object-id attributes to spans for matching
            for obj in item_object_names:
                if obj.get('code'):
                    # Find spans that contain this object and add the data attribute
                    pattern = rf'<span class="content-hyperlink inline-hyperlink"[^>]*>([^<]*)</span>'
                    def replace_with_code(match):
                        span_content = match.group(1)
                        if span_content == obj['snippet']:
                            return f'<span class="content-hyperlink inline-hyperlink" data-code="{obj["code"]}">{span_content}</span>'
                        return match.group(0)
                    item_content_with_links = re.sub(pattern, replace_with_code, item_content_with_links)
            
            # Clean the content while preserving line breaks
            item_content_with_links = item_content_with_links.strip()  # Remove leading/trailing whitespace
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

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('get-ps2-details/', self.admin_site.admin_view(self.get_ps2_details), name='core_ps2_get_details'),
            path('get-toggle-content/', self.admin_site.admin_view(self.get_toggle_content), name='core_ps2_get_toggle_content'),
        ]
        return custom_urls + urls

    def get_ps2_details(self, request):
        """Get PS2 details for hover preview"""
        from django.http import JsonResponse
        import logging
        
        logger = logging.getLogger(__name__)
        
        try:
            ps_name = request.GET.get('name')
            if not ps_name:
                return JsonResponse({'success': False, 'error': 'Name parameter required'})
            
            try:
                ps2_obj = PS2.objects.get(name=ps_name)
            except PS2.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'PS2 record not found'})
            
            # Process editions, translations and commentaries with toggle headers
            # Access TextField data directly
            editions_text = ps2_obj.editions if ps2_obj.editions else ''
            translations_text = ps2_obj.translations if ps2_obj.translations else ''
            commentaries_text = ps2_obj.commentaries if ps2_obj.commentaries else ''
            
            editions_data = self._process_toggle_data(editions_text, 'editions')
            translations_data = self._process_toggle_data(translations_text, 'translations')
            commentaries_data = self._process_toggle_data(commentaries_text, 'commentaries')
            
            return JsonResponse({
                'success': True,
                'name': ps2_obj.name,
                'editions': editions_data,
                'translations': translations_data,
                'commentaries': commentaries_data
            })
            
        except Exception as e:
            logger.error(f"Error getting PS2 details: {str(e)}")
            return JsonResponse({'success': False, 'error': str(e)})

    def get_toggle_content(self, request):
        """Get specific toggle content for PS2"""
        from django.http import JsonResponse
        import logging
        
        logger = logging.getLogger(__name__)
        
        try:
            ps_name = request.GET.get('name')
            section = request.GET.get('section')  # 'editions' or 'commentaries' or 'translations'
            index = request.GET.get('index')
            
            if not ps_name or not section or index is None:
                return JsonResponse({'success': False, 'error': 'Name, section, and index parameters required'})
            
            try:
                ps2_obj = PS2.objects.get(name=ps_name)
            except PS2.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'PS2 record not found'})
            
            # Get the text content for the specified section
            # Access TextField data directly
            if section == 'editions':
                text_content = ps2_obj.editions if ps2_obj.editions else ''
            elif section == 'commentaries':
                text_content = ps2_obj.commentaries if ps2_obj.commentaries else ''
            elif section == 'translations':
                text_content = ps2_obj.translations if ps2_obj.translations else ''
            else:
                return JsonResponse({'success': False, 'error': f'Invalid section: {section}'})
            
            if not text_content:
                return JsonResponse({'success': False, 'error': f'No {section} content available'})
            
            # Extract the specific toggle content
            toggle_content = self._extract_toggle_content(text_content, int(index))
            
            return JsonResponse({
                'success': True,
                'content': toggle_content
            })
            
        except Exception as e:
            logger.error(f"Error getting toggle content: {str(e)}")
            return JsonResponse({'success': False, 'error': str(e)})

    def _extract_toggle_content(self, text, index):
        """Extract the content for a specific toggle index"""
        if not text:
            return ''
        
        import re
        
        # Use regex to find all #Header: patterns in the text
        pattern = r'#([^:]+):(.*?)(?=#|$)'
        matches = re.findall(pattern, text, re.DOTALL)
        
        if index < len(matches):
            header, content = matches[index]
            return content.strip()
        
        # If no matches found with regex, try the old method as fallback
        sections = self._split_sections(text)
        toggle_sections = [s for s in sections if s.startswith('#') and ':' in s]
        
        if index < len(toggle_sections):
            section = toggle_sections[index]
            colon_pos = section.find(':')
            content = section[colon_pos+1:].strip()
            return content
        
        return ''

    def _process_toggle_data(self, text, field_name):
        """Process text to extract toggle headers for preview"""
        if not text:
            return {'headers': [], 'content': ''}
        
        import re
        
        # Check if the text contains any #Header: format
        has_toggle_format = '#' in text and ':' in text
        
        if not has_toggle_format:
            # No toggle format - return as plain content
            return {'headers': [], 'content': text[:200] + '...' if len(text) > 200 else text}
        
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
        
        # Extract headers for preview
        headers = [item[0] for item in items]
        
        # Get first content for preview
        preview_content = items[0][1][:200] + '...' if items and len(items[0][1]) > 200 else (items[0][1] if items else '')
        
        return {
            'headers': headers,
            'content': preview_content
        }
