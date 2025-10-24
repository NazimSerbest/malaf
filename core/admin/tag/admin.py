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
from core.models import Tag, PS, QU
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

class TagAdmin(AdminDynPaginationMixin, admin.ModelAdmin):
    list_display = ('name_hyperlink', 'fileable_under_display', 'rgb_display', 'url', 'change_button')  # Include URL column
    list_filter = ('fileable_under', 'rgb')
    search_fields = ('name', 'fileable_under', 'rgb')
    ordering = ('name',)  # Default ordering
    list_select_related = ()  # No foreign keys to select_related in Tag model
    show_full_result_count = False  # Disable expensive count queries
    list_per_page = 50
    
    # Permission methods - allow all staff members to access tags
    def has_view_permission(self, request, obj=None):
        return request.user.is_staff
    
    def has_add_permission(self, request):
        return request.user.is_staff
    
    def has_change_permission(self, request, obj=None):
        return request.user.is_staff
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_staff
    
    # Performance optimizations
    def get_queryset(self, request):
        """Optimize queryset for better performance"""
        return super().get_queryset(request).only(
            'id', 'name', 'fileable_under', 'rgb', 'url'
        )
    

    
    # Removed custom get_paginator method to let Django handle _list_per_page natively
    actions = ['export_selected_to_csv', 'export_selected_columns_to_csv', 'bulk_export_selected']
    actions_on_top = True
    list_editable = ()
    list_display_links = ()  # Remove name from display links
    
    def get_object(self, request, obj_id, from_field=None):
        """Override to handle code-based lookups"""
        try:
            # First try to get by code field
            return self.model.objects.get(pk=obj_id)
        except self.model.DoesNotExist:
            # If that fails, try the default primary key lookup
            return super().get_object(request, code, from_field)
    

    
    class Media:
        css = {
            'all': ('admin/css/custom_admin.css', 'admin/css/hyperlink_widget.css', 'admin/css/fileable_under_widget.css', 'admin/css/rgb_dropdown.css', 'admin/css/inline_editing.css', 'admin/css/tag_columns.css',)
        }
        js = ('admin/js/hyperlink_widget.js', 'admin/js/fileable_under_widget.js', 'admin/js/tag_links.js', 'admin/js/tag_autofill.js', 'admin/js/wikidata_suggestions.js',)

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
                # Redirect to the next object's change form using primary key (id)
                return redirect(reverse('admin:core_tag_change', args=[next_obj.id]))
            except (ValueError, IndexError):
                # If there's no next object, redirect to the changelist
                return redirect(reverse('admin:core_tag_changelist'))
        
        return super().response_change(request, obj)
    
    # Removed custom get_list_display method to let Django handle list_display natively
    
    def get_form(self, request, obj=None, **kwargs):
        from core.widgets import HyperlinkTextareaWidget, FileableUnderWidget, RGBDropdownWidget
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
                    self.fields['rgb'].widget.code = self.instance.id
                else:
                    self.fields['rgb'].widget.code = 'new'  # legacy attr; not used for id
        
        return TagFormWithHyperlinks
    
    def save_model(self, request, obj, form, change):
        """Persist tag, then synchronize UnifiedAnnotations from fileable_under text."""
        super().save_model(request, obj, form, change)
        try:
            # Parse comma-separated tag names from fileable_under
            text = obj.fileable_under or ''
            desired_spans = []  # List of tuples (start, end, target_tag)
            if text:
                import re
                from core.models import Tag as TagModel, UnifiedAnnotation
                # Match segments between commas, capture positions
                for m in re.finditer(r'([^,]+)', text):
                    raw_segment = m.group(1)
                    stripped = raw_segment.strip()
                    if not stripped:
                        continue
                    # Compute precise offsets for the stripped token
                    leading = len(raw_segment) - len(raw_segment.lstrip())
                    start = m.start(1) + leading
                    end = start + len(stripped)
                    try:
                        target = TagModel.objects.get(name=stripped)
                        desired_spans.append((start, end, stripped, target))
                    except TagModel.DoesNotExist:
                        # Skip names that do not correspond to a Tag row
                        continue

                # Replace existing tag->tag annotations for this source with desired set
                from core.models import UnifiedAnnotation
                UnifiedAnnotation.objects.filter(
                    source_type='tag',
                    source_id=obj.id,
                    target_type='tag',
                ).delete()

                # Create new annotations, avoid duplicates by (start,end,target_id)
                created = []
                for start, end, snippet, target in desired_spans:
                    UnifiedAnnotation.objects.create(
                        source_type='tag',
                        source_id=obj.id,
                        source_name=obj.name,
                        target_type='tag',
                        target_id=target.id,
                        target_name=target.name,
                        start_offset=start,
                        end_offset=end,
                        snippet=snippet,
                        created_by=request.user,
                        updated_by=request.user,
                    )
        except Exception:
            # Do not break admin save if annotation sync fails
            pass


    
    def fileable_under_display(self, obj):
        """Display fileable_under as colored hyperlinks with add and remove buttons using new annotation system"""
        from django.utils.html import mark_safe, format_html
        from django.urls import reverse
        from core.models import Tag, UnifiedAnnotation
        
        # Get annotations for this tag from UnifiedAnnotation (tag -> tag relationships)
        # Limit to first 10 annotations to improve performance
        annotations = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=obj.id,
            target_type='tag'
        ).order_by('start_offset')[:10]
        
        # Build the display with colored links
        links = []
        for annotation in annotations:
            try:
                # Use the target_name directly instead of making another query
                if annotation.target_name:
                    # Get the target tag directly by ID to avoid additional queries
                    try:
                        referenced_tag = Tag.objects.get(id=annotation.target_id)
                        color = referenced_tag.rgb if referenced_tag.rgb else '#666666'
                        url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={referenced_tag.id}'
                        link_html = f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold;">{referenced_tag.name}</a>'
                        links.append(link_html)
                    except Tag.DoesNotExist:
                        links.append(f'<span style="color: #999;">{annotation.snippet}</span>')
                else:
                    links.append(f'<span style="color: #999;">{annotation.snippet}</span>')
            except Exception:
                # If any error occurs, show the snippet as plain text
                links.append(f'<span style="color: #999;">{annotation.snippet}</span>')
        
        # Join all links and add both buttons
        links_html = ' '.join(links) if links else '<span>-</span>'
        
        # Add a count indicator if there are more than 10 annotations
        total_count = UnifiedAnnotation.objects.filter(
            source_type='tag',
            source_id=obj.id,
            target_type='tag'
        ).count()
        
        if total_count > 10:
            links_html += f' <span style="color: #666; font-size: 11px;">(+{total_count - 10} more)</span>'
        
        # Create a single-row layout with only hyperlinks
        result = f'''
            <div class="field-fileable_under_display">
                <div class="hyperlinks-row" style="display: flex; align-items: center; gap: 8px; padding: 5px; background: transparent; border-radius: 3px;">
                    {links_html}
                    <button type="button" onclick="addTagAnnotation(\'{obj.id}\')" style="width: 18px; height: 18px; background: #007cba; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">+</button>
                    <button type="button" onclick="removeTagAnnotation(\'{obj.id}\')" style="width: 18px; height: 18px; background: #dc3545; color: white; border: none; border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1; display: flex; align-items: center; justify-content: center; font-weight: bold;">-</button>
                </div>
            </div>
        '''
        
        return mark_safe(result)
    
    fileable_under_display.short_description = 'Fileable Under'
    fileable_under_display.allow_tags = True
    fileable_under_display.admin_order_field = 'fileable_under'

    def get_changelist_form(self, request, **kwargs):
        """Custom form for changelist inline editing"""
        from django import forms
        from core.widgets import RGBDropdownWidget
        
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
            path('add_annotation/', self.add_annotation, name='add_annotation'),
            path('remove_annotation/', self.remove_annotation, name='remove_annotation'),
            path('wikidata_suggestions/', self.wikidata_suggestions, name='wikidata_suggestions'),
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
        
        tags = Tag.objects.all().values('id', 'name', 'rgb')[:1000]  # Include rgb field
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
                    while Tag.objects.filter(id=-1).exists():
                        counter += 1
                        code = f'{counter:02d}{name}'  # 01X, 02X, 03X, etc.
                        logger.info(f"Code {base_code} exists, trying {code}")
                    
                    logger.info(f"Final generated code for '{name}': {code}")
                
                # Final check if the code already exists (double-check)
                if Tag.objects.filter(id=-1).exists():
                    logger.error(f"Code '{code}' still exists after generation, this should not happen!")
                    return JsonResponse({
                        'success': False, 
                        'error': f'Tag with code "{code}" already exists. Please try again or provide a different code.'
                    })
                
                # Create the new Tag with transaction
                from django.db import transaction
                with transaction.atomic():
                    # Double-check the code is still available within the transaction
                    if Tag.objects.filter(id=-1).exists():
                        logger.error(f"Code '{code}' exists within transaction, this indicates a race condition!")
                        return JsonResponse({
                            'success': False, 
                            'error': f'Tag with code "{code}" already exists. Please try again.'
                        })
                    
                    new_tag = Tag.objects.create(
                        name=name,
                        rgb=rgb
                    )
                    logger.info(f"Successfully created tag '{name}' with code '{code}'")
                
                response_data = {
                    'success': True,
                    'tag_id': new_tag.id,
                    'tag': {
                        'id': new_tag.id,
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
                <div onclick="event.preventDefault(); event.stopPropagation(); selectColor('{obj.id}', '{color}')" 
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
            <div data-tag-id="{obj.id}" style="display: flex; align-items: center; gap: 8px; width: 100%; position: relative;">
                <div class="rgb-color-square-clickable" 
                     onclick="event.preventDefault(); event.stopPropagation(); toggleColorDropdown('{obj.id}')" 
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
                <div id="color-dropdown-{obj.id}" 
                     style="display: none; position: absolute; top: 100%; left: 50%; transform: translateX(-50%); background: white; border: 1px solid #ccc; border-radius: 4px; z-index: 1000; box-shadow: 0 2px 8px rgba(0,0,0,0.2); min-width: 140px; max-height: 300px; overflow-y: auto;"
                     onmousedown="event.preventDefault(); event.stopPropagation();">
                    {dropdown_options}
                </div>
            </div>
        '''
        
        return mark_safe(html_content)
    rgb_display.short_description = 'Color'
    rgb_display.admin_order_field = 'rgb'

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
            writer.writerow(['code', 'name', 'fileable_under', 'rgb', 'url'])
            for obj in queryset:
                writer.writerow([obj.id, obj.name, obj.fileable_under or '', obj.rgb or '', obj.url or ''])
        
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
                writer.writerow([obj.id, obj.name, obj.fileable_under or '', obj.rgb or '', obj.url or ''])
        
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
        """Display name as a link to search-by-hyperlink page with RGB color"""
        from django.utils.html import mark_safe
        from django.urls import reverse
        
        # Create URL for search-by-hyperlink
        search_url = reverse('admin:core_ps_search_by_hyperlink') + f'?table=Tag&code={obj.id}'
        
        # Use the tag's RGB color
        color = obj.rgb if obj.rgb else '#666666'
        
        # Return the name as a clickable link with RGB color
        return mark_safe(f'<a href="{search_url}" style="text-decoration: none; color: {color}; font-weight: bold;">{obj.name}</a>')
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
        """Parse hyperlinks in format [object=Table_objectid_instance]HYPERLINK[/object] or [object=Table_objectid_instance|Table_objectid_instance]HYPERLINK[/object]"""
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

    # Remove custom changelist_view to let Django handle e=1 parameter natively

    def add_annotation(self, request):
        """Add a new annotation to a tag's fileable_under field"""
        if request.method == 'POST':
            try:
                import json
                data = json.loads(request.body)
                source_tag_id = data.get('source_tag_id')
                target_tag_id = data.get('target_tag_id')
                
                if not source_tag_id or not target_tag_id:
                    return JsonResponse({'success': False, 'error': 'Missing source or target tag ID'})
                
                # Get the source and target tags
                source_tag = Tag.objects.get(id=source_tag_id)
                target_tag = Tag.objects.get(id=target_tag_id)
                
                # Check if annotation already exists
                from core.models import UnifiedAnnotation
                existing_annotation = UnifiedAnnotation.objects.filter(
                    source_type='tag',
                    source_id=source_tag.id,
                    target_type='tag',
                    target_id=target_tag.id
                ).first()
                
                if existing_annotation:
                    return JsonResponse({'success': False, 'error': 'Annotation already exists'})
                
                # Create a new UnifiedAnnotation for tag -> tag relation
                from core.models import UnifiedAnnotation
                annotation = UnifiedAnnotation.objects.create(
                    source_type='tag',
                    source_id=source_tag.id,
                    source_name=source_tag.name,
                    target_type='tag',
                    target_id=target_tag.id,
                    target_name=target_tag.name,
                    start_offset=0,
                    end_offset=max(1, len(target_tag.name)),
                    snippet=target_tag.name,
                    created_by=request.user,
                    updated_by=request.user
                )
                
                return JsonResponse({
                    'success': True, 
                    'message': f'Annotation created: {source_tag.name} -> {target_tag.name}'
                })
                
            except Tag.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Tag not found'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Invalid request method'})

    def remove_annotation(self, request):
        """Remove an annotation from a tag's fileable_under field"""
        if request.method == 'POST':
            try:
                import json
                data = json.loads(request.body)
                source_tag_id = data.get('source_tag_id')
                target_tag_id = data.get('target_tag_id')
                
                if not source_tag_id or not target_tag_id:
                    return JsonResponse({'success': False, 'error': 'Missing source or target tag ID'})
                
                # Get the source and target tags
                source_tag = Tag.objects.get(id=source_tag_id)
                target_tag = Tag.objects.get(id=target_tag_id)
                
                # Find and delete the annotation
                from core.models import UnifiedAnnotation
                annotations = UnifiedAnnotation.objects.filter(
                    source_type='tag',
                    source_id=source_tag.id,
                    target_type='tag',
                    target_id=target_tag.id
                )
                
                if annotations.exists():
                    annotations.delete()
                    return JsonResponse({
                        'success': True, 
                        'message': f'Annotation removed: {source_tag.name} -> {target_tag.name}'
                    })
                else:
                    return JsonResponse({'success': False, 'error': 'Annotation not found'})
                
            except Tag.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'Tag not found'})
            except Exception as e:
                return JsonResponse({'success': False, 'error': str(e)})
        
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    def wikidata_suggestions(self, request):
        """Get Wikidata suggestions for a tag name"""
        if request.method == 'GET':
            try:
                import requests
                import re
                
                tag_name = request.GET.get('name', '').strip()
                if not tag_name:
                    return JsonResponse({'suggestions': []})
                
                # Clean the tag name
                clean_name = self.clean_tag_name_for_wikidata(tag_name)
                
                # Search Wikidata
                search_url = "https://www.wikidata.org/w/api.php"
                params = {
                    'action': 'wbsearchentities',
                    'format': 'json',
                    'language': 'en',
                    'search': clean_name,
                    'limit': 3
                }
                headers = {
                    'User-Agent': 'MalafBot/1.0 (https://example.com/contact)'
                }
                
                response = requests.get(search_url, params=params, headers=headers, timeout=10)
                response.raise_for_status()
                
                data = response.json()
                suggestions = []
                
                if 'search' in data and data['search']:
                    for item in data['search']:
                        suggestions.append({
                            'q_id': item['id'],
                            'label': item.get('label', ''),
                            'description': item.get('description', ''),
                            'url': f"https://www.wikidata.org/wiki/{item['id']}"
                        })
                
                return JsonResponse({'suggestions': suggestions})
                
            except Exception as e:
                return JsonResponse({'error': str(e), 'suggestions': []})
        
        return JsonResponse({'error': 'Invalid request method', 'suggestions': []})
    
    def clean_tag_name_for_wikidata(self, name):
        """Clean tag name for better Wikidata matching"""
        # Remove common prefixes/suffixes that might interfere
        clean = name.strip()
        
        # Remove parenthetical information
        clean = re.sub(r'\s*\([^)]*\)', '', clean)
        
        # Remove trailing punctuation
        clean = re.sub(r'[.,;:!?]+$', '', clean)
        
        # Handle common abbreviations
        replacements = {
            'St.': 'Saint',
            'St ': 'Saint ',
            'Mt.': 'Mount',
            'Mt ': 'Mount ',
        }
        
        for abbrev, full in replacements.items():
            clean = clean.replace(abbrev, full)
        
        return clean.strip()

        # Handle common abbreviations
        replacements = {
            'St.': 'Saint',
            'St ': 'Saint ',
            'Mt.': 'Mount',
            'Mt ': 'Mount ',
        }
        
        for abbrev, full in replacements.items():
            clean = clean.replace(abbrev, full)
        
        return clean.strip()

        # Handle common abbreviations
        replacements = {
            'St.': 'Saint',
            'St ': 'Saint ',
            'Mt.': 'Mount',
            'Mt ': 'Mount ',
        }
        
        for abbrev, full in replacements.items():
            clean = clean.replace(abbrev, full)
        
        return clean.strip()
