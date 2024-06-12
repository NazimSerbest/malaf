import re
from django.shortcuts import render
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.html import escape
from core.services.hyperlink_service import HyperlinkService
from core.models import PS, QU


@staff_member_required
def hyperlink_options_view(request):
    """Hyperlink options and search view"""
    hyperlink_service = HyperlinkService()
    
    # Get hyperlink statistics
    stats_result = hyperlink_service.get_hyperlink_statistics()
    
    if stats_result['success']:
        context = {
            'statistics': stats_result['statistics'],
            'title': 'Hyperlink Options'
        }
    else:
        messages.error(request, stats_result['error'])
        context = {
            'statistics': {},
            'title': 'Hyperlink Options'
        }
    
    return render(request, 'admin/hyperlink_options.html', context)


@staff_member_required
def detect_broken_hyperlinks_view(request):
    """Detect broken hyperlinks in the database"""
    hyperlink_service = HyperlinkService()
    
    # Auto-run detection on both GET and POST requests
    model_name = request.POST.get('model_name') if request.method == 'POST' else None
    check_urls = request.POST.get('check_urls') == 'on' if request.method == 'POST' else True
    
    result = hyperlink_service.detect_broken_hyperlinks(
        model_name=model_name,
        check_urls=check_urls
    )
    
    if result['success']:
        # Add content_text content to broken_links for inline editing
        broken_links = result['broken_links']
        for link in broken_links:
            if link['model'] == 'PS':
                try:
                    ps_record = PS.objects.get(id=link['record_id'])
                    link['content_text'] = ps_record.content_text
                    # Convert content_text to HTML for display
                    link['processed_html'] = convert_content_text_to_html(ps_record.content_text)
                except PS.DoesNotExist:
                    link['content_text'] = ''
                    link['processed_html'] = ''
            elif link['model'] == 'QU':
                try:
                    qu_record = QU.objects.get(id=link['record_id'])
                    link['content_text'] = getattr(qu_record, link['field'], '')
                    link['processed_html'] = convert_content_text_to_html(link['content_text'])
                except QU.DoesNotExist:
                    link['content_text'] = ''
                    link['processed_html'] = ''
        
        # Add content_text content to overlapping_tags for inline editing
        overlapping_tags = result.get('overlapping_tags', [])
        for tag in overlapping_tags:
            if tag['model'] == 'PS':
                try:
                    ps_record = PS.objects.get(id=tag['record_id'])
                    tag['content_text'] = ps_record.content_text
                    tag['processed_html'] = convert_content_text_to_html(ps_record.content_text)
                except PS.DoesNotExist:
                    tag['content_text'] = ''
                    tag['processed_html'] = ''
            elif tag['model'] == 'QU':
                try:
                    qu_record = QU.objects.get(id=tag['record_id'])
                    tag['content_text'] = getattr(qu_record, tag['field'], '')
                    tag['processed_html'] = convert_content_text_to_html(tag['content_text'])
                except QU.DoesNotExist:
                    tag['content_text'] = ''
                    tag['processed_html'] = ''
        
        context = {
            'broken_links': broken_links,
            'overlapping_tags': overlapping_tags,
            'total_broken': result['total_broken'],
            'total_overlapping': result.get('total_overlapping', 0),
            'model_name': model_name,
            'check_urls': check_urls,
            'title': 'Detect Broken Hyperlinks'
        }
    else:
        messages.error(request, result['error'])
        context = {
            'broken_links': [],
            'overlapping_tags': [],
            'total_broken': 0,
            'total_overlapping': 0,
            'title': 'Detect Broken Hyperlinks'
        }
    
    return render(request, 'admin/detect_broken_hyperlinks.html', context)


