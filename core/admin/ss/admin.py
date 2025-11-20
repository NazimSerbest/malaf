from django.contrib import admin
from django.utils.html import format_html, escape
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db.models import Q
from django.http import JsonResponse
from django.urls import path
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from core.models import SS, QUSSCitation
from core.services.zotero_import_service import ZoteroImportService
from ..base import AdminDynPaginationMixin
import json
import re
import logging

logger = logging.getLogger(__name__)

class SSAdmin(AdminDynPaginationMixin, admin.ModelAdmin):
    list_display = ('id', 'citation_display', 'citation_key', 'title', 'publication_year', 'item_type', 'doi_display', 'uri_display')
    list_filter = ('item_type', 'publication_year', 'language')
    search_fields = ('title', 'citation_key', 'authors', 'publication_title', 'doi', 'isbn', 'issn')
    list_per_page = 25
    readonly_fields = ('imported_at', 'imported_by')
    change_list_template = 'admin/ss/change_list.html'
    
    def changelist_view(self, request, extra_context=None):
        """Add import button to changelist"""
        extra_context = extra_context or {}
        extra_context['import_url'] = reverse('admin:core_ss_import')
        return super().changelist_view(request, extra_context)
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('item_type', 'title', 'short_title', 'citation_key')
        }),
        ('Authors/Editors', {
            'fields': ('authors', 'editors', 'translator')
        }),
        ('Publication', {
            'fields': ('publication_year', 'date', 'publication_title', 'publisher', 'publisher_place')
        }),
        ('Details', {
            'fields': ('volume', 'issue', 'pages', 'num_pages')
        }),
        ('Identifiers', {
            'fields': ('doi', 'isbn', 'issn', 'url')
        }),
        ('Metadata', {
            'fields': ('abstract', 'keywords', 'language')
        }),
        ('Zotero', {
            'fields': ('zotero_key', 'zotero_uri', 'zotero_collections', 'zotero_tags', 'zotero_notes', 'zotero_attachments'),
            'classes': ('collapse',)
        }),
        ('Import Information', {
            'fields': ('imported_at', 'imported_by', 'date_added', 'date_modified'),
            'classes': ('collapse',)
        }),
        ('Extra Data', {
            'fields': ('extra_data',),
            'classes': ('collapse',)
        }),
    )
    
    def citation_display(self, obj):
        """Display citation string with link"""
        citation = obj.get_citation_string()
        url = reverse('admin:core_ss_change', args=[obj.pk])
        return format_html('<a href="{}">{}</a>', url, escape(citation))
    citation_display.short_description = 'Citation'
    citation_display.admin_order_field = 'citation_key'
    
    def doi_display(self, obj):
        """Display DOI as a hyperlink with clipped text"""
        if obj.doi:
            doi_url = f"https://doi.org/{obj.doi}"
            # Clip DOI to 30 characters for display
            display_text = obj.doi[:30] + '...' if len(obj.doi) > 30 else obj.doi
            return format_html(
                '<a href="{}" target="_blank" title="{}" style="text-decoration: underline; color: #007cba;">{}</a>',
                doi_url, obj.doi, escape(display_text)
            )
        return '-'
    doi_display.short_description = 'DOI'
    doi_display.admin_order_field = 'doi'
    
    def uri_display(self, obj):
        """Display Zotero URI as a hyperlink with clipped text"""
        if obj.zotero_uri:
            # Clip URI to 40 characters for display
            display_text = obj.zotero_uri[:40] + '...' if len(obj.zotero_uri) > 40 else obj.zotero_uri
            return format_html(
                '<a href="{}" target="_blank" title="{}" style="text-decoration: underline; color: #007cba;">{}</a>',
                obj.zotero_uri, obj.zotero_uri, escape(display_text)
            )
        return '-'
    uri_display.short_description = 'URI'
    uri_display.admin_order_field = 'zotero_uri'
    
    def qu_count(self, obj):
        """Show count of QU records citing this SS"""
        count = obj.qu_citations.count()
        if count > 0:
            url = reverse('admin:core_qu_changelist') + f'?ss__id__exact={obj.pk}'
            return format_html('<a href="{}">{} QU{}</a>', url, count, 's' if count != 1 else '')
        return '0'
    qu_count.short_description = 'Cited In'
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('preview/<int:ss_id>/', self.admin_site.admin_view(self.preview), name='core_ss_preview'),
            path('autocomplete/', self.admin_site.admin_view(self.autocomplete), name='core_ss_autocomplete'),
            path('import/', self.admin_site.admin_view(self.import_view), name='core_ss_import'),
            path('import/process/', self.admin_site.admin_view(self.process_import), name='core_ss_process_import'),
        ]
        return custom_urls + urls
    
    def preview(self, request, ss_id):
        """Return SS details as JSON for preview"""
        try:
            ss = SS.objects.get(pk=ss_id)
            return JsonResponse({
                'success': True,
                'full_citation': ss.get_full_citation(),
                'doi': ss.doi,
                'url': ss.url,
                'abstract': ss.abstract or '',
            })
        except SS.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'SS not found'})
    
    def autocomplete(self, request):
        """Autocomplete endpoint for SS search"""
        query = request.GET.get('q', '').strip()
        limit = int(request.GET.get('limit', 20))
        
        if not query:
            return JsonResponse({'results': []})
        
        # Search by citation key, title, or author
        qs = SS.objects.filter(
            Q(citation_key__icontains=query) |
            Q(title__icontains=query) |
            Q(authors__icontains=query)
        )[:limit]
        
        results = []
        for ss in qs:
            results.append({
                'id': ss.id,
                'text': ss.get_citation_string(),
                'citation_key': ss.citation_key or '',
                'title': ss.title or '',
            })
        
        return JsonResponse({'results': results})
    
    def has_view_permission(self, request, obj=None):
        return request.user.is_staff

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
    
    def import_view(self, request):
        """Display import form"""
        context = {
            **self.admin_site.each_context(request),
            'title': 'Import Secondary Sources from Zotero',
            'opts': self.model._meta,
            'has_view_permission': self.has_view_permission(request),
            'has_add_permission': self.has_add_permission(request),
            'has_change_permission': self.has_change_permission(request),
            'has_delete_permission': self.has_delete_permission(request),
            'site_title': self.admin_site.site_title,
            'site_header': self.admin_site.site_header,
        }
        return render(request, 'admin/ss/import.html', context)
    
    @method_decorator(csrf_exempt)
    def process_import(self, request):
        """Process Zotero import"""
        if request.method != 'POST':
            return JsonResponse({'success': False, 'error': 'Only POST requests allowed'})
        
        try:
            file = request.FILES.get('file')
            format_type = request.POST.get('format_type')
            
            if not file:
                return JsonResponse({'success': False, 'error': 'No file uploaded'})
            
            if not format_type:
                return JsonResponse({'success': False, 'error': 'Format type not specified'})
            
            # Validate format type
            valid_formats = ['betterbibtex_json', 'betterbibtex', 'csv', 'tei']
            if format_type not in valid_formats:
                return JsonResponse({
                    'success': False,
                    'error': f'Invalid format. Must be one of: {", ".join(valid_formats)}'
                })
            
            # Import file
            import_service = ZoteroImportService()
            result = import_service.import_file(file, format_type, user=request.user)
            
            return JsonResponse(result)
            
        except Exception as e:
            logger.error(f"Import processing error: {str(e)}", exc_info=True)
            return JsonResponse({
                'success': False,
                'error': f'Import failed: {str(e)}'
            })

