from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.core.files.uploadedfile import UploadedFile
from core.services.import_export_service import ImportExportService


@staff_member_required
def import_export_tools_view(request):
    """Main import/export tools page"""
    import_export_service = ImportExportService()
    
    context = {
        'supported_models': list(import_export_service.supported_models.keys()),
        'title': 'Import/Export Tools'
    }
    
    return render(request, 'admin/import_export_tools.html', context)


@staff_member_required
def export_csv_view(request):
    """Redirect to import-export-tools page"""
    return redirect('admin:import_export_tools')


@staff_member_required
def import_csv_view(request):
    """Redirect to import-export-tools page"""
    return redirect('admin:import_export_tools')


@staff_member_required
def export_csv_upload_view(request):
    """Handle CSV export with file download"""
    from django.http import JsonResponse, HttpResponse
    from django.conf import settings
    import os
    import tempfile
    import subprocess
    from core.models import ImportExportLog
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Only POST requests allowed'})
    
    user = request.user if request.user.is_authenticated else None
    
    try:
        # Create a temporary directory for the export
        with tempfile.TemporaryDirectory() as temp_dir:
            # Run the export command with custom output directory
            # Use the virtual environment's Python interpreter
            venv_python = os.path.join(settings.BASE_DIR, 'venv', 'bin', 'python3')
            result = subprocess.run([
                venv_python, 'manage.py', 'export_csv', '--output-dir', temp_dir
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
                    from datetime import datetime
                    
                    zip_buffer = io.BytesIO()
                    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zip_file:
                        for file_path in exported_files:
                            file_name = os.path.basename(file_path)
                            try:
                                with open(file_path, 'r', encoding='utf-8') as f:
                                    content = f.read()
                                    zip_file.writestr(file_name, content)
                            except Exception as e:
                                # Log the error but continue with other files
                        
                                continue
                    
                    zip_buffer.seek(0)
                    
                    # Create HTTP response with the zip file
                    response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                    
                    # Generate timestamp for filename with more readable format
                    now = datetime.now()
                    timestamp = now.strftime('%Y-%m-%d_%H-%M-%S')
                    filename = f'malaf_export_{timestamp}.zip'
                    
                    response['Content-Disposition'] = f'attachment; filename="{filename}"'
                    response['Content-Length'] = len(zip_buffer.getvalue())
                    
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


@staff_member_required
def import_csv_upload_view(request):
    """Import CSV with upload form"""
    import_export_service = ImportExportService()
    
    if request.method == 'POST':
        model_name = request.POST.get('model_name')
        csv_file = request.FILES.get('csv_file')
        skip_header = request.POST.get('skip_header') == 'on'
        
        if not model_name or not csv_file:
            messages.error(request, 'Please select a model and upload a CSV file')
            return redirect('admin:import_csv_upload')
        
        # Validate CSV file
        validation = import_export_service.validate_csv_file(csv_file)
        if not validation['valid']:
            messages.error(request, f"Invalid CSV file: {validation['error']}")
            return redirect('admin:import_csv_upload')
        
        # Reset file pointer after validation
        csv_file.seek(0)
        
        result = import_export_service.import_from_csv(
            model_name=model_name,
            csv_file=csv_file,
            skip_header=skip_header
        )
        
        if result['success']:
            messages.success(request, 
                f"Import completed: {result['records_created']} created, "
                f"{result['records_updated']} updated")
            
            if result['errors']:
                for error in result['errors'][:5]:  # Show first 5 errors
                    messages.warning(request, error)
                if len(result['errors']) > 5:
                    messages.warning(request, f"... and {len(result['errors']) - 5} more errors")
        else:
            messages.error(request, f"Import failed: {result['error']}")
    
    context = {
        'supported_models': list(import_export_service.supported_models.keys()),
        'title': 'Import CSV'
    }
    
    return render(request, 'admin/import_csv.html', context)


@staff_member_required
def export_columns_view(request):
    """Export specific columns"""
    return redirect('admin:export_columns_upload')


@staff_member_required
def import_columns_view(request):
    """Import specific columns"""
    return redirect('admin:import_csv_upload')


@staff_member_required
def export_columns_upload_view(request):
    """Export specific columns with form"""
    import_export_service = ImportExportService()
    
    if request.method == 'POST':
        model_name = request.POST.get('model_name')
        selected_columns = request.POST.getlist('columns')
        
        if not model_name or not selected_columns:
            messages.error(request, 'Please select a model and at least one column')
            return redirect('admin:export_columns_upload')
        
        result = import_export_service.export_columns(model_name, selected_columns)
        
        if result['success']:
            response = HttpResponse(result['csv_content'], content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{result["filename"]}"'
            return response
        else:
            messages.error(request, f"Export failed: {result['error']}")
    
    # Get model columns for form
    model_columns = {}
    for model_name in import_export_service.supported_models:
        model_columns[model_name] = import_export_service.get_model_columns(model_name)
    
    context = {
        'supported_models': list(import_export_service.supported_models.keys()),
        'model_columns': model_columns,
        'title': 'Export Columns'
    }
    
    return render(request, 'admin/select_columns_export.html', context)


@staff_member_required
def export_without_hyperlinks_upload_view(request):
    """Export data with hyperlinks removed"""
    import_export_service = ImportExportService()
    
    if request.method == 'POST':
        model_name = request.POST.get('model_name')
        
        if not model_name:
            messages.error(request, 'Please select a model to export')
            return redirect('admin:export_without_hyperlinks_upload')
        
        result = import_export_service.export_without_hyperlinks(model_name)
        
        if result['success']:
            response = HttpResponse(result['csv_content'], content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{result["filename"]}"'
            return response
        else:
            messages.error(request, f"Export failed: {result['error']}")
    
    context = {
        'supported_models': list(import_export_service.supported_models.keys()),
        'title': 'Export Without Hyperlinks'
    }
    
    return render(request, 'admin/export_without_hyperlinks.html', context)


@staff_member_required
def download_csv_view(request, model_name):
    """Download CSV for a specific model"""
    import_export_service = ImportExportService()
    
    result = import_export_service.export_to_csv(model_name)
    
    if result['success']:
        response = HttpResponse(result['csv_content'], content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{result["filename"]}"'
        return response
    else:
        messages.error(request, f"Export failed: {result['error']}")
        return redirect('admin:import_export_tools')
