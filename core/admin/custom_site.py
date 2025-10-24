from django.contrib import admin
from django.urls import path
from django.template.response import TemplateResponse
from django.shortcuts import redirect

# Import modular views
from .views.backup_views import (
    create_manual_backup_view,
    restore_backup_view,
    delete_backup_view
)
from .views.import_export_views import (
    import_export_tools_view,
    export_csv_view,
    export_csv_upload_view,
    export_columns_view,
    import_columns_view,
    export_columns_upload_view,
    export_without_hyperlinks_upload_view,
    download_csv_view
)
from .views.enhanced_import_views import (
    enhanced_import_view,
    import_progress_view,
    ImportProgressAPIView,
    import_templates_view,
    import_analytics_view
)
from .views.tag_views import (
    tag_options_view,
    create_tag_view,
    tag_visualization_view,
    get_tag_visualization_data,
    cleanup_duplicate_tags_view
)
from .views.batch_tag_views import (
    batch_tag_view,
    batch_tag_preview_view,
    batch_tag_add_view,
    batch_tag_remove_preview_view,
    batch_tag_remove_view,
    batch_tag_tokenize_view,
    batch_tag_progress_view,
    batch_tag_progress_stream_view,
    batch_tag_multiple_batch_view,
    batch_tag_text_filters_view,
    batch_tag_undo_list_view,
    batch_tag_undo_view,
    batch_tag_redo_view,
    batch_tag_stop_view,
)
from .views.morpheus_tokenize_views import (
    morpheus_greek_tokenize_view,
    morpheus_latin_tokenize_view,
    morpheus_status_view,
)
from .views.disambiguation_views import (
    get_ambiguous_annotations_view,
    disambiguate_annotation_view,
    batch_disambiguate_view,
    disambiguation_stats_view,
)
from .views.user_profile_views import (
    user_profile_view,
    update_user_profile,
    user_annotations_api,
    invalidate_user_cache,
)
from .views.disambiguator_views import (
    disambiguator_view,
    disambiguator_api,
    update_annotation,
    ps_preview_api,
    tag_preview_api,
)
from .views.hyperlink_views import (
    hyperlink_options_view,
    detect_broken_hyperlinks_view,
    fix_hyperlinks_view,
    validate_url_view,
    extract_hyperlinks_view,
    fix_z_index_view
)
from .views.sync_views import (
    ps_ps2_sync_status,
    sync_ps_to_ps2,
    cleanup_orphaned_ps2
)
from .views.import_log_views import (
    import_log_list_view,
    import_log_detail_view,
    import_log_api_view
)


