"""
Enhanced Import Views with progress tracking, validation, preview, interactive duplicate handling,
persistent file management, and multi-file batch processing
"""

import json
import tempfile
import os
import csv
import uuid
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.core.files.uploadedfile import UploadedFile
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from core.services.enhanced_import_service import EnhancedImportService
from core.models import ImportTemplate, ImportSession, ImportLog, PS, Tag, QU, ImportExportLog
import logging

logger = logging.getLogger(__name__)


@staff_member_required
def enhanced_import_view(request):
    """Enhanced import interface with preview, progress tracking, and interactive duplicate handling"""
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'preview':
            return handle_preview_request(request)
        elif action == 'scan_duplicates':
            return handle_scan_duplicates_request(request)
        elif action == 'import':
            return handle_import_request(request)
        elif action == 'interactive_import':
            return handle_interactive_import_request(request)
        elif action == 'save_template':
            return handle_save_template_request(request)
        elif action == 'upload_files':
            return handle_file_upload_request(request)
        elif action == 'get_session_files':
            return handle_get_session_files_request(request)
        elif action == 'process_multiple_files':
            return handle_multiple_files_request(request)
        elif action == 'cleanup_session':
            return handle_cleanup_session_request(request)
    
    # GET request - show the enhanced import form
    templates = ImportTemplate.objects.filter(created_by=request.user)
    recent_sessions = ImportSession.objects.filter(created_by=request.user)[:10]
    
    context = {
        'title': 'Import',
        'templates': templates,
        'recent_sessions': recent_sessions,
        'supported_models': [
            {'value': 'ps', 'label': 'PS (Primary Source)'},
            {'value': 'ps2', 'label': 'PS2 (Primary Source Extended)'},
            {'value': 'tag', 'label': 'Tag'},
            {'value': 'qu', 'label': 'QU (Questions)'}
        ]
    }
    
    return render(request, 'admin/enhanced_import.html', context)


