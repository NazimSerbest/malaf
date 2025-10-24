from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import csv
import os
import tempfile
import subprocess
from django.conf import settings
from .models import PS, Tag, QU
import json

# Create your views here.

def home(request):
    """Home page view with project information and data statistics"""
    from core.services.stats_service import StatsService
    
    # Get the new stats
    stats = StatsService.get_homepage_stats()
    
    context = {
        'unique_authors_by_language': stats.get('unique_authors_by_language', {}),
        'disambiguated_annotations': stats.get('disambiguated_annotations', 0),
        'ambiguous_annotations': stats.get('ambiguous_annotations', 0),
        'total_annotations': stats.get('total_annotations', 0),
        'greek_authors': stats.get('unique_authors_by_language', {}).get('Greek', 0),
        'latin_authors': stats.get('unique_authors_by_language', {}).get('Latin', 0),
    }
    return render(request, 'core/home.html', context)

@login_required
def dashboard(request):
    """Dashboard view for authenticated users"""
    context = {
        'ps_list': PS.objects.all()[:5],  # Show first 5 PS records
        'tag_list': Tag.objects.all()[:5],  # Show first 5 Tag records
        'qu_list': QU.objects.all()[:5],  # Show first 5 QU records
    }
    return render(request, 'core/dashboard.html', context)

@staff_member_required
def export_csv(request):
    """Export all data to CSV files"""
    try:
        # Run the export command
        result = subprocess.run([
            'python', 'manage.py', 'export_csv'
        ], capture_output=True, text=True, cwd=settings.BASE_DIR)
        
        if result.returncode == 0:
            messages.success(request, 'Data exported successfully to data/ directory')
        else:
            messages.error(request, f'Export failed: {result.stderr}')
            
    except Exception as e:
        messages.error(request, f'Export failed: {str(e)}')
    
    return redirect('admin:core_ps_changelist')

@staff_member_required
def import_csv(request):
    """Import data from CSV files"""
    if request.method == 'POST':
        clear_existing = request.POST.get('clear_existing') == 'on'
        
        try:
            # Run the import command
            cmd = ['python3', 'manage.py', 'import_csv']
            if clear_existing:
                cmd.append('--clear-existing')
            
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=settings.BASE_DIR)
            
            if result.returncode == 0:
                messages.success(request, 'Data imported successfully from data/ directory')
            else:
                messages.error(request, f'Import failed: {result.stderr}')
                
        except Exception as e:
            messages.error(request, f'Import failed: {str(e)}')
    
    return redirect('admin:core_ps_changelist')

@staff_member_required
def download_csv(request, model_name):
    """Download CSV file for a specific model"""
    try:
        if model_name == 'ps':
            filename = 'data/PS.csv'
            model = PS
            fieldnames = ['id', 'name', 'content_text', 'editions', 'translations', 'commentaries']
        elif model_name == 'tag':
            filename = 'data/Tag.csv'
            model = Tag
            fieldnames = ['code', 'name', 'fileable_under', 'rgb', 'url']
        elif model_name == 'qu':
            filename = 'data/QU.csv'
            model = QU
            fieldnames = ['id', 'name', 'answer']
        else:
            messages.error(request, 'Invalid model name')
            return redirect('admin:core_ps_changelist')
        
        if not os.path.exists(filename):
            messages.error(request, f'CSV file {filename} not found')
            return redirect('admin:core_ps_changelist')
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{os.path.basename(filename)}"'
        
        with open(filename, 'r', encoding='utf-8') as csvfile:
            response.write(csvfile.read())
        
        return response
        
    except Exception as e:
        messages.error(request, f'Download failed: {str(e)}')
        return redirect('admin:core_ps_changelist')