class CustomAdminSite(admin.AdminSite):
    """Custom admin site using service layer and modular views"""
    
    site_header = 'Malaf'
    site_title = 'Malaf Admin'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Register models after initialization to avoid circular imports
        self.register_models()
    
    def register_models(self):
        """Register all models with their admin classes"""
        # Import models and admin classes here to avoid circular imports
        from core.models import PS, PS2, Tag, QU, ImportExportLog, BatchTagLog, BatchTagCommandLog, BatchTagUndoLog, UserFavorite, UserProfile
        from django.contrib.auth import get_user_model
        from django.contrib.auth.admin import UserAdmin
        from .ps.admin import PSAdmin
        from .ps2.admin import PS2Admin
        from .tag.admin import TagAdmin
        from .qu.admin import QUAdmin
        from .import_export.admin import ImportExportLogAdmin
        from .batch_tag.admin import BatchTagLogAdmin, BatchTagCommandLogAdmin, BatchTagUndoLogAdmin
        from .favorites.admin import UserFavoriteAdmin
        from .user_profile.admin import CustomUserAdmin, UserProfileAdmin
        # TagChangeLogAdmin removed - legacy functionality

        # Register models with custom admin site
        User = get_user_model()
        self.register(User, CustomUserAdmin)
        self.register(PS, PSAdmin)
        self.register(PS2, PS2Admin)
        self.register(Tag, TagAdmin)
        self.register(QU, QUAdmin)
        self.register(ImportExportLog, ImportExportLogAdmin)
        self.register(BatchTagLog, BatchTagLogAdmin)
        self.register(BatchTagCommandLog, BatchTagCommandLogAdmin)
        self.register(BatchTagUndoLog, BatchTagUndoLogAdmin)
        self.register(UserFavorite, UserFavoriteAdmin)
        self.register(UserProfile, UserProfileAdmin)
        # TagChangeLog registration removed - legacy functionality
    
    def index(self, request, extra_context=None):
        """Display the main admin index page with our custom template."""
        context = {
            **self.each_context(request),
            **(extra_context or {}),
        }
        
        request.current_app = self.name
        
        return TemplateResponse(
            request,
            'admin/custom_index.html',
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
        
        context['extra_js'] = ''
        
        return context

    def get_ps_admin(self):
        """Get the PS admin instance for use in URL patterns"""
        from .ps.admin import PSAdmin
        from core.models import PS
        return PSAdmin(PS, self)

    def get_urls(self):
        """Define custom URLs for the admin site"""
        urls = super().get_urls()
        
        # Define custom URL patterns using modular views
        custom_urls = [
            # Backup URLs
            path('create-backup/', self.admin_view(create_manual_backup_view), name='create_backup'),
            path('restore-backup/<str:backup_filename>/', self.admin_view(restore_backup_view), name='restore_backup'),
            path('delete-backup/<str:backup_filename>/', self.admin_view(delete_backup_view), name='delete_backup'),
            
            # Import/Export URLs
            path('import-export-tools/', self.admin_view(import_export_tools_view), name='import_export_tools'),
            path('enhanced-import/', self.admin_view(enhanced_import_view), name='enhanced_import'),
            path('enhanced-import-progress/<str:import_id>/', self.admin_view(import_progress_view), name='import_progress'),
            path('import-progress-api/<str:import_id>/', self.admin_view(ImportProgressAPIView.as_view()), name='import_progress_api'),
            path('import-templates/', self.admin_view(import_templates_view), name='import_templates'),
            path('import-analytics/', self.admin_view(import_analytics_view), name='import_analytics'),
            
            # Import Log URLs
            path('import-logs/', self.admin_view(import_log_list_view), name='import_log_list'),
            path('import-logs/<str:import_id>/', self.admin_view(import_log_detail_view), name='import_log_detail'),
            path('api/import-logs/<str:import_id>/', self.admin_view(import_log_api_view), name='import_log_api'),
            path('export-csv/', self.admin_view(export_csv_view), name='export_csv'),
            path('export-csv-upload/', self.admin_view(export_csv_upload_view), name='export_csv_upload'),
            path('enhanced-export/', self.admin_view(self.enhanced_export_view), name='enhanced_export'),
            # Legacy import redirects to enhanced import
            path('import-interactive-upload/', self.admin_view(self.legacy_import_redirect), name='import_interactive_upload'),
            path('import-interactive/', self.admin_view(self.legacy_import_interactive_redirect), name='import_interactive'),
            path('export-columns/', self.admin_view(export_columns_view), name='export_columns'),
            path('import-columns/', self.admin_view(import_columns_view), name='import_columns'),
            path('export-columns-upload/', self.admin_view(export_columns_upload_view), name='export_columns_upload'),
            path('export-without-hyperlinks-upload/', self.admin_view(export_without_hyperlinks_upload_view), name='export_without_hyperlinks_upload'),
            path('export-without-hyperlinks/', self.admin_view(self.export_without_hyperlinks_view), name='export_without_hyperlinks'),
            path('download-csv/<str:model_name>/', self.admin_view(download_csv_view), name='download_csv'),
            path('create-record/', self.admin_view(self.create_record_view), name='create_record'),
            
            # Sync URLs
            path('ps-ps2-sync-status/', self.admin_view(ps_ps2_sync_status), name='ps_ps2_sync_status'),
            path('ps-ps2-sync/', self.admin_view(sync_ps_to_ps2), name='ps_ps2_sync'),
            path('ps-ps2-cleanup/', self.admin_view(cleanup_orphaned_ps2), name='ps_ps2_cleanup'),
            
            # Hyperlink search URL
            path('core/ps/search-by-hyperlink/', self.admin_view(self.get_ps_admin().search_by_hyperlink), name='core_ps_search_by_hyperlink'),
            
            # Tag URLs
            path('tag-options/', self.admin_view(tag_options_view), name='tag_options'),
            path('create-tag/', self.admin_view(create_tag_view), name='create_tag'),
            path('tag-visualization/', self.admin_view(tag_visualization_view), name='tag_visualization'),
            path('api/tag-visualization-data/', self.admin_view(get_tag_visualization_data), name='tag_visualization_data'),
            path('cleanup-duplicate-tags/', self.admin_view(cleanup_duplicate_tags_view), name='cleanup_duplicate_tags'),
            
            # Auto Tag URLs (renamed from batch-tag)
            path('auto/', self.admin_view(batch_tag_view), name='auto_tag'),
            path('auto/preview/', self.admin_view(batch_tag_preview_view), name='auto_tag_preview'),
            path('auto/add/', self.admin_view(batch_tag_add_view), name='auto_tag_add'),
            path('auto/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='auto_tag_remove_preview'),
            path('auto/remove/', self.admin_view(batch_tag_remove_view), name='auto_tag_remove'),
            path('auto/tokenize/', self.admin_view(batch_tag_tokenize_view), name='auto_tag_tokenize'),
            path('auto/tokenize-greek/', self.admin_view(morpheus_greek_tokenize_view), name='auto_tag_tokenize_greek'),
            path('auto/tokenize-latin/', self.admin_view(morpheus_latin_tokenize_view), name='auto_tag_tokenize_latin'),
            path('auto/morpheus-status/', self.admin_view(morpheus_status_view), name='morpheus_status'),
            
            # Disambiguation URLs
            path('disambiguation/ambiguous/', self.admin_view(get_ambiguous_annotations_view), name='get_ambiguous_annotations'),
            path('disambiguation/disambiguate/', self.admin_view(disambiguate_annotation_view), name='disambiguate_annotation'),
            path('disambiguation/batch-disambiguate/', self.admin_view(batch_disambiguate_view), name='batch_disambiguate'),
            path('disambiguation/stats/', self.admin_view(disambiguation_stats_view), name='disambiguation_stats'),
            path('auto/progress/<str:operation_id>/', self.admin_view(batch_tag_progress_view), name='auto_tag_progress'),
            path('auto/progress-stream/<str:operation_id>/', self.admin_view(batch_tag_progress_stream_view), name='auto_tag_progress_stream'),
            path('auto/stop/', self.admin_view(batch_tag_stop_view), name='auto_tag_stop'),
            path('auto/multiple-batch/', self.admin_view(batch_tag_multiple_batch_view), name='auto_tag_multiple_batch'),
            path('auto/text-filters/', self.admin_view(batch_tag_text_filters_view), name='auto_tag_text_filters'),
            path('auto/undo-list/', self.admin_view(batch_tag_undo_list_view), name='auto_tag_undo_list'),
            path('auto/undo/', self.admin_view(batch_tag_undo_view), name='auto_tag_undo'),
            path('auto/redo/', self.admin_view(batch_tag_redo_view), name='auto_tag_redo'),
            
            # Semi Tag URLs (single-batch operations)
            path('semi/', self.admin_view(batch_tag_view), name='semi_tag'),
            path('semi/preview/', self.admin_view(batch_tag_preview_view), name='semi_tag_preview'),
            path('semi/add/', self.admin_view(batch_tag_add_view), name='semi_tag_add'),
            path('semi/remove-preview/', self.admin_view(batch_tag_remove_preview_view), name='semi_tag_remove_preview'),
            path('semi/remove/', self.admin_view(batch_tag_remove_view), name='semi_tag_remove'),
            path('semi/tokenize/', self.admin_view(batch_tag_tokenize_view), name='semi_tag_tokenize'),
            path('semi/tokenize-greek/', self.admin_view(morpheus_greek_tokenize_view), name='semi_tag_tokenize_greek'),
            path('semi/tokenize-latin/', self.admin_view(morpheus_latin_tokenize_view), name='semi_tag_tokenize_latin'),
            path('semi/progress/<str:operation_id>/', self.admin_view(batch_tag_progress_view), name='semi_tag_progress'),
            path('semi/progress-stream/<str:operation_id>/', self.admin_view(batch_tag_progress_stream_view), name='semi_tag_progress_stream'),
            path('semi/stop/', self.admin_view(batch_tag_stop_view), name='semi_tag_stop'),
            path('semi/text-filters/', self.admin_view(batch_tag_text_filters_view), name='semi_tag_text_filters'),
            path('semi/undo-list/', self.admin_view(batch_tag_undo_list_view), name='semi_tag_undo_list'),
            path('semi/undo/', self.admin_view(batch_tag_undo_view), name='semi_tag_undo'),
            # Dedicated Batch Remove page (separate from semi page)
            path('semi-remove/', self.admin_view(self.batch_tag_remove_page_view), name='semi_tag_remove_page'),
            path('interactive-tagging/', self.admin_view(self.interactive_tagging_view), name='interactive_tagging'),
            path('apply-interactive-changes/', self.admin_view(self.apply_interactive_changes), name='apply_interactive_changes'),
            
            # Hyperlink URLs
            path('hyperlink-options/', self.admin_view(hyperlink_options_view), name='hyperlink_options'),
            path('detect-broken-hyperlinks/', self.admin_view(detect_broken_hyperlinks_view), name='detect_broken_hyperlinks'),
            path('fix-hyperlinks/', self.admin_view(fix_hyperlinks_view), name='fix_hyperlinks'),
            path('validate-url/', self.admin_view(validate_url_view), name='validate_url'),
            path('extract-hyperlinks/', self.admin_view(extract_hyperlinks_view), name='extract_hyperlinks'),
            path('fix-z-index/', self.admin_view(fix_z_index_view), name='fix_z_index'),
            
            # User Profile URLs
            path('user-profile/', self.admin_view(user_profile_view), name='user_profile'),
            path('update-user-profile/', self.admin_view(update_user_profile), name='update_user_profile'),
            path('invalidate-user-cache/', self.admin_view(invalidate_user_cache), name='invalidate_user_cache'),
            path('user-annotations-api/', self.admin_view(user_annotations_api), name='user_annotations_api'),
            
            # Disambiguator URLs
            path('disambiguator/', self.admin_view(disambiguator_view), name='disambiguator'),
            path('disambiguator-api/', self.admin_view(disambiguator_api), name='disambiguator_api'),
            path('disambiguator/update/<int:annotation_id>/', self.admin_view(update_annotation), name='update_annotation'),
            path('disambiguator/ps-preview/<int:ps_id>/', self.admin_view(ps_preview_api), name='ps_preview_api'),
            path('disambiguator/tag-preview/<int:tag_id>/', self.admin_view(tag_preview_api), name='tag_preview_api'),
            
            # Logout - handled by overriding logout method below
        ]
        
        # Filter out the catch-all pattern and place custom URLs before it
        filtered_urls = []
        catch_all_pattern = None
        
        for url in urls:
            if hasattr(url, 'pattern') and str(url.pattern) == '(?P<url>.*)$':
                catch_all_pattern = url
            else:
                filtered_urls.append(url)
        
        # Combine URLs: default admin URLs + custom URLs + catch-all pattern
        final_urls = filtered_urls + custom_urls
        if catch_all_pattern:
            final_urls.append(catch_all_pattern)
        
        return final_urls

    def batch_tag_remove_page_view(self, request):
        """Dedicated page to perform batch remove operations only."""
        from django.shortcuts import render
        from core.models import Tag, PS, UnifiedAnnotation
        from django.utils import timezone

        available_tags = Tag.objects.all().order_by('name')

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
    
    def legacy_import_redirect(self, request):
        """Redirect legacy import URLs to enhanced import system"""
        from django.contrib import messages
        from django.shortcuts import redirect
        
        messages.info(request, 'Legacy import system has been replaced with the enhanced import system. Redirecting...')
        return redirect('admin:enhanced_import')

    def legacy_import_interactive_redirect(self, request):
        """Redirect legacy interactive import to enhanced import system"""
        from django.contrib import messages
        from django.shortcuts import redirect
        
        messages.info(request, 'Legacy interactive import has been replaced with the enhanced import system. Redirecting...')
        return redirect('admin:enhanced_import')

    def export_without_hyperlinks_view(self, request):
        """Redirect to import-export-tools page"""
        from django.shortcuts import redirect
        return redirect('admin:import_export_tools')

    def create_record_view(self, request):
        """AJAX view to create a new record"""
        from core.views import create_record_view
        return create_record_view(request)

    def interactive_tagging_view(self, request):
        """Interactive tagging view - placeholder for now"""
        from django.shortcuts import render
        context = {
            **self.each_context(request),
            'site_title': self.site_title,
            'site_header': self.site_header,
        }
        return render(request, 'admin/interactive_tagging.html', context)

    def apply_interactive_changes(self, request):
        """Apply interactive changes - placeholder for now"""
        from django.http import JsonResponse
        return JsonResponse({'success': False, 'error': 'Not implemented in modular version'})

    def logout(self, request, extra_context=None):
        """Override logout to handle both GET and POST requests"""
        from django.contrib.auth import logout
        from django.shortcuts import redirect
        from django.contrib import messages
        
        # Always logout regardless of method
        logout(request)
        
        # Clear any existing messages
        messages.info(request, 'You have been successfully logged out.')
        
        # Redirect to login page
        return redirect('admin:login')

    def perform_enhanced_interactive_import(self, update_choices, field_choices, append_options, request):
        """Perform the enhanced interactive import with append functionality
        
        This method handles the interactive import process with the following features:
        
        1. Model-specific import (PS, Tag, QU)
        2. Duplicate detection and handling
        3. Field-level update choices (overwrite, append, skip)
        4. Advanced append functionality with toggle header positioning
        
        Args:
            update_choices (dict): User choices for handling duplicates
            field_choices (dict): User choices for which fields to update
            append_options (dict): Configuration for append operations including:
                - new_header: The header name for the new content
                - before_header_contains: Text to find in header before insertion
                - after_header_contains: Text to find in header after insertion
                - position: Where to insert ('end', 'before', 'after', 'between')
            request: Django request object
            
        Returns:
            dict: Import results with success status, message, and detailed results
        """
        import csv
        import os
        import re
        from django.conf import settings
        from core.models import ImportExportLog, PS, PS2
        
        user = request.user if request.user.is_authenticated else None
        selected_model = request.session.get('selected_model', 'PS')
        
        try:
            # Determine input directory
            input_dir = 'imports'
            if 'uploaded_files_dir' in request.session:
                input_dir = request.session['uploaded_files_dir']
            
            # Import based on selected model
            results = {
                'created': 0, 
                'updated': 0, 
                'errors': []
            }
            
            # Find the CSV file for the selected model
            csv_file = self.find_latest_csv(input_dir)  # No prefix, find any CSV
            if csv_file and os.path.exists(csv_file):
                if selected_model == 'PS':
                    results = self.import_ps_enhanced(csv_file, update_choices, field_choices, append_options)
                elif selected_model == 'Tag':
                    results = self.import_tag_enhanced(csv_file, update_choices, field_choices, append_options)
                elif selected_model == 'QU':
                    results = self.import_qu_enhanced(csv_file, update_choices, field_choices, append_options)
            
            # Log the import
            total_created = results['created']
            total_updated = results['updated']
            total_errors = len(results['errors'])
            
            msg = f'{selected_model} interactive import completed: {total_created} created, {total_updated} updated, {total_errors} errors'
            
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='success' if total_errors == 0 else 'error',
                message=msg,
                details=f'Results: {results}'
            )
            
            return {
                'success': True,
                'message': msg,
                'results': results
            }
            
        except Exception as e:
            msg = f'{selected_model} interactive import failed: {str(e)}'
            ImportExportLog.objects.create(
                user=user,
                action='interactive_import',
                status='error',
                message=msg,
                details=str(e)
            )
            return {
                'success': False,
                'message': msg,
                'error': str(e)
            }

    def import_ps_enhanced(self, file_path, update_choices, field_choices, append_options):
        """Import PS records with enhanced append functionality"""
        import csv
        from core.models import PS, PS2
        
        result = {'created': 0, 'updated': 0, 'errors': []}
        
        try:
            with open(file_path, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing_ps = PS.objects.filter(name=row['name']).first()
                        existing_ps2 = PS2.objects.filter(name=row['name']).first()
                        
                        if existing_ps:
                            # Handle duplicate based on update_choices
                            choice_key = f"ps_{row_num}"
                            if choice_key in update_choices:
                                choice = update_choices[choice_key]
                                if choice == 'update':
                                    # Update existing PS record
                                    for field in ['content_text', 'translations']:
                                        if field in field_choices.get(choice_key, []):
                                            new_value = row.get(field, '')
                                            if field in append_options.get(choice_key, {}):
                                                # Handle append with toggle headers
                                                append_config = append_options[choice_key][field]
                                                existing_value = getattr(existing_ps, field) or ''
                                                new_value = self.append_with_toggle_headers(
                                                    existing_value, new_value, append_config
                                                )
                                            setattr(existing_ps, field, new_value)
                                    existing_ps.save()
                                    
                                    # Update PS2 record if it exists, or create it
                                    if existing_ps2:
                                        for field in ['editions', 'commentaries']:
                                            if field in field_choices.get(choice_key, []):
                                                new_value = row.get(field, '')
                                                if field in append_options.get(choice_key, {}):
                                                    # Handle append with toggle headers
                                                    append_config = append_options[choice_key][field]
                                                    existing_value = getattr(existing_ps2, field) or ''
                                                    new_value = self.append_with_toggle_headers(
                                                        existing_value, new_value, append_config
                                                    )
                                                setattr(existing_ps2, field, new_value)
                                        existing_ps2.save()
                                    else:
                                        # Create PS2 record
                                        editions = row.get('editions', '')
                                        commentaries = row.get('commentaries', '')
                                        
                                        # Handle append for new PS2 record
                                        if 'editions' in append_options.get(choice_key, {}):
                                            append_config = append_options[choice_key]['editions']
                                            editions = self.append_with_toggle_headers('', editions, append_config)
                                        if 'commentaries' in append_options.get(choice_key, {}):
                                            append_config = append_options[choice_key]['commentaries']
                                            commentaries = self.append_with_toggle_headers('', commentaries, append_config)
                                        
                                        PS2.objects.create(
                                            name=row['name'],
                                            editions=editions,
                                            commentaries=commentaries
                                        )
                                    
                                    result['updated'] += 1
                                elif choice == 'skip':
                                    continue
                                elif choice == 'create':
                                    # Create new record with modified name
                                    new_name = f"{row['name']}_imported_{row_num}"
                                    self.create_ps_records(new_name, row, append_options, choice_key, result)
                            else:
                                # Default: skip
                                continue
                        else:
                            # Create new PS and PS2 records
                            self.create_ps_records(row['name'], row, append_options, f"ps_{row_num}", result)
                            
                    except Exception as e:
                        result['errors'].append(f"Row {row_num}: {str(e)}")
                        
        except Exception as e:
            result['errors'].append(f"File error: {str(e)}")
            
        return result

    def create_ps_records(self, name, row, append_options, choice_key, result):
        """Create new PS and PS2 records"""
        from core.models import PS, PS2
        
        # Prepare field values with append handling
        content_text = row.get('content_text', '')
        translations = row.get('translations', '')
        editions = row.get('editions', '')
        commentaries = row.get('commentaries', '')
        
        # Handle append for new records
        if 'content_text' in append_options.get(choice_key, {}):
            append_config = append_options[choice_key]['content_text']
            content_text = self.append_with_toggle_headers('', content_text, append_config)
        if 'translations' in append_options.get(choice_key, {}):
            append_config = append_options[choice_key]['translations']
            translations = self.append_with_toggle_headers('', translations, append_config)
        if 'editions' in append_options.get(choice_key, {}):
            append_config = append_options[choice_key]['editions']
            editions = self.append_with_toggle_headers('', editions, append_config)
        if 'commentaries' in append_options.get(choice_key, {}):
            append_config = append_options[choice_key]['commentaries']
            commentaries = self.append_with_toggle_headers('', commentaries, append_config)
        
        # Create PS record
        PS.objects.create(
            name=name,
            content_text=content_text,
            translations=translations
        )
        
        # Create PS2 record
        PS2.objects.create(
            name=name,
            editions=editions,
            commentaries=commentaries
        )
        
        result['created'] += 1

    def append_with_toggle_headers(self, existing_content, new_content, append_config):
        """Append new content with toggle headers at specified position"""
        import re
        
        if not new_content.strip():
            return existing_content
        
        # Extract configuration
        new_header = append_config.get('new_header', '')
        before_header_contains = append_config.get('before_header_contains', '')
        after_header_contains = append_config.get('after_header_contains', '')
        
        # Format new content with header
        formatted_new_content = f"#{new_header}:{new_content}"
        
        if not existing_content.strip():
            # If no existing content, just return the new content
            return formatted_new_content
        
        if not before_header_contains and not after_header_contains:
            # If no positioning specified, append to the end
            return existing_content + formatted_new_content
        
        # Find the position to insert
        insert_position = None
        
        if before_header_contains and after_header_contains:
            # Insert between two headers
            # Find the after_header_contains first
            after_pattern = r'#([^:]*' + re.escape(after_header_contains) + r'[^:]*):'
            after_match = re.search(after_pattern, existing_content)
            if after_match:
                insert_position = after_match.start()
        elif before_header_contains:
            # Insert before the specified header
            before_pattern = r'#([^:]*' + re.escape(before_header_contains) + r'[^:]*):'
            before_match = re.search(before_pattern, existing_content)
            if before_match:
                insert_position = before_match.start()
        elif after_header_contains:
            # Insert after the specified header
            after_pattern = r'#([^:]*' + re.escape(after_header_contains) + r'[^:]*):'
            after_match = re.search(after_pattern, existing_content)
            if after_match:
                # Find the end of this section (next # or end of string)
                section_start = after_match.start()
                section_end = existing_content.find('#', section_start + 1)
                if section_end == -1:
                    section_end = len(existing_content)
                else:
                    # Find the end of the current section content
                    content_end = existing_content.find('#', section_start + 1)
                    if content_end != -1:
                        section_end = content_end
                    else:
                        section_end = len(existing_content)
                insert_position = section_end
        
        if insert_position is not None:
            # Insert the new content at the specified position
            return existing_content[:insert_position] + formatted_new_content + existing_content[insert_position:]
        else:
            # If position not found, append to the end
            return existing_content + formatted_new_content

    def import_tag_enhanced(self, file_path, update_choices, field_choices, append_options):
        """Import Tag records with enhanced append functionality"""
        import csv
        from core.models import Tag
        
        result = {'created': 0, 'updated': 0, 'errors': []}
        
        try:
            with open(file_path, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = Tag.objects.filter(code=row['code']).first()
                        
                        if existing:
                            # Handle duplicate based on update_choices
                            choice_key = f"tag_{row_num}"
                            if choice_key in update_choices:
                                choice = update_choices[choice_key]
                                if choice == 'update':
                                    # Update existing record
                                    for field in ['name', 'fileable_under', 'rgb', 'url']:
                                        if field in field_choices.get(choice_key, []):
                                            new_value = row.get(field, '')
                                            if field in append_options.get(choice_key, {}):
                                                # Handle append with toggle headers
                                                append_config = append_options[choice_key][field]
                                                existing_value = getattr(existing, field) or ''
                                                new_value = self.append_with_toggle_headers(
                                                    existing_value, new_value, append_config
                                                )
                                            setattr(existing, field, new_value)
                                    existing.save()
                                    result['updated'] += 1
                                elif choice == 'skip':
                                    continue
                                elif choice == 'create':
                                    # Create new record with modified code
                                    new_code = f"{row['code']}_imported_{row_num}"
                                    Tag.objects.create(
                                        code=new_code,
                                        name=row.get('name', ''),
                                        fileable_under=row.get('fileable_under', ''),
                                        rgb=row.get('rgb', ''),
                                        url=row.get('url', '')
                                    )
                                    result['created'] += 1
                            else:
                                # Default: skip
                                continue
                        else:
                            # Create new record
                            Tag.objects.create(
                                code=row['code'],
                                name=row.get('name', ''),
                                fileable_under=row.get('fileable_under', ''),
                                rgb=row.get('rgb', ''),
                                url=row.get('url', '')
                            )
                            result['created'] += 1
                            
                    except Exception as e:
                        result['errors'].append(f"Row {row_num}: {str(e)}")
                        
        except Exception as e:
            result['errors'].append(f"File error: {str(e)}")
            
        return result

    def import_qu_enhanced(self, file_path, update_choices, field_choices, append_options):
        """Import QU records with enhanced append functionality"""
        import csv
        from core.models import QU
        
        result = {'created': 0, 'updated': 0, 'errors': []}
        
        try:
            with open(file_path, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        existing = QU.objects.filter(name=row['name']).first()
                        
                        if existing:
                            # Handle duplicate based on update_choices
                            choice_key = f"qu_{row_num}"
                            if choice_key in update_choices:
                                choice = update_choices[choice_key]
                                if choice == 'update':
                                    # Update existing record
                                    if 'answer' in field_choices.get(choice_key, []):
                                        new_value = row.get('answer', '')
                                        if 'answer' in append_options.get(choice_key, {}):
                                            # Handle append with toggle headers
                                            append_config = append_options[choice_key]['answer']
                                            existing_value = existing.answer or ''
                                            new_value = self.append_with_toggle_headers(
                                                existing_value, new_value, append_config
                                            )
                                        existing.answer = new_value
                                        existing.save()
                                    result['updated'] += 1
                                elif choice == 'skip':
                                    continue
                                elif choice == 'create':
                                    # Create new record with modified name
                                    new_name = f"{row['name']}_imported_{row_num}"
                                    QU.objects.create(
                                        name=new_name,
                                        answer=row.get('answer', '')
                                    )
                                    result['created'] += 1
                            else:
                                # Default: skip
                                continue
                        else:
                            # Create new record
                            QU.objects.create(
                                name=row['name'],
                                answer=row.get('answer', '')
                            )
                            result['created'] += 1
                            
                    except Exception as e:
                        result['errors'].append(f"Row {row_num}: {str(e)}")
                        
        except Exception as e:
            result['errors'].append(f"File error: {str(e)}")
            
        return result

    def enhanced_export_view(self, request):
        """Enhanced export view with configurable options"""
        import re
        from django.conf import settings
        from core.models import PS, PS2, Tag, QU, ImportExportLog
        
        if request.method == 'POST':
            request_body = request.body.decode('utf-8')
            
            try:
                import json
                data = json.loads(request_body)
                
                # Extract configuration
                tables = data.get('tables', [])
                columns = data.get('columns', {})
                headers = data.get('headers', {})
                ps_filters = data.get('ps_filters', [])
                hyperlink_settings = data.get('hyperlink_settings', {})
                
                
                # Generate timestamp
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                # Determine if we need ZIP or single CSV
                if len(tables) == 1:
                    # Single CSV export
                    import io
                    import csv
                    
                    output = io.StringIO()
                    writer = csv.writer(output)
                    
                    if 'Tag' in tables:
                        self._export_tag_table(writer, columns.get('tag', []), hyperlink_settings)
                    elif 'PS' in tables:
                        self._export_ps_table(writer, columns.get('ps', []), headers.get('PS', {}), ps_filters, hyperlink_settings)
                    elif 'PS2' in tables:
                        self._export_ps2_table(writer, columns.get('ps2', []), headers.get('PS2', {}), ps_filters, hyperlink_settings)
                    elif 'QU' in tables:
                        self._export_qu_table(writer, columns.get('qu', []), hyperlink_settings)
                    
                    csv_content = output.getvalue()
                    output.close()
                    
                    # Create response
                    from django.http import HttpResponse
                    response = HttpResponse(csv_content, content_type='text/csv')
                    response['Content-Disposition'] = f'attachment; filename="{tables[0]}_export_{timestamp}.csv"'
                    
                    # Log export
                    ImportExportLog.objects.create(
                        action='export',
                        message=f'Enhanced export: {tables[0]} table',
                        details=f'Enhanced export: {tables[0]} table',
                        status='success',
                        user=request.user
                    )
                    

                    return response
                    
                else:
                    # ZIP export with multiple CSVs
                    import io
                    import csv
                    import zipfile
                    
                    zip_buffer = io.BytesIO()
                    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                        for table in tables:
                            csv_buffer = io.StringIO()
                            writer = csv.writer(csv_buffer)
                            
                            if table == 'Tag':
                                self._export_tag_table(writer, columns.get('tag', []), hyperlink_settings)
                            elif table == 'PS':
                                self._export_ps_table(writer, columns.get('ps', []), headers.get('PS', {}), ps_filters, hyperlink_settings)
                            elif table == 'PS2':
                                self._export_ps2_table(writer, columns.get('ps2', []), headers.get('PS2', {}), ps_filters, hyperlink_settings)
                            elif table == 'QU':
                                self._export_qu_table(writer, columns.get('qu', []), hyperlink_settings)
                            
                            csv_content = csv_buffer.getvalue()
                            csv_buffer.close()
                            
                            zip_file.writestr(f'{table}_export_{timestamp}.csv', csv_content)
                    
                    zip_buffer.seek(0)
                    
                    # Create response
                    from django.http import HttpResponse
                    response = HttpResponse(zip_buffer.getvalue(), content_type='application/zip')
                    response['Content-Disposition'] = f'attachment; filename="export_{timestamp}.zip"'
                    
                    # Log export
                    ImportExportLog.objects.create(
                        action='export',
                        message=f'Enhanced export: {", ".join(tables)} tables',
                        details=f'Enhanced export: {", ".join(tables)} tables',
                        status='success',
                        user=request.user
                    )
                    

                    return response
                    
            except Exception as e:
                
                # Log error
                ImportExportLog.objects.create(
                    action='export',
                    message=f'Enhanced export failed: {str(e)}',
                    details=f'Enhanced export failed: {str(e)}',
                    status='error',
                    user=request.user
                )
                
                from django.http import JsonResponse
                return JsonResponse({'error': str(e)}, status=500)
        
        # GET request - return the export modal
        from django.shortcuts import render
        return render(request, 'admin/import_export_tools.html')
    
    def _export_ps_table(self, writer, columns, headers, ps_filters, hyperlink_settings):
        """Export PS table with filtering"""
        from core.models import PS
        
        # Build query
        queryset = PS.objects.all()
        
        # Apply PS name filters
        if ps_filters:
            from django.db.models import Q
            filter_conditions = Q()
            for filter_value in ps_filters:
                filter_conditions |= Q(name__icontains=filter_value)
            queryset = queryset.filter(filter_conditions)
        
        # Write header
        header_row = []
        if hyperlink_settings.get('includeIdColumn', True):
            header_row.append('PS_ID')
        
        for col in columns:
            if col == 'name':
                header_row.append('Name')
            elif col == 'tagged_text':
                header_row.append('Tagged Text')
            elif col == 'translations':
                header_row.append('Translations')
        
        writer.writerow(header_row)
        
        # Write data
        for ps in queryset:
            row = []
            if hyperlink_settings.get('includeIdColumn', True):
                row.append(ps.id)
            
            for col in columns:
                if col == 'name':
                    row.append(ps.name)
                elif col == 'content_text':
                    content = ps.content_text or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
                elif col == 'translations':
                    content = ps.translations or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    
                    # Apply header filtering
                    if headers.get('translations'):
                        content = self._filter_by_headers(content, headers['translations'])
                    
                    row.append(content)
            
            writer.writerow(row)
    
    def _export_ps2_table(self, writer, columns, headers, ps_filters, hyperlink_settings):
        """Export PS2 table with filtering"""
        from core.models import PS2
        
        # Build query
        queryset = PS2.objects.all()
        
        # Apply PS name filters (PS2 has the same name as PS)
        if ps_filters:
            from django.db.models import Q
            filter_conditions = Q()
            for filter_value in ps_filters:
                filter_conditions |= Q(name__icontains=filter_value)
            queryset = queryset.filter(filter_conditions)
        
        # Write header
        header_row = []
        if hyperlink_settings.get('includeIdColumn', True):
            header_row.append('PS2_ID')
        
        for col in columns:
            if col == 'name':
                header_row.append('Name')
            elif col == 'editions':
                header_row.append('Editions')
            elif col == 'commentaries':
                header_row.append('Commentaries')
        
        writer.writerow(header_row)
        
        # Write data
        for ps2 in queryset:
            row = []
            if hyperlink_settings.get('includeIdColumn', True):
                row.append(ps2.id)
            
            for col in columns:
                if col == 'name':
                    row.append(ps2.name)
                elif col == 'editions':
                    content = ps2.editions or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    
                    # Apply header filtering
                    if headers.get('editions'):
                        content = self._filter_by_headers(content, headers['editions'])
                    
                    row.append(content)
                elif col == 'commentaries':
                    content = ps2.commentaries or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    
                    # Apply header filtering
                    if headers.get('commentaries'):
                        content = self._filter_by_headers(content, headers['commentaries'])
                    
                    row.append(content)
            
            writer.writerow(row)
    
    def _export_tag_table(self, writer, columns, hyperlink_settings):
        """Export Tag table"""
        from core.models import Tag
        

        
        queryset = Tag.objects.all()
        
        # Write header
        header_row = []
        if hyperlink_settings.get('includeIdColumn', True):
            header_row.append('Tag_ID')
        
        for col in columns:
            if col == 'code':
                header_row.append('Code')
            elif col == 'name':
                header_row.append('Name')
            elif col == 'fileable_under':
                header_row.append('Fileable Under')
            elif col == 'rgb':
                header_row.append('RGB Color')
            elif col == 'url':
                header_row.append('URL')
        
        writer.writerow(header_row)
        
        # Write data
        for tag in queryset:
            row = []
            if hyperlink_settings.get('includeIdColumn', True):
                row.append(tag.id)
            
            for col in columns:
                if col == 'code':
                    content = tag.code or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
                elif col == 'name':
                    content = tag.name or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
                elif col == 'fileable_under':
                    content = tag.fileable_under or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
                elif col == 'rgb':
                    row.append(tag.rgb)
                elif col == 'url':
                    content = tag.url or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
            
            writer.writerow(row)
    
    def _export_qu_table(self, writer, columns, hyperlink_settings):
        """Export QU table"""
        from core.models import QU
        
        queryset = QU.objects.all()
        
        # Write header
        header_row = []
        if hyperlink_settings.get('includeIdColumn', True):
            header_row.append('QU_ID')
        
        for col in columns:
            if col == 'name':
                header_row.append('Name')
            elif col == 'answer':
                header_row.append('Answer')
        
        writer.writerow(header_row)
        
        # Write data
        for qu in queryset:
            row = []
            if hyperlink_settings.get('includeIdColumn', True):
                row.append(qu.id)
            
            for col in columns:
                if col == 'name':
                    row.append(qu.name)
                elif col == 'answer':
                    content = qu.answer or ''
                    if not hyperlink_settings.get('includeHyperlinks', True):
                        content = self._remove_hyperlinks(content)
                    row.append(content)
            
            writer.writerow(row)
    
    def _remove_hyperlinks(self, content):
        """Remove hyperlink tags from content"""
        import re
        
        if not content:
            return content
        
        # Remove object tags like [object=tag_00Plant_1]Plant[/object]
        # This pattern matches: [object=anything]text[/object]
        content = re.sub(r'\[object=[^\]]*\]([^\[]*)\[/object\]', r'\1', content)
        
        # Remove standard markdown hyperlink tags like [text](url)
        content = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', content)
        
        # Also handle any remaining URL patterns
        # Remove http/https URLs that might be standalone
        content = re.sub(r'https?://[^\s]+', '', content)
        
        # Remove any remaining markdown link patterns
        content = re.sub(r'<a\s+href=[^>]*>([^<]*)</a>', r'\1', content)
        
        return content
    
    def _filter_by_headers(self, content, target_headers):
        """Filter content by specific headers"""
        if not content or not target_headers:
            return content
        
        # Split content by toggle headers
        import re
        header_pattern = r'#([^:]+):([^#]*)'
        matches = re.findall(header_pattern, content)
        
        filtered_content = ''
        for header, header_content in matches:
            # Check if this header matches any of the target headers
            header_matches = any(
                target_header.lower() in header.lower() 
                for target_header in target_headers
            )
            
            if header_matches:
                filtered_content += f'#{header}:{header_content}'
        
        return filtered_content


# Create the custom admin site instance
custom_admin_site = CustomAdminSite(name='custom_admin')