def handle_preview_request(request):
    """Handle import preview request"""
    try:
        csv_file = request.FILES.get('csv_file')
        model_name = request.POST.get('model_name')
        preview_limit = int(request.POST.get('preview_limit', 10))
        
        if not csv_file or not model_name:
            return JsonResponse({
                'success': False,
                'error': 'CSV file and model name are required'
            })
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            for chunk in csv_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            # Preview import data
            import_service = EnhancedImportService()
            preview_result = import_service.preview_import(temp_file_path, model_name, preview_limit)
            
            return JsonResponse(preview_result)
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        logger.error(f"Preview request failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_import_request(request):
    """Handle import request with progress tracking"""
    try:
        csv_file = request.FILES.get('csv_file')
        model_name = request.POST.get('model_name')
        template_id = request.POST.get('template_id')
        
        if not csv_file or not model_name:
            return JsonResponse({
                'success': False,
                'error': 'CSV file and model name are required'
            })
        
        # Get import options
        options = {
            'duplicate_strategy': request.POST.get('duplicate_strategy', 'skip'),
            'transformations': json.loads(request.POST.get('transformations', '[]')),
            'validation_rules': json.loads(request.POST.get('validation_rules', '{}'))
        }
        
        # Load template if specified
        if template_id:
            try:
                template = ImportTemplate.objects.get(id=template_id, created_by=request.user)
                options.update({
                    'duplicate_strategy': template.duplicate_strategy,
                    'transformations': template.transformations,
                    'validation_rules': template.validation_rules
                })
            except ImportTemplate.DoesNotExist:
                pass
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            for chunk in csv_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            # Start import with progress tracking
            import_service = EnhancedImportService()
            import_result = import_service.import_with_progress(temp_file_path, model_name, options)
            
            if import_result['success']:
                # Create import session record
                import_session = ImportSession.objects.create(
                    import_id=import_result['import_id'],
                    model_name=model_name,
                    file_name=csv_file.name,
                    file_size=csv_file.size,
                    total_records=import_result['progress']['total_records'],
                    created_by=request.user
                )
                
                return JsonResponse({
                    'success': True,
                    'import_id': import_result['import_id'],
                    'redirect_url': f'/admin/enhanced-import-progress/{import_result["import_id"]}/'
                })
            else:
                return JsonResponse(import_result)
                
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        logger.error(f"Import request failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_scan_duplicates_request(request):
    """Handle duplicate scanning request with pagination"""
    try:
        csv_file = request.FILES.get('csv_file')
        model_name = request.POST.get('model_name')
        show_all_fields = request.POST.get('show_all_fields', 'false').lower() == 'true'
        default_overwrite = request.POST.get('default_overwrite', 'false').lower() == 'true'
        page = int(request.POST.get('page', 1))
        page_size = int(request.POST.get('page_size', 50))
        
        if not csv_file or not model_name:
            return JsonResponse({
                'success': False,
                'error': 'CSV file and model name are required'
            })
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            for chunk in csv_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            # Scan for duplicates with pagination
            result = scan_for_duplicates(temp_file_path, model_name, show_all_fields, page, page_size)
            
            return JsonResponse({
                'success': True,
                'duplicates': result.get('duplicates', []),
                'duplicate_records': result.get('duplicate_records', []),
                'new_records': result.get('new_records', []),
                'total_count': result['total_count'],
                'page': result['page'],
                'page_size': result['page_size'],
                'total_pages': result['total_pages'],
                'duplicate_count': result['duplicate_count'],
                'new_count': result['new_count']
            })
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        logger.error(f"Duplicate scanning failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_interactive_import_request(request):
    """Handle interactive import with user choices for duplicates"""
    try:
        csv_file = request.FILES.get('csv_file')
        model_name = request.POST.get('model_name')
        # Debug: Log raw POST data
        logger.info(f"Raw POST update_choices: {request.POST.get('update_choices', 'NOT_FOUND')[:200]}...")
        logger.info(f"Raw POST field_choices: {request.POST.get('field_choices', 'NOT_FOUND')[:200]}...")
        
        update_choices = json.loads(request.POST.get('update_choices', '{}'))
        field_choices = json.loads(request.POST.get('field_choices', '{}'))
        append_options = json.loads(request.POST.get('append_options', '{}'))
        
        # Debug: Log parsed data
        logger.info(f"Parsed update_choices type: {type(update_choices)}, length: {len(update_choices)}")
        logger.info(f"Parsed field_choices type: {type(field_choices)}, length: {len(field_choices)}")
        
        if not csv_file or not model_name:
            return JsonResponse({
                'success': False,
                'error': 'CSV file and model name are required'
            })
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            for chunk in csv_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            # Get file size
            csv_file.seek(0, 2)  # Seek to end of file
            file_size = csv_file.tell()  # Get file size
            csv_file.seek(0)  # Reset to beginning
            
            # Generate unique import ID
            import_id = f"interactive_{uuid.uuid4().hex[:12]}"
            
            # Count total records first
            total_records = 0
            try:
                with open(temp_file_path, 'r', encoding='utf-8') as csvfile:
                    reader = csv.DictReader(csvfile)
                    total_records = sum(1 for _ in reader)
            except Exception as e:
                logger.error(f"Error counting CSV records: {str(e)}")
                total_records = 0
            
            # Create import session for progress tracking
            import_session = ImportSession.objects.create(
                import_id=import_id,
                file_name=csv_file.name,
                model_name=model_name,
                status='processing',
                created_by=request.user,
                total_records=total_records,
                file_size=file_size
            )
            
            # Perform interactive import
            results = perform_interactive_import(
                temp_file_path, model_name, update_choices, 
                field_choices, append_options, request, import_session
            )
            
            # Update import session with results
            import_session.status = 'completed'
            import_session.processed_records = total_records
            import_session.created_records = results.get('created', 0)
            import_session.updated_records = results.get('updated', 0)
            import_session.skipped_records = results.get('skipped', 0)
            import_session.error_count = len(results.get('errors', []))
            from django.utils import timezone
            import_session.completed_at = timezone.now()
            import_session.save()
            
            return JsonResponse({
                'success': True,
                'import_id': import_session.import_id,
                'results': results
            })
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
                
    except Exception as e:
        logger.error(f"Interactive import failed: {str(e)}")
        # Update import session status if it was created
        if 'import_session' in locals():
            import_session.status = 'failed'
            import_session.save()
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_save_template_request(request):
    """Handle save template request"""
    try:
        template_data = {
            'name': request.POST.get('template_name'),
            'description': request.POST.get('template_description', ''),
            'model_name': request.POST.get('model_name'),
            'duplicate_strategy': request.POST.get('duplicate_strategy', 'skip'),
            'transformations': json.loads(request.POST.get('transformations', '[]')),
            'validation_rules': json.loads(request.POST.get('validation_rules', '{}')),
            'created_by': request.user
        }
        
        template = ImportTemplate.objects.create(**template_data)
        
        return JsonResponse({
            'success': True,
            'template_id': template.id,
            'message': 'Template saved successfully'
        })
        
    except Exception as e:
        logger.error(f"Save template failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
def import_progress_view(request, import_id):
    """View import progress in real-time"""
    try:
        import_session = ImportSession.objects.get(import_id=import_id, created_by=request.user)
        
        context = {
            'title': f'Import Progress - {import_id}',
            'import_session': import_session,
            'import_id': import_id
        }
        
        return render(request, 'admin/import_progress.html', context)
        
    except ImportSession.DoesNotExist:
        messages.error(request, 'Import session not found')
        return redirect('admin:enhanced_import')


@method_decorator(csrf_exempt, name='dispatch')
class ImportProgressAPIView(View):
    """API endpoint for getting import progress"""
    
    def get(self, request, import_id):
        """Get current import progress"""
        try:
            # First try to get progress from ImportSession (for interactive imports)
            try:
                import_session = ImportSession.objects.get(import_id=import_id)
                
                # Calculate progress percentage
                total_records = import_session.total_records or 1
                processed_records = import_session.processed_records or 0
                progress_percentage = int((processed_records / total_records) * 100) if total_records > 0 else 0
                
                progress_data = {
                    'phase': import_session.status,
                    'total_records': total_records,
                    'processed_records': processed_records,
                    'created_records': import_session.created_records or 0,
                    'updated_records': import_session.updated_records or 0,
                    'skipped_records': import_session.skipped_records or 0,
                    'error_count': import_session.error_count or 0,
                    'progress_percentage': progress_percentage,
                    'errors': import_session.error_details or []
                }
                
                return JsonResponse({
                    'success': True,
                    'progress': progress_data
                })
                
            except ImportSession.DoesNotExist:
                # Fall back to cache-based progress (for async imports)
                import_service = EnhancedImportService()
                progress_result = import_service.get_import_progress(import_id)
                
                if progress_result['success']:
                    # Update import session with latest progress
                    try:
                        import_session = ImportSession.objects.get(import_id=import_id)
                        progress = progress_result['progress']
                        
                        import_session.processed_records = progress['processed_records']
                        import_session.created_records = progress['created_records']
                        import_session.updated_records = progress['updated_records']
                        import_session.skipped_records = progress['skipped_records']
                        import_session.error_count = progress['error_count']
                        import_session.status = progress['phase']
                        
                        if progress['phase'] == 'completed':
                            from django.utils import timezone
                            import_session.completed_at = timezone.now()
                        
                        import_session.save()
                        
                    except ImportSession.DoesNotExist:
                        pass
                
                return JsonResponse(progress_result)
            
        except Exception as e:
            logger.error(f"Get progress failed: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            })


@staff_member_required
def import_templates_view(request):
    """Manage import templates"""
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'delete':
            template_id = request.POST.get('template_id')
            try:
                template = ImportTemplate.objects.get(id=template_id, created_by=request.user)
                template.delete()
                messages.success(request, 'Template deleted successfully')
            except ImportTemplate.DoesNotExist:
                messages.error(request, 'Template not found')
        
        return redirect('admin:import_templates')
    
    templates = ImportTemplate.objects.filter(created_by=request.user)
    
    context = {
        'title': 'Import Templates',
        'templates': templates
    }
    
    return render(request, 'admin/import_templates.html', context)


@staff_member_required
def import_analytics_view(request):
    """View import analytics and statistics"""
    from django.db.models import Count, Avg
    from django.utils import timezone
    from datetime import timedelta
    
    # Get recent import sessions
    recent_sessions = ImportSession.objects.filter(created_by=request.user)[:20]
    
    # Calculate statistics
    total_imports = ImportSession.objects.filter(created_by=request.user).count()
    successful_imports = ImportSession.objects.filter(
        created_by=request.user, 
        status='completed'
    ).count()
    
    # Average success rate (calculated in Python since success_rate is a property)
    completed_sessions = ImportSession.objects.filter(
        created_by=request.user,
        status='completed'
    )
    avg_success_rate = 0
    if completed_sessions.exists():
        total_success_rate = sum(session.success_rate for session in completed_sessions)
        avg_success_rate = total_success_rate / completed_sessions.count()
    
    # Recent activity (last 30 days)
    thirty_days_ago = timezone.now() - timedelta(days=30)
    recent_activity = ImportSession.objects.filter(
        created_by=request.user,
        started_at__gte=thirty_days_ago
    ).count()
    
    # Model distribution
    model_distribution = ImportSession.objects.filter(
        created_by=request.user
    ).values('model_name').annotate(count=Count('id')).order_by('-count')
    
    context = {
        'title': 'Import Analytics',
        'recent_sessions': recent_sessions,
        'statistics': {
            'total_imports': total_imports,
            'successful_imports': successful_imports,
            'success_rate': round(avg_success_rate, 2),
            'recent_activity': recent_activity
        },
        'model_distribution': model_distribution
    }
    
    return render(request, 'admin/import_analytics.html', context)


def scan_for_duplicates(file_path, model_name, show_all_fields=False, page=1, page_size=50):
    """Scan CSV file for potential duplicates focusing on name column only for faster processing"""
    duplicates = []
    total_count = 0
    available_fields = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)

            # Determine available fields for bulk actions (all model fields except identifier)
            headers = reader.fieldnames or []
            model_fields_map = {
                'ps': ['name', 'author', 'title', 'passage_level1', 'passage_level1_number', 'passage_level2', 'passage_level2_number', 'passage_level3', 'passage_level3_number', 'content_text', 'source', 'lang'],
                'ps2': ['name', 'author', 'title', 'passage_level1', 'passage_level1_number', 'passage_level2', 'passage_level2_number', 'passage_level3', 'passage_level3_number', 'editions', 'commentaries', 'translations'],
                'tag': ['code', 'name', 'fileable_under', 'rgb', 'url'],
                'qu': ['name', 'answer'],
            }
            candidate_fields = model_fields_map.get(model_name, [])
            # We exclude identifier columns from per-field actions in the UI
            identifier_map = {'ps': 'name', 'ps2': 'name', 'tag': 'code', 'qu': 'name'}
            identifier_field = identifier_map.get(model_name)
            # Return ALL model fields except identifier, regardless of whether they exist in CSV
            available_fields = [
                field for field in candidate_fields if field != identifier_field
            ]
            
            # First pass: collect all names and check for duplicates
            all_names = []
            name_to_rows = {}
            
            for row_num, row in enumerate(reader, start=2):
                try:
                    # Helper function to get case-insensitive field value
                    def get_field_ci(field_name):
                        # Try exact match first
                        if field_name in row:
                            return row[field_name].strip()
                        # Try case-insensitive match
                        for key, value in row.items():
                            if key.lower() == field_name.lower():
                                return value.strip()
                        return ''
                    
                    # Get the identifier field based on model
                    if model_name == 'ps':
                        # PS uses combination of Author|Title|Passage_Level1_Number.Passage_Level2_Number.Passage_Level3_Number
                        author = get_field_ci('Author')
                        title = get_field_ci('Title')
                        passage_level1_number = get_field_ci('Passage_Level1_Number')
                        passage_level2_number = get_field_ci('Passage_Level2_Number')
                        passage_level3_number = get_field_ci('Passage_Level3_Number')
                        
                        # Build the composite identifier
                        left_parts = []
                        if author:
                            left_parts.append(author)
                        if title:
                            left_parts.append(title)
                        right_parts = []
                        if passage_level1_number:
                            right_parts.append(passage_level1_number)
                        if passage_level2_number:
                            right_parts.append(passage_level2_number)
                        if passage_level3_number:
                            right_parts.append(passage_level3_number)
                        left = '|'.join(left_parts) if left_parts else ''
                        right = '.'.join(right_parts) if right_parts else ''
                        name = f"{left}|{right}" if left and right else (left or right)
                    elif model_name == 'ps2':
                        # PS2 uses the same composite identifier as PS
                        author = get_field_ci('Author')
                        title = get_field_ci('Title')
                        passage_level1_number = get_field_ci('Passage_Level1_Number')
                        passage_level2_number = get_field_ci('Passage_Level2_Number')
                        passage_level3_number = get_field_ci('Passage_Level3_Number')
                        
                        # Build the composite identifier
                        left_parts = []
                        if author:
                            left_parts.append(author)
                        if title:
                            left_parts.append(title)
                        right_parts = []
                        if passage_level1_number:
                            right_parts.append(passage_level1_number)
                        if passage_level2_number:
                            right_parts.append(passage_level2_number)
                        if passage_level3_number:
                            right_parts.append(passage_level3_number)
                        left = '|'.join(left_parts) if left_parts else ''
                        right = '.'.join(right_parts) if right_parts else ''
                        name = f"{left}|{right}" if left and right else (left or right)
                    elif model_name == 'tag':
                        name = get_field_ci('code')  # Tag uses 'code' as unique identifier
                    elif model_name == 'qu':
                        name = get_field_ci('name')
                    else:
                        continue
                    
                    if name:
                        all_names.append(name)
                        if name not in name_to_rows:
                            name_to_rows[name] = []
                        name_to_rows[name].append(row_num)
                        
                except Exception as e:
                    logger.warning(f"Error processing row {row_num}: {str(e)}")
                    continue
            
            # Second pass: check for duplicates in database
            duplicate_names = set()
            for name in all_names:
                if model_name == 'ps':
                    existing = PS.objects.filter(name=name).first()
                elif model_name == 'ps2':
                    from core.models import PS2
                    existing = PS2.objects.filter(name=name).first()
                elif model_name == 'tag':
                    existing = Tag.objects.filter(code=name).first()
                elif model_name == 'qu':
                    existing = QU.objects.filter(name=name).first()
                else:
                    continue
                
                if existing:
                    duplicate_names.add(name)
            
            # Create separate lists for duplicates and new records
            duplicate_records = []
            new_records = []
            
            for name in duplicate_names:
                for row_num in name_to_rows[name]:
                    duplicate_records.append({
                        'row': row_num,
                        'name': name,
                        'is_duplicate': True,
                        'model': model_name
                    })
            
            for name in all_names:
                if name not in duplicate_names:
                    for row_num in name_to_rows[name]:
                        new_records.append({
                            'row': row_num,
                            'name': name,
                            'is_duplicate': False,
                            'model': model_name
                        })
            
            # For now, let's return ALL records without pagination to debug
            # We'll implement proper pagination later
            total_count = len(duplicate_records) + len(new_records)
            
            logger.info(f"Found {len(duplicate_records)} duplicates and {len(new_records)} new records")
            logger.info(f"First few duplicate names: {[r['name'] for r in duplicate_records[:5]]}")
            logger.info(f"First few new record names: {[r['name'] for r in new_records[:5]]}")
            
            return {
                'duplicates': [],  # Not used anymore
                'duplicate_records': duplicate_records,  # All duplicates
                'new_records': new_records,  # All new records
                'total_count': total_count,
                'page': page,
                'page_size': page_size,
                'total_pages': 1,  # Single page for now
                'duplicate_count': len(duplicate_records),
                'new_count': len(new_records),
                'available_fields': available_fields
            }
                    
    except Exception as e:
        logger.error(f"Error reading CSV file: {str(e)}")
        raise


def perform_interactive_import(file_path, model_name, update_choices, field_choices, append_options, request, import_session):
    """Perform interactive import with user choices for duplicates"""
    results = {
        'created': 0,
        'updated': 0,
        'skipped': 0,
        'errors': [],
        'logs': []
    }
    
    # Debug logging
    logger.info(f"Interactive import started for {model_name}")
    logger.info(f"Total update choices: {len(update_choices)}")
    logger.info(f"Total field choices: {len(field_choices)}")
    
    # Log actual values for debugging
    logger.info(f"Update choices sample: {dict(list(update_choices.items())[:5])}")
    logger.info(f"Field choices sample: {dict(list(field_choices.items())[:5])}")
    
    # Log all update choices to understand the pattern
    true_choices = [k for k, v in update_choices.items() if v is True]
    false_choices = [k for k, v in update_choices.items() if v is False]
    logger.info(f"TRUE choices count: {len(true_choices)}, sample: {true_choices[:3]}")
    logger.info(f"FALSE choices count: {len(false_choices)}, sample: {false_choices[:3]}")
    
    # Count total records in CSV
    total_records = 0
    try:
        with open(file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            total_records = sum(1 for _ in reader)
        logger.info(f"Total records in CSV: {total_records}")
    except Exception as e:
        logger.error(f"Error counting CSV records: {str(e)}")
        total_records = len(update_choices)
    
    # Count how many records are marked for creation
    create_count = sum(1 for v in update_choices.values() if v)
    skip_count = sum(1 for v in update_choices.values() if not v)
    logger.info(f"Records marked for creation: {create_count}")
    logger.info(f"Records marked to skip: {skip_count}")
    
    # Show first few keys for debugging
    sample_keys = list(update_choices.keys())[:10]
    logger.info(f"Sample update choice keys: {sample_keys}")
    
    # Log field choices that might be causing issues
    field_action_keys = [k for k in field_choices.keys() if k.endswith('_action')]
    logger.info(f"Field action keys count: {len(field_action_keys)}")
    if field_action_keys:
        logger.info(f"Sample field action keys: {field_action_keys[:5]}")
    
    # Log field choices that might be overriding skip decisions
    skip_field_choices = [k for k, v in field_choices.items() if v == 'skip']
    logger.info(f"Field choices with 'skip' value: {len(skip_field_choices)}")
    if skip_field_choices:
        logger.info(f"Sample skip field choices: {skip_field_choices[:5]}")
    
    try:
        with open(file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, start=2):
                try:
                    choice_key = f"{model_name}_{row_num}"
                    
                    # Helper function to get case-insensitive field value
                    def get_field_ci(field_name):
                        # Try exact match first
                        if field_name in row:
                            return row[field_name].strip()
                        # Try case-insensitive match
                        for key, value in row.items():
                            if key.lower() == field_name.lower():
                                return value.strip()
                        return ''
                    
                    # Get row name for logging (first column or 'name' field)
                    row_name = get_field_ci('name') or (list(row.keys())[0] if row else 'unknown')
                    
                    # Determine if this row should be processed:
                    # - If explicit row-level choice exists in update_choices (True = process, False = skip)
                    # - OR if any field-level action is specified for this row (but only if no explicit skip)
                    should_process = update_choices.get(choice_key, False)
                    
                    # If update_choice is explicitly False (skip all), respect that decision
                    if choice_key in update_choices and update_choices[choice_key] is False:
                        should_process = False
                    elif not should_process:
                        # Look for any field-specific actions for this choice_key
                        has_field_action = any(k.startswith(f"{choice_key}_") and k.endswith("_action") for k in field_choices.keys())
                        field_choice = field_choices.get(choice_key)
                        
                        # Only process if there's a meaningful field action (not empty string or skip)
                        should_process = (has_field_action and field_choice not in ['', 'skip']) or field_choice in ['create', 'overwrite', 'append']
                        
                        # Debug: Log why a record is being processed when it should be skipped
                        if should_process and row_num <= 5:
                            logger.warning(f"Row {row_num} being processed despite update_choice=False: has_field_action={has_field_action}, field_choice='{field_choice}'")
                    
                    # Debug logging for first few rows
                    if row_num <= 5:
                        logger.info(
                            f"Row {row_num} decision: choice_key={choice_key}, "
                            f"update_choice={update_choices.get(choice_key, 'NOT_FOUND')}, "
                            f"has_field_action={has_field_action if 'has_field_action' in locals() else 'N/A'}, "
                            f"field_choice={field_choices.get(choice_key, 'NOT_FOUND')}, "
                            f"should_process={should_process}"
                        )
                    
                    if not should_process:
                        # Log the skip action with row name
                        logger.info(f"SKIPPED: '{row_name}' (Row {row_num}) - No processing action specified")
                        
                        # Create ImportLog entry for skipped record
                        ImportLog.objects.create(
                            import_session=import_session,
                            row_number=row_num,
                            row_name=row_name,
                            action_type='skipped',
                            action_details='No processing action specified',
                            field_actions=[]
                        )
                        
                        results['skipped'] += 1
                        continue
                    
                    # Log the processing action with row name and field actions
                    main_action = field_choices.get(choice_key, 'create')
                    field_actions = []
                    for key, value in field_choices.items():
                        if key.startswith(f"{choice_key}_") and key.endswith("_action"):
                            field_name = key.replace(f"{choice_key}_", "").replace("_action", "")
                            field_actions.append(f"{field_name}:{value}")
                    
                    if field_actions:
                        action_summary = f"Action: {main_action}, Fields: {', '.join(field_actions)}"
                    else:
                        action_summary = f"Action: {main_action}"
                    
                    logger.info(f"PROCESSING: '{row_name}' (Row {row_num}) - {action_summary}")
                    
                    # Create ImportLog entry for processing
                    ImportLog.objects.create(
                        import_session=import_session,
                        row_number=row_num,
                        row_name=row_name,
                        action_type='processing',
                        action_details=action_summary,
                        field_actions=[{'field': f.split(':')[0], 'action': f.split(':')[1]} for f in field_actions if ':' in f]
                    )
                    
                    if model_name == 'ps':
                        result = process_ps_record(row, row_num, field_choices, append_options, choice_key)
                    elif model_name == 'tag':
                        result = process_tag_record(row, row_num, field_choices, append_options, choice_key)
                    elif model_name == 'qu':
                        result = process_qu_record(row, row_num, field_choices, append_options, choice_key)
                    else:
                        continue
                    
                    if result['success']:
                        if result['action'] == 'created':
                            results['created'] += 1
                            logger.info(f"CREATED: '{row_name}' (Row {row_num}) - New record created")
                            
                            # Create ImportLog entry for created record
                            ImportLog.objects.create(
                                import_session=import_session,
                                row_number=row_num,
                                row_name=row_name,
                                action_type='created',
                                action_details='New record created',
                                field_actions=[]
                            )
                            
                        elif result['action'] == 'updated':
                            results['updated'] += 1
                            # Log field-level actions for updated records
                            if 'log' in result and 'fields' in result['log']:
                                field_actions = result['log']['fields']
                                if field_actions:
                                    action_summary = ', '.join([f"{f['field']}:{f['action']}" for f in field_actions])
                                    logger.info(f"UPDATED: '{row_name}' (Row {row_num}) - Fields: {action_summary}")
                                    
                                    # Create ImportLog entry for updated record
                                    ImportLog.objects.create(
                                        import_session=import_session,
                                        row_number=row_num,
                                        row_name=row_name,
                                        action_type='updated',
                                        action_details=f"Fields: {action_summary}",
                                        field_actions=field_actions
                                    )
                                else:
                                    logger.info(f"UPDATED: '{row_name}' (Row {row_num}) - No field actions specified")
                                    
                                    # Create ImportLog entry for updated record
                                    ImportLog.objects.create(
                                        import_session=import_session,
                                        row_number=row_num,
                                        row_name=row_name,
                                        action_type='updated',
                                        action_details='No field actions specified',
                                        field_actions=[]
                                    )
                            else:
                                logger.info(f"UPDATED: '{row_name}' (Row {row_num}) - Existing record updated")
                                
                                # Create ImportLog entry for updated record
                                ImportLog.objects.create(
                                    import_session=import_session,
                                    row_number=row_num,
                                    row_name=row_name,
                                    action_type='updated',
                                    action_details='Existing record updated',
                                    field_actions=[]
                                )
                                
                        elif result['action'] == 'skipped':
                            # Log field-level actions for skipped records
                            if 'log' in result and 'fields' in result['log']:
                                field_actions = result['log']['fields']
                                if field_actions:
                                    action_summary = ', '.join([f"{f['field']}:{f['action']}" for f in field_actions])
                                    logger.info(f"SKIPPED: '{row_name}' (Row {row_num}) - Fields: {action_summary}")
                                    
                                    # Create ImportLog entry for skipped record
                                    ImportLog.objects.create(
                                        import_session=import_session,
                                        row_number=row_num,
                                        row_name=row_name,
                                        action_type='skipped',
                                        action_details=f"Fields: {action_summary}",
                                        field_actions=field_actions
                                    )
                                else:
                                    logger.info(f"SKIPPED: '{row_name}' (Row {row_num}) - No field actions specified")
                                    
                                    # Create ImportLog entry for skipped record
                                    ImportLog.objects.create(
                                        import_session=import_session,
                                        row_number=row_num,
                                        row_name=row_name,
                                        action_type='skipped',
                                        action_details='No field actions specified',
                                        field_actions=[]
                                    )
                        # Collect per-row logs if present
                        if 'log' in result:
                            results['logs'].append(result['log'])
                    else:
                        # Log the actual error to understand why it's failing
                        error_msg = f"Row {row_num}: {result['error']}"
                        results['errors'].append(error_msg)
                        logger.error(f"ERROR: '{row_name}' (Row {row_num}) - {result['error']}")
                        
                        # Create ImportLog entry for error
                        ImportLog.objects.create(
                            import_session=import_session,
                            row_number=row_num,
                            row_name=row_name,
                            action_type='error',
                            action_details='Processing failed',
                            field_actions=[],
                            error_message=result['error']
                        )
                        
                except Exception as e:
                    results['errors'].append(f"Row {row_num}: {str(e)}")
                    logger.error(f"EXCEPTION: '{row_name}' (Row {row_num}) - {str(e)}")
                    
                    # Create ImportLog entry for exception
                    ImportLog.objects.create(
                        import_session=import_session,
                        row_number=row_num,
                        row_name=row_name,
                        action_type='exception',
                        action_details='Exception occurred during processing',
                        field_actions=[],
                        error_message=str(e)
                    )
                    continue
                    
    except Exception as e:
        results['errors'].append(f"File processing error: {str(e)}")
    
    # Emit consolidated logging
    try:
        for log_entry in results.get('logs', []):
            model = log_entry.get('model')
            name_or_code = log_entry.get('name') or log_entry.get('code') or 'UNKNOWN'
            row_no = log_entry.get('row')
            field_actions = log_entry.get('fields', [])
            skipped = [fa['field'] for fa in field_actions if fa.get('action') == 'skip']
            appended = [fa['field'] for fa in field_actions if fa.get('action') == 'append']
            overwritten = [fa['field'] for fa in field_actions if fa.get('action') in ['overwrite', 'set']]
            logger.info(
                f"Interactive import row {row_no} ({model}:{name_or_code}) - skipped: {skipped or '-'}, appended: {appended or '-'}, overwritten: {overwritten or '-'}"
            )
    except Exception as e:
        logger.warning(f"Failed to summarize interactive import logs: {str(e)}")

    # Final summary logging
    logger.info(f"Import completed - Created: {results['created']}, Updated: {results['updated']}, Skipped: {results['skipped']}, Errors: {len(results['errors'])}")
    if results['errors']:
        logger.error(f"First few errors: {results['errors'][:3]}")

    return results


def process_ps_record(row, row_num, field_choices, append_options, choice_key):
    """Process a PS record with user choices"""
    try:
        # Helper function to get case-insensitive field value
        def get_field_ci(field_name):
            # Try exact match first
            if field_name in row:
                return row[field_name].strip()
            # Try case-insensitive match
            for key, value in row.items():
                if key.lower() == field_name.lower():
                    return value.strip()
            return ''
        
        # Build the composite identifier for PS
        author = get_field_ci('Author')
        title = get_field_ci('Title')
        passage_level1_number = get_field_ci('Passage_Level1_Number')
        passage_level2_number = get_field_ci('Passage_Level2_Number')
        passage_level3_number = get_field_ci('Passage_Level3_Number')
        
        # Build the composite identifier
        left_parts = []
        if author:
            left_parts.append(author)
        if title:
            left_parts.append(title)
        right_parts = []
        if passage_level1_number:
            right_parts.append(passage_level1_number)
        if passage_level2_number:
            right_parts.append(passage_level2_number)
        if passage_level3_number:
            right_parts.append(passage_level3_number)
        left = '|'.join(left_parts) if left_parts else ''
        right = '.'.join(right_parts) if right_parts else ''
        composite_name = f"{left}|{right}" if left and right else (left or right)
        logger.info(f"Processing PS record {row_num}: {composite_name}")
        existing = PS.objects.filter(name=composite_name).first()
        
        if existing:
            # Update existing record
            updated = False
            per_field_actions = []
            
            # Handle PS fields (author, title, passage_level1, etc.)
            for field in ['title', 'passage_level1', 'passage_level1_number', 'passage_level2', 'passage_level2_number', 'passage_level3', 'passage_level3_number', 'content_text', 'source', 'lang']:
                field_action_key = f"{choice_key}_{field}_action"
                if field_action_key in field_choices:
                    action = field_choices[field_action_key]
                    new_value = get_field_ci(field) or ''
                    current_value = getattr(existing, field) or ''
                    
                    if action == 'overwrite':
                        setattr(existing, field, new_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'overwrite'})
                    elif action == 'append':
                        # Handle append with configurable options
                        append_config = append_options.get(choice_key, {}).get(field, {})
                        import_service = EnhancedImportService()
                        combined_value = import_service.append_with_options(
                            current_value, new_value, append_config
                        )
                        setattr(existing, field, combined_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'append'})
                    # 'skip' action does nothing
                else:
                    # Explicitly skipped or no instruction
                    per_field_actions.append({'field': field, 'action': 'skip'})
            
            # Handle PS2 fields (editions, commentaries, translations)
            from core.models import PS2
            ps2, _created = PS2.objects.get_or_create(author=existing.author)
            ps2_updated = False
            
            for field in ['editions', 'commentaries', 'translations']:
                field_action_key = f"{choice_key}_{field}_action"
                if field_action_key in field_choices:
                    action = field_choices[field_action_key]
                    new_value = get_field_ci(field) or ''
                    current_value = getattr(ps2, field) or ''
                    
                    if action == 'overwrite':
                        setattr(ps2, field, new_value)
                        ps2_updated = True
                        per_field_actions.append({'field': field, 'action': 'overwrite'})
                    elif action == 'append':
                        # Handle append with configurable options
                        append_config = append_options.get(choice_key, {}).get(field, {})
                        import_service = EnhancedImportService()
                        combined_value = import_service.append_with_options(
                            current_value, new_value, append_config
                        )
                        setattr(ps2, field, combined_value)
                        ps2_updated = True
                        per_field_actions.append({'field': field, 'action': 'append'})
                    # 'skip' action does nothing
                else:
                    # Explicitly skipped or no instruction
                    per_field_actions.append({'field': field, 'action': 'skip'})
            
            if ps2_updated:
                ps2.save()
            
            if updated:
                existing.save()
                return {'success': True, 'action': 'updated', 'log': {'row': row_num, 'name': composite_name, 'model': 'ps', 'fields': per_field_actions}}
            else:
                return {'success': True, 'action': 'skipped', 'log': {'row': row_num, 'name': composite_name, 'model': 'ps', 'fields': per_field_actions}}
        else:
            # Create new PS record with new field structure
            logger.info(f"Creating new PS record: {composite_name}")
            ps = PS(
                author=get_field_ci('Author') or '',
                title=get_field_ci('Title') or '',
                passage_level1=get_field_ci('Passage_Level1') or '',
                passage_level1_number=get_field_ci('Passage_Level1_Number') or '',
                passage_level2=get_field_ci('Passage_Level2') or '',
                passage_level2_number=get_field_ci('Passage_Level2_Number') or '',
                passage_level3=get_field_ci('Passage_Level3') or '',
                passage_level3_number=get_field_ci('Passage_Level3_Number') or '',
                content_text=get_field_ci('Content_Text') or '',
                source=get_field_ci('Source') or '',
                lang=get_field_ci('lang') or ''
            )
            ps.save()

            # Create or update PS2 for editions/commentaries/translations
            editions_val = get_field_ci('editions') or ''
            commentaries_val = get_field_ci('commentaries') or ''
            translations_val = get_field_ci('translations') or ''
            if editions_val or commentaries_val or translations_val:
                from core.models import PS2
                ps2, _created = PS2.objects.get_or_create(name=ps.name)
                # Preserve existing when CSV lacks value; otherwise set provided
                if editions_val:
                    ps2.editions = editions_val
                if commentaries_val:
                    ps2.commentaries = commentaries_val
                if translations_val:
                    ps2.translations = translations_val
                ps2.save()

            logger.info(f"Successfully created PS record: {ps.id} - {ps.name}")
            return {'success': True, 'action': 'created', 'log': {'row': row_num, 'name': composite_name, 'model': 'ps', 'fields': [{'field': 'title', 'action': 'set' if get_field_ci('Title') else 'skip'}, {'field': 'content_text', 'action': 'set' if get_field_ci('Content_Text') else 'skip'}, {'field': 'editions', 'action': 'set' if get_field_ci('editions') else 'skip'}, {'field': 'commentaries', 'action': 'set' if get_field_ci('commentaries') else 'skip'}, {'field': 'translations', 'action': 'set' if get_field_ci('translations') else 'skip'}]}}
            
    except Exception as e:
        return {'success': False, 'error': str(e)}


def process_tag_record(row, row_num, field_choices, append_options, choice_key):
    """Process a Tag record with user choices"""
    try:
        # Helper function to get case-insensitive field value
        def get_field_ci(field_name):
            # Try exact match first
            if field_name in row:
                return row[field_name].strip()
            # Try case-insensitive match
            for key, value in row.items():
                if key.lower() == field_name.lower():
                    return value.strip()
            return ''
        
        existing = Tag.objects.filter(code=get_field_ci('code')).first()
        
        if existing:
            # Update existing record
            updated = False
            per_field_actions = []
            
            for field in ['name', 'fileable_under', 'rgb', 'url']:
                field_action_key = f"{choice_key}_{field}_action"
                if field_action_key in field_choices:
                    action = field_choices[field_action_key]
                    new_value = get_field_ci(field) or ''
                    current_value = getattr(existing, field) or ''
                    
                    if action == 'overwrite':
                        setattr(existing, field, new_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'overwrite'})
                    elif action == 'append':
                        # Handle append with configurable options
                        append_config = append_options.get(choice_key, {}).get(field, {})
                        import_service = EnhancedImportService()
                        combined_value = import_service.append_with_options(
                            current_value, new_value, append_config
                        )
                        setattr(existing, field, combined_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'append'})
                    # 'skip' action does nothing
                else:
                    per_field_actions.append({'field': field, 'action': 'skip'})
            
            if updated:
                existing.save()
                return {'success': True, 'action': 'updated', 'log': {'row': row_num, 'code': row.get('code'), 'model': 'tag', 'fields': per_field_actions}}
            else:
                return {'success': True, 'action': 'skipped', 'log': {'row': row_num, 'code': row.get('code'), 'model': 'tag', 'fields': per_field_actions}}
        else:
            # Create new record
            tag = Tag(
                code=get_field_ci('code'),
                name=get_field_ci('name') or '',
                fileable_under=get_field_ci('fileable_under') or '',
                rgb=get_field_ci('rgb') or '',
                url=get_field_ci('url') or ''
            )
            tag.save()
            return {'success': True, 'action': 'created', 'log': {'row': row_num, 'code': get_field_ci('code'), 'model': 'tag', 'fields': [{'field': 'name', 'action': 'set' if get_field_ci('name') else 'skip'}, {'field': 'fileable_under', 'action': 'set' if get_field_ci('fileable_under') else 'skip'}, {'field': 'rgb', 'action': 'set' if get_field_ci('rgb') else 'skip'}, {'field': 'url', 'action': 'set' if get_field_ci('url') else 'skip'}]}}
            
    except Exception as e:
        return {'success': False, 'error': str(e)}


def process_qu_record(row, row_num, field_choices, append_options, choice_key):
    """Process a QU record with user choices"""
    try:
        # Helper function to get case-insensitive field value
        def get_field_ci(field_name):
            # Try exact match first
            if field_name in row:
                return row[field_name].strip()
            # Try case-insensitive match
            for key, value in row.items():
                if key.lower() == field_name.lower():
                    return value.strip()
            return ''
        
        existing = QU.objects.filter(name=get_field_ci('name')).first()
        
        if existing:
            # Update existing record
            updated = False
            per_field_actions = []
            
            for field in ['name', 'answer']:
                field_action_key = f"{choice_key}_{field}_action"
                if field_action_key in field_choices:
                    action = field_choices[field_action_key]
                    new_value = get_field_ci(field) or ''
                    current_value = getattr(existing, field) or ''
                    
                    if action == 'overwrite':
                        setattr(existing, field, new_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'overwrite'})
                    elif action == 'append':
                        # Handle append with configurable options
                        append_config = append_options.get(choice_key, {}).get(field, {})
                        import_service = EnhancedImportService()
                        combined_value = import_service.append_with_options(
                            current_value, new_value, append_config
                        )
                        setattr(existing, field, combined_value)
                        updated = True
                        per_field_actions.append({'field': field, 'action': 'append'})
                    # 'skip' action does nothing
                else:
                    per_field_actions.append({'field': field, 'action': 'skip'})
            
            if updated:
                existing.save()
                return {'success': True, 'action': 'updated', 'log': {'row': row_num, 'name': get_field_ci('name'), 'model': 'qu', 'fields': per_field_actions}}
            else:
                return {'success': True, 'action': 'skipped', 'log': {'row': row_num, 'name': get_field_ci('name'), 'model': 'qu', 'fields': per_field_actions}}
        else:
            # Create new record
            qu = QU(
                name=get_field_ci('name'),
                answer=get_field_ci('answer') or ''
            )
            qu.save()
            return {'success': True, 'action': 'created', 'log': {'row': row_num, 'name': get_field_ci('name'), 'model': 'qu', 'fields': [{'field': 'answer', 'action': 'set' if get_field_ci('answer') else 'skip'}]}}
            
    except Exception as e:
        return {'success': False, 'error': str(e)}