@staff_member_required
@require_http_methods(["GET"])
def hyperlink_options_view(request):
    """AJAX view to get hyperlink options for a field"""
    # Check if this is an AJAX request
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    
    # If it's an AJAX request and user is not authenticated, return a proper error
    if is_ajax and not request.user.is_authenticated:
        return JsonResponse({
            'error': 'Authentication required',
            'options': []
        }, status=401)
    
    field_name = request.GET.get('field_name', '')
    selected_text = request.GET.get('selected_text', '')
    table_filter = request.GET.get('table_filter', '')  # New parameter for table filtering
    search_term = request.GET.get('search', '').strip()  # Search parameter
    
    options = []
    allow_new_creation = True
    
    # Determine which model this field belongs to
    if 'content_text' in field_name or 'editions' in field_name or 'translations' in field_name or 'commentaries' in field_name:
        # PS model fields - show all options
        if not table_filter or table_filter == 'PS':
            ps_objects = PS.objects.all()
            if search_term:
                ps_objects = ps_objects.filter(name__icontains=search_term)
            for ps in ps_objects:
                options.append({
                    'id': ps.id,
                    'name': ps.name,
                    'table_name': 'PS',
                    'instance': '1',
                    'rgb': 'grey'
                })
        
        if not table_filter or table_filter == 'Tag':
            tag_objects = Tag.objects.all()
            if search_term:
                tag_objects = tag_objects.filter(name__icontains=search_term)
            for tag in tag_objects:
                options.append({
                    'id': tag.code,
                    'name': tag.name,
                    'table_name': 'Tag',
                    'instance': '1',
                    'rgb': tag.rgb
                })
        
        if not table_filter or table_filter == 'QU':
            qu_objects = QU.objects.all()
            if search_term:
                qu_objects = qu_objects.filter(name__icontains=search_term)
            for qu in qu_objects:
                options.append({
                    'id': qu.id,
                    'name': qu.name,
                    'table_name': 'QU',
                    'instance': '1',
                    'rgb': 'grey'
                })
    
    elif 'name' in field_name and 'answer' not in field_name:
        # Tag name field
        if not table_filter or table_filter == 'Tag':
            tag_objects = Tag.objects.all()
            if search_term:
                tag_objects = tag_objects.filter(name__icontains=search_term)
            for tag in tag_objects:
                options.append({
                    'id': tag.code,
                    'name': tag.name,
                    'table_name': 'Tag',
                    'instance': '1',
                    'rgb': tag.rgb
                })
    
    elif 'answer' in field_name:
        # QU answer field
        if not table_filter or table_filter == 'PS':
            ps_objects = PS.objects.all()
            if search_term:
                ps_objects = ps_objects.filter(name__icontains=search_term)
            for ps in ps_objects:
                options.append({
                    'id': ps.id,
                    'name': ps.name,
                    'table_name': 'PS',
                    'instance': '1',
                    'rgb': 'grey'
                })
        
        if not table_filter or table_filter == 'Tag':
            tag_objects = Tag.objects.all()
            if search_term:
                tag_objects = tag_objects.filter(name__icontains=search_term)
            for tag in tag_objects:
                options.append({
                    'id': tag.code,
                    'name': tag.name,
                    'table_name': 'Tag',
                    'instance': '1',
                    'rgb': tag.rgb
                })
    
    else:
        # Fallback case: when no field_name is provided (e.g., for fileable under search)
        # Show all options based on table_filter
        if not table_filter or table_filter == 'PS':
            ps_objects = PS.objects.all()
            if search_term:
                ps_objects = ps_objects.filter(name__icontains=search_term)
            for ps in ps_objects:
                options.append({
                    'id': ps.id,
                    'name': ps.name,
                    'table_name': 'PS',
                    'instance': '1',
                    'rgb': 'grey'
                })
        
        if not table_filter or table_filter == 'Tag':
            tag_objects = Tag.objects.all()
            if search_term:
                tag_objects = tag_objects.filter(name__icontains=search_term)
            for tag in tag_objects:
                options.append({
                    'id': tag.code,
                    'name': tag.name,
                    'table_name': 'Tag',
                    'instance': '1',
                    'rgb': tag.rgb
                })
        
        if not table_filter or table_filter == 'QU':
            qu_objects = QU.objects.all()
            if search_term:
                qu_objects = qu_objects.filter(name__icontains=search_term)
            for qu in qu_objects:
                options.append({
                    'id': qu.id,
                    'name': qu.name,
                    'table_name': 'QU',
                    'instance': '1',
                    'rgb': 'grey'
                })
    
    # Check if this is a popup request or if we have a search term (for AJAX search)
    is_popup = request.GET.get('popup', 'false').lower() == 'true'
    has_search = bool(search_term)
    
    if is_popup:
        # Render popup template
        return render(request, 'admin/core/hyperlink_options_popup.html', {
            'options': options,
            'selected_text': selected_text,
            'field_name': field_name,
            'table_filter': table_filter,
            'allow_new_creation': allow_new_creation
        })
    elif has_search or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # Return JSON for AJAX requests (including search)
        return JsonResponse({
            'options': options,
            'allow_new_creation': allow_new_creation
        })
    else:
        # Return JSON for AJAX requests
        return JsonResponse({
            'options': options,
            'allow_new_creation': allow_new_creation
        })

@staff_member_required
@require_http_methods(["GET"])
def tag_options_view(request):
    """AJAX view to get tag options for fileable-under field"""
    tags = []
    tag_objects = Tag.objects.all()  # Get all tags
    for tag in tag_objects:
        tags.append({
            'code': tag.code,
            'name': tag.name,
            'rgb': tag.rgb
        })
    return JsonResponse({
        'tags': tags
    })


