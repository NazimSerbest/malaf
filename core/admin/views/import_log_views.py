from django.shortcuts import render, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count
from core.models import ImportSession, ImportLog


@staff_member_required
def import_log_list_view(request):
    """Display list of import sessions with links to detailed logs"""
    sessions = ImportSession.objects.all().order_by('-started_at')
    
    # Add pagination
    paginator = Paginator(sessions, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'title': 'Import Logs',
    }
    return render(request, 'admin/import_log_list.html', context)


@staff_member_required
def import_log_detail_view(request, import_id):
    """Display detailed log entries for a specific import session"""
    import_session = get_object_or_404(ImportSession, import_id=import_id)
    
    # Get filter parameters
    action_filter = request.GET.get('action', '')
    search_query = request.GET.get('search', '')
    
    # Build queryset
    log_entries = ImportLog.objects.filter(import_session=import_session)
    
    # Apply filters
    if action_filter:
        log_entries = log_entries.filter(action_type=action_filter)
    
    if search_query:
        log_entries = log_entries.filter(
            Q(row_name__icontains=search_query) |
            Q(action_details__icontains=search_query) |
            Q(error_message__icontains=search_query)
        )
    
    # Add pagination
    paginator = Paginator(log_entries, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get action type counts for summary
    action_counts = ImportLog.objects.filter(import_session=import_session).values('action_type').annotate(
        count=Count('action_type')
    ).order_by('action_type')
    
    context = {
        'import_session': import_session,
        'page_obj': page_obj,
        'action_filter': action_filter,
        'search_query': search_query,
        'action_counts': action_counts,
        'title': f'Import Log - {import_session.import_id}',
    }
    return render(request, 'admin/import_log_detail.html', context)


@staff_member_required
def import_log_api_view(request, import_id):
    """API endpoint to get log entries as JSON"""
    import_session = get_object_or_404(ImportSession, import_id=import_id)
    
    # Get filter parameters
    action_filter = request.GET.get('action', '')
    search_query = request.GET.get('search', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 50))
    
    # Build queryset
    log_entries = ImportLog.objects.filter(import_session=import_session)
    
    # Apply filters
    if action_filter:
        log_entries = log_entries.filter(action_type=action_filter)
    
    if search_query:
        log_entries = log_entries.filter(
            Q(row_name__icontains=search_query) |
            Q(action_details__icontains=search_query) |
            Q(error_message__icontains=search_query)
        )
    
    # Add pagination
    paginator = Paginator(log_entries, per_page)
    page_obj = paginator.get_page(page)
    
    # Serialize data
    log_data = []
    for entry in page_obj:
        log_data.append({
            'id': entry.id,
            'row_number': entry.row_number,
            'row_name': entry.row_name,
            'action_type': entry.action_type,
            'action_display': entry.get_action_type_display(),
            'action_details': entry.action_details,
            'field_actions': entry.field_actions,
            'error_message': entry.error_message,
            'timestamp': entry.timestamp.isoformat(),
        })
    
    return JsonResponse({
        'success': True,
        'data': log_data,
        'pagination': {
            'current_page': page_obj.number,
            'total_pages': paginator.num_pages,
            'total_count': paginator.count,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        }
    })
