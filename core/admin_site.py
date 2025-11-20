from django.contrib import admin
from core.models import PS, Tag, QU, ImportExportLog, BatchTagLog, BatchTagCommandLog, SS, QUSSCitation

class CustomAdminSite(admin.AdminSite):
    site_header = 'Malaf'
    site_title = 'Malaf Admin'

    def index(self, request, extra_context=None):
        """
        Display the main admin index page with our custom template.
        """
        from django.template.response import TemplateResponse
        
        context = {
            **self.each_context(request),
            **(extra_context or {}),
        }
        
        request.current_app = self.name
        
        return TemplateResponse(
            request,
            'admin/custom_index.html',  # Use our custom template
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
        </style>
        '''
        
        return context

# Create custom admin site instance
admin_site = CustomAdminSite(name='custom_admin')

# Import and register admin classes
def register_admin_classes():
    from core.admin.ps.admin import PSAdmin
    from core.admin.tag.admin import TagAdmin
    from core.admin.qu.admin import QUAdmin
    from core.admin.import_export.admin import ImportExportLogAdmin
    from core.admin.batch_tag.admin import BatchTagLogAdmin, BatchTagCommandLogAdmin
    from core.admin.ss.admin import SSAdmin
    # TagChangeLogAdmin removed - legacy functionality
    
    # Register models with custom admin site
    admin_site.register(PS, PSAdmin)
    admin_site.register(Tag, TagAdmin)
    admin_site.register(QU, QUAdmin)
    admin_site.register(ImportExportLog, ImportExportLogAdmin)
    admin_site.register(BatchTagLog, BatchTagLogAdmin)
    admin_site.register(BatchTagCommandLog, BatchTagCommandLogAdmin)
    admin_site.register(SS, SSAdmin)
    # TagChangeLog registration removed - legacy functionality

# Register admin classes when this module is imported
register_admin_classes()