@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def create_record_view(request):
    """AJAX view to create a new record"""
    from django.db import transaction
    
    try:
        table_name = request.POST.get('table_name', '').lower()
        name = request.POST.get('name', '')
        field_name = request.POST.get('field_name', '')
        selected_text = request.POST.get('selected_text', '')
        
        if not table_name or not name:
            return JsonResponse({
                'success': False,
                'error': 'Table name and name are required'
            })
        
        if table_name == 'ps':
            # Create new PS with all fields
            ps = PS.objects.create(
                name=name,
                content_text=request.POST.get('content_text', ''),
                editions=request.POST.get('editions', ''),
                translations=request.POST.get('translations', ''),
                commentaries=request.POST.get('commentaries', '')
            )
            return JsonResponse({
                'success': True,
                'code': ps.id,
                'instance': '1',
                'name': ps.name
            })
        
        elif table_name == 'tag':
            # Generate code if not provided - use new format: '00' + tag name
            code = request.POST.get('code', '').strip()
            name = request.POST.get('name', '').strip()
            
            if not code and name:
                # Use new format: '00' + tag name, with numbering for duplicates
                base_code = '00' + name
                code = base_code
                
                # Check if this code already exists, and find the next available number
                counter = 0
                while Tag.objects.filter(code=code).exists():
                    counter += 1
                    code = f'{counter:02d}{name}'  # 01X, 02X, 03X, etc.
            elif not code:
                # Fallback: generate a timestamp-based code if no name provided
                import time
                code = '00TAG' + str(int(time.time()))
            
            # Check if the code already exists
            if Tag.objects.filter(code=code).exists():
                return JsonResponse({
                    'success': False, 
                    'error': f'Tag with code "{code}" already exists. Please try again or provide a different code.'
                })
            
            # Handle fileable_under field - it might be a hyperlink object or a simple code
            fileable_under = request.POST.get('fileable_under', '')
            
            # If fileable_under is a hyperlink object, extract the code
            if fileable_under and fileable_under.startswith('[object=tag_') and fileable_under.endswith('[/object]'):
                import re
                match = re.match(r'\[object=tag_([^_]+)_\d+\](.*?)\[/object\]', fileable_under)
                if match:
                    fileable_under = match.group(1)  # Extract the code from the hyperlink
            # If fileable_under looks like an object ID (contains only alphanumeric characters and underscores)
            # and is not empty, try to find the corresponding Tag
            elif fileable_under and fileable_under.replace('_', '').replace('-', '').isalnum():
                try:
                    # Try to find a Tag with this code
                    fileable_tag = Tag.objects.filter(code=fileable_under).first()
                    if fileable_tag:
                        fileable_under = fileable_tag.code
                    else:
                        # If not found, keep the original value
                        pass
                except:
                    # If any error occurs, keep the original value
                    pass
            
            # Use atomic transaction to ensure the tag is properly saved
            with transaction.atomic():
                tag = Tag.objects.create(
                    code=code,
                    name=name,
                    fileable_under=fileable_under,
                    rgb=request.POST.get('rgb', '#000000'),
                    url=request.POST.get('url', '')
                )
            
            return JsonResponse({
                'success': True,
                'code': tag.code,
                'instance': '1',
                'name': tag.name
            })
        
        elif table_name == 'qu':
            # Create new QU with answer field
            qu = QU.objects.create(
                name=name,
                answer=request.POST.get('answer', '')
            )
            return JsonResponse({
                'success': True,
                'code': qu.id,
                'instance': '1',
                'name': qu.name
            })
        
        else:
            return JsonResponse({
                'success': False,
                'error': f'Unknown table: {table_name}'
            })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })






@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def create_tag_view(request):
    """AJAX view to create a new tag"""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"create_tag_view called with POST data: {dict(request.POST)}")
        name = request.POST.get('name', '')
        rgb = request.POST.get('rgb', '#000000')
        url = request.POST.get('url', '')
        
        if not name:
            return JsonResponse({
                'success': False,
                'error': 'Name is required'
            })
        
        # Generate code if not provided
        code = request.POST.get('code', '')
        if not code:
            # Use new format: '00' + tag name, with numbering for duplicates
            base_code = '00' + name
            code = base_code
            # Check if this code already exists, and find the next available number
            counter = 0
            while Tag.objects.filter(code=code).exists():
                counter += 1
                code = f'{counter:02d}{name}'  # 01X, 02X, 03X, etc.
        
        # Check if code already exists
        if Tag.objects.filter(code=code).exists():
            return JsonResponse({
                'success': False,
                'error': f'Tag with Object ID "{code}" already exists'
            })
        
        # Create new Tag
        tag = Tag.objects.create(
            code=code,
            name=name,
            fileable_under='',
            rgb=rgb,
            url=url
        )
        
        return JsonResponse({
            'success': True,
            'code': tag.code,
            'name': tag.name,
            'rgb': tag.rgb
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })
