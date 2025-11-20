from django.shortcuts import render
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from core.services.backup_service import BackupService


@staff_member_required
def create_manual_backup_view(request):
    """Create a manual backup of the database"""
    backup_service = BackupService()
    
    if request.method == 'POST':
        result = backup_service.create_manual_backup()
        
        if result['success']:
            messages.success(request, f"Backup created successfully: {result['backup_filename']}")
        else:
            messages.error(request, f"Backup creation failed: {result['error']}")
    
    # Get list of existing backups
    backups = backup_service.get_backup_list()
    
    context = {
        'backups': backups,
        'title': 'Create Database Backup'
    }
    
    return render(request, 'admin/create_backup.html', context)


@staff_member_required
def restore_backup_view(request, backup_filename):
    """Restore database from backup"""
    backup_service = BackupService()
    
    if request.method == 'POST':
        result = backup_service.restore_backup(backup_filename)
        
        if result['success']:
            messages.success(request, f"Database restored from backup: {backup_filename}")
        else:
            messages.error(request, f"Backup restore failed: {result['error']}")
    
    return JsonResponse({'success': True})


@staff_member_required
def delete_backup_view(request, backup_filename):
    """Delete a backup file"""
    backup_service = BackupService()
    
    if request.method == 'POST':
        result = backup_service.delete_backup(backup_filename)
        
        if result['success']:
            messages.success(request, f"Backup deleted: {backup_filename}")
        else:
            messages.error(request, f"Backup deletion failed: {result['error']}")
    
    return JsonResponse({'success': True})