def convert_content_text_to_html(content_text: str) -> str:
    """Convert content_text to HTML for display with proper hyperlink formatting"""
    if not content_text:
        return ''
    
    from core.models import Tag, PS, QU
    from django.urls import reverse
    
    def replace_hyperlink(match):
        object_specs = match.group(1)
        hyperlink_text = match.group(2)
        object_list = [obj.strip() for obj in object_specs.split('|')]
        
        # Collect colors for this hyperlink
        colors_for_hyperlink = []
        
        for obj_spec in object_list:
            obj_parts = obj_spec.split('_')
            if len(obj_parts) >= 3:
                table_name = obj_parts[0]
                code = obj_parts[1]
                instance = obj_parts[2]
                
                # Use the new search_by_hyperlink URL for all tables
                url = reverse('admin:core_ps_search_by_hyperlink') + f'?table={table_name}&code={code}'
                
                if table_name.lower() == 'tag':
                    try:
                        ph = Tag.objects.get(id=code)
                        if ph.name:
                            # Use RGB if available, otherwise use a default color
                            rgb_color = ph.rgb if ph.rgb else '#666666'
                            colors_for_hyperlink.append(rgb_color)
                    except Tag.DoesNotExist:
                        pass
                elif table_name.lower() == 'ps':
                    try:
                        ps = PS.objects.get(id=code)
                        if ps.name:
                            colors_for_hyperlink.append('#666666')  # Grey for PS
                    except PS.DoesNotExist:
                        pass
                elif table_name.lower() == 'qu':
                    try:
                        qu = QU.objects.get(id=code)
                        if qu.name:
                            colors_for_hyperlink.append('#666666')  # Grey for QU
                    except QU.DoesNotExist:
                        pass
        
        # Create colored span for the hyperlink text
        if colors_for_hyperlink:
            # Mix colors if multiple (simple average for now)
            if len(colors_for_hyperlink) == 1:
                mixed_color = colors_for_hyperlink[0]
            else:
                # Simple color mixing - average the RGB values
                mixed_color = '#666666'  # Default for multiple colors
        else:
            mixed_color = '#666666'  # Default grey color
        
        # Create a unique identifier based on the hyperlink text
        unique_id = f"hl_{hash(hyperlink_text) % 1000000}"
        colored_span = f'<span class="content-hyperlink" data-hyperlink-id="{unique_id}" style="color: {mixed_color}; font-weight: bold;">{escape(hyperlink_text)}</span>'
        
        return colored_span
    
    # Convert [object=Table_code_instance]text[/object] to colored spans
    pattern = r'\[object=([^\]]+)\](.*?)\[/object\]'
    html = re.sub(pattern, replace_hyperlink, content_text)
    
    return html


@staff_member_required
def fix_hyperlinks_view(request):
    """Fix hyperlinks by replacing old code with new code"""
    hyperlink_service = HyperlinkService()
    
    if request.method == 'POST':
        old_code = request.POST.get('old_code')
        new_code = request.POST.get('new_code')
        
        if not old_code or not new_code:
            messages.error(request, 'Both old and new codes are required')
            return JsonResponse({'success': False, 'error': 'Missing codes'})
        
        result = hyperlink_service.fix_hyperlinks(old_code, new_code)
        
        if result['success']:
            messages.success(request, 
                f"Hyperlinks fixed: {result['total_updated']} records updated")
            return JsonResponse({
                'success': True,
                'updated_counts': result['updated_counts'],
                'total_updated': result['total_updated']
            })
        else:
            messages.error(request, result['error'])
            return JsonResponse({'success': False, 'error': result['error']})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})


@staff_member_required
def validate_url_view(request):
    """Validate a single URL"""
    hyperlink_service = HyperlinkService()
    
    if request.method == 'POST':
        url = request.POST.get('url')
        
        if not url:
            return JsonResponse({'success': False, 'error': 'URL is required'})
        
        result = hyperlink_service.validate_url(url)
        
        return JsonResponse({
            'success': True,
            'validation': result
        })
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})


@staff_member_required
def extract_hyperlinks_view(request):
    """Extract hyperlinks from text"""
    hyperlink_service = HyperlinkService()
    
    if request.method == 'POST':
        text = request.POST.get('text', '')
        
        hyperlinks = hyperlink_service.extract_hyperlinks_from_text(text)
        
        return JsonResponse({
            'success': True,
            'hyperlinks': hyperlinks,
            'count': len(hyperlinks)
        })
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})


@staff_member_required
def fix_z_index_view(request):
    """Fix inconsistent z-index ordering in tags"""
    hyperlink_service = HyperlinkService()
    
    if request.method == 'POST':
        model_name = request.POST.get('model_name')  # 'ps', 'qu', or None for both
        
        result = hyperlink_service.fix_inconsistent_z_index(model_name)
        
        if result['success']:
            messages.success(request, 
                f"Z-index ordering fixed: {result['total_fixed']} records updated")
            return JsonResponse({
                'success': True,
                'fixed_counts': result['fixed_counts'],
                'total_fixed': result['total_fixed']
            })
        else:
            messages.error(request, result['error'])
            return JsonResponse({'success': False, 'error': result['error']})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})