def append_with_toggle_headers(existing_content, new_content, append_config):
    """Append new content with toggle headers at specified position"""
    import re
    
    if not new_content.strip():
        return existing_content
    
    # Get append configuration
    new_header = append_config.get('new_header', '')
    position = append_config.get('position', 'end')
    
    if not new_header.strip():
        # If no header specified, just append at the end
        if existing_content.strip():
            return f"{existing_content}\n{new_content}"
        else:
            return new_content
    
    # Create the new content with header
    header_content = f"#{new_header}:{new_content}"
    
    if not existing_content.strip():
        return header_content
    
    if position == 'end':
        return f"{existing_content}{header_content}"
    
    # Parse existing content to find headers
    headers = re.findall(r'#([^:]+):', existing_content)
    
    if position == 'before':
        before_header = append_config.get('before_header_contains', '')
        if before_header:
            for header in headers:
                if before_header.lower() in header.lower():
                    # Insert before this header
                    pattern = f"#{re.escape(header)}:"
                    return re.sub(pattern, f"{header_content}#{header}:", existing_content)
    
    elif position == 'after':
        after_header = append_config.get('after_header_contains', '')
        if after_header:
            for header in headers:
                if after_header.lower() in header.lower():
                    # Insert after this header
                    pattern = f"#{re.escape(header)}:([^#]*)"
                    return re.sub(pattern, f"#{header}:\\1{header_content}", existing_content)
    
    elif position == 'between':
        before_header = append_config.get('before_header_contains', '')
        after_header = append_config.get('after_header_contains', '')
        if before_header and after_header:
            # Find the position between the two headers
            before_pattern = f"#{re.escape(before_header)}:([^#]*)"
            after_pattern = f"#{re.escape(after_header)}:"
            
            # This is a simplified implementation - in practice, you'd need more sophisticated parsing
            # For now, just insert after the first header found
            for header in headers:
                if before_header.lower() in header.lower():
                    pattern = f"#{re.escape(header)}:([^#]*)"
                    return re.sub(pattern, f"#{header}:\\1{header_content}", existing_content)
    
    # Fallback: append at the end
    return f"{existing_content}{header_content}"


def handle_file_upload_request(request):
    """Handle persistent file upload request"""
    try:
        files = request.FILES.getlist('files')
        if not files:
            return JsonResponse({
                'success': False,
                'error': 'No files uploaded'
            })
        
        # Generate session ID
        session_id = str(uuid.uuid4())
        
        # Save files to persistent directory
        import_service = EnhancedImportService()
        result = import_service.save_uploaded_files(files, session_id)
        
        if result['file_count'] > 0:
            # Store session info in request session
            request.session['uploaded_files_dir'] = result['session_dir']
            request.session['uploaded_files'] = [f['name'] for f in result['files']]
            request.session['upload_session_id'] = session_id
            
            # Log the upload
            ImportExportLog.objects.create(
                user=request.user,
                action='file_upload',
                status='success',
                message=f'Files uploaded successfully: {", ".join(request.session["uploaded_files"])}',
                details=f'Session ID: {session_id}, Files: {result["file_count"]}'
            )
            
            return JsonResponse({
                'success': True,
                'session_id': session_id,
                'files': result['files'],
                'file_count': result['file_count'],
                'message': f'Successfully uploaded {result["file_count"]} files'
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'No valid CSV files found'
            })
            
    except Exception as e:
        logger.error(f"File upload failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_get_session_files_request(request):
    """Handle request to get session files"""
    try:
        session_id = request.POST.get('session_id') or request.session.get('upload_session_id')
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'No session ID provided'
            })
        
        import_service = EnhancedImportService()
        files = import_service.get_session_files(session_id)
        
        return JsonResponse({
            'success': True,
            'files': files,
            'file_count': len(files)
        })
        
    except Exception as e:
        logger.error(f"Get session files failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_multiple_files_request(request):
    """Handle multiple files batch processing request"""
    try:
        session_id = request.POST.get('session_id') or request.session.get('upload_session_id')
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'No session ID provided'
            })
        
        # Get import options
        options = {
            'duplicate_strategy': request.POST.get('duplicate_strategy', 'skip'),
            'transformations': json.loads(request.POST.get('transformations', '[]')),
            'validation_rules': json.loads(request.POST.get('validation_rules', '{}')),
            'append_mode': request.POST.get('append_mode', 'simple')  # simple or toggle_headers
        }
        
        import_service = EnhancedImportService()
        result = import_service.process_multiple_files(session_id, options)
        
        if result['success']:
            # Create import session record
            import_session = ImportSession.objects.create(
                import_id=str(uuid.uuid4()),
                model_name='multiple',
                file_name=f"Batch import ({result['results']['total_files_processed']} files)",
                file_size=0,
                total_records=sum(
                    result['results'][model]['created'] + 
                    result['results'][model]['updated'] + 
                    result['results'][model]['skipped']
                    for model in ['ps', 'tag', 'qu']
                ),
                created_by=request.user
            )
            
            return JsonResponse({
                'success': True,
                'results': result['results'],
                'import_session_id': import_session.id
            })
        else:
            return JsonResponse(result)
            
    except Exception as e:
        logger.error(f"Multiple files processing failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def handle_cleanup_session_request(request):
    """Handle session cleanup request"""
    try:
        session_id = request.POST.get('session_id') or request.session.get('upload_session_id')
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'No session ID provided'
            })
        
        import_service = EnhancedImportService()
        import_service.cleanup_session_files(session_id)
        
        # Clear session data
        if 'upload_session_id' in request.session:
            del request.session['upload_session_id']
        if 'uploaded_files_dir' in request.session:
            del request.session['uploaded_files_dir']
        if 'uploaded_files' in request.session:
            del request.session['uploaded_files']
        
        return JsonResponse({
            'success': True,
            'message': 'Session cleaned up successfully'
        })
        
    except Exception as e:
        logger.error(f"Session cleanup failed: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })
