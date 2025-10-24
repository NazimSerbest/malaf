from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.http import HttpResponse
from core.models import UserProfile

User = get_user_model()


class UserProfileInline(admin.StackedInline):
    """Inline admin for UserProfile"""
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    fields = ('can_access_disambiguator', 'disambiguator_languages', 'annotator_languages')
    
    def get_queryset(self, request):
        return super().get_queryset(request)


class CustomUserAdmin(BaseUserAdmin):
    """Custom User admin with UserProfile inline"""
    inlines = (UserProfileInline,)
    
    def get_list_display(self, request):
        """Add Disambiguator and Annotator permissions to list display"""
        list_display = list(super().get_list_display(request))
        if 'is_superuser' in list_display:
            # Insert after is_superuser
            index = list_display.index('is_superuser')
            list_display.insert(index + 1, 'disambiguator_permission')
            list_display.insert(index + 2, 'annotator_permission')
            list_display.insert(index + 3, 'manage_favorites')
        else:
            list_display.append('disambiguator_permission')
            list_display.append('annotator_permission')
            list_display.append('manage_favorites')
        return list_display
    
    def disambiguator_permission(self, obj):
        """Display Disambiguator permission status"""
        if obj.is_superuser:
            return format_html(
                '<span style="color: #28a745; font-weight: bold;">✓ Superuser (All Languages)</span>'
            )
        
        try:
            profile = obj.profile
            if profile.can_access_disambiguator:
                languages = ', '.join(profile.disambiguator_languages) if profile.disambiguator_languages else 'No languages'
                return format_html(
                    '<span style="color: #28a745; font-weight: bold;">✓ Enabled</span><br>'
                    '<small style="color: #666;">Languages: {}</small>',
                    languages
                )
            else:
                return format_html('<span style="color: #dc3545; font-weight: bold;">✗ Disabled</span>')
        except UserProfile.DoesNotExist:
            return format_html('<span style="color: #6c757d;">No Profile</span>')
    
    disambiguator_permission.short_description = 'Disambiguator'
    
    def annotator_permission(self, obj):
        """Display Annotator permission status"""
        if obj.is_superuser:
            return format_html(
                '<span style="color: #28a745; font-weight: bold;">✓ Superuser (All Languages)</span>'
            )
        
        try:
            profile = obj.profile
            if profile.annotator_languages:
                languages = ', '.join(profile.annotator_languages)
                return format_html(
                    '<span style="color: #28a745; font-weight: bold;">✓ Enabled</span><br>'
                    '<small style="color: #666;">Languages: {}</small>',
                    languages
                )
            else:
                return format_html('<span style="color: #dc3545; font-weight: bold;">✗ No Languages</span>')
        except UserProfile.DoesNotExist:
            return format_html('<span style="color: #6c757d;">No Profile</span>')
    
    annotator_permission.short_description = 'Annotator'
    
    def manage_favorites(self, obj):
        """Link to manage user's favorites"""
        if obj.is_superuser or obj.is_staff:
            return format_html(
                '<a href="{}" class="button" style="background: #007cba; color: white; padding: 4px 8px; text-decoration: none; border-radius: 3px; font-size: 11px;">Manage Favorites</a>',
                reverse('admin:core_userprofile_changelist') + f'?user={obj.id}'
            )
        return '-'
    
    manage_favorites.short_description = 'Favorites'


class UserProfileAdmin(admin.ModelAdmin):
    """Ultra-optimized UserProfile admin with custom changelist view"""
    list_display = ('user', 'can_access_disambiguator', 'disambiguator_languages_display', 'annotator_languages_display', 'created_at', 'updated_at')
    list_filter = ('can_access_disambiguator', 'created_at', 'updated_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('user__username',)
    list_per_page = 25  # Reduce page size for faster loading
    show_full_result_count = False  # Disable expensive count queries
    
    def get_changelist(self, request, **kwargs):
        """Override to disable expensive operations"""
        from django.contrib.admin.views.main import ChangeList
        return ChangeList(request, self.model, self.list_display, self.list_display_links,
                         self.list_filter, self.date_hierarchy, self.search_fields,
                         self.list_select_related, self.list_per_page, self.list_max_show_all,
                         self.list_editable, self, self.sortable_by)
    
    def disambiguator_languages_display(self, obj):
        """Display disambiguator languages in a readable format"""
        if hasattr(obj, '_pre_rendered_disambiguator'):
            return obj._pre_rendered_disambiguator
        # Fallback to original method
        if obj.disambiguator_languages:
            return ', '.join(obj.disambiguator_languages)
        return 'No languages assigned'
    disambiguator_languages_display.short_description = 'Disambiguator Languages'
    
    def annotator_languages_display(self, obj):
        """Display annotator languages in a readable format"""
        if hasattr(obj, '_pre_rendered_annotator'):
            return obj._pre_rendered_annotator
        # Fallback to original method
        if obj.annotator_languages:
            return ', '.join(obj.annotator_languages)
        return 'No languages assigned'
    annotator_languages_display.short_description = 'Annotator Languages'
    
    fieldsets = (
        ('User Information', {
            'fields': ('user',)
        }),
        ('Disambiguator Permissions', {
            'fields': ('can_access_disambiguator', 'disambiguator_languages'),
            'description': 'Select languages the user can disambiguate. Leave empty to deny access.'
        }),
        ('Annotator Permissions', {
            'fields': ('annotator_languages',),
            'description': 'Select languages the user can annotate/access in PS records. Leave empty to deny access.'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        """Ultra-optimize queryset with maximum performance"""
        print("🔍 OPTIMIZED QUERYSET CALLED!")
        # Use optimized queryset with all optimizations
        queryset = super().get_queryset(request).select_related('user').only(
            'id', 'user_id', 'can_access_disambiguator', 'disambiguator_languages', 
            'annotator_languages', 'created_at', 'updated_at',
            'user__id', 'user__username', 'user__first_name', 'user__last_name', 'user__email'
        )
        
        # Pre-render display data to avoid N+1 queries in template
        for obj in queryset:
            # Pre-render disambiguator languages
            if obj.disambiguator_languages:
                obj._pre_rendered_disambiguator = ', '.join(obj.disambiguator_languages)
            else:
                obj._pre_rendered_disambiguator = 'No languages assigned'
            
            # Pre-render annotator languages
            if obj.annotator_languages:
                obj._pre_rendered_annotator = ', '.join(obj.annotator_languages)
            else:
                obj._pre_rendered_annotator = 'No languages assigned'
        
        return queryset
    
    def changelist_view(self, request, extra_context=None):
        """Ultra-optimized changelist view with pre-rendered display methods"""
        print("🚀 CUSTOM CHANGELIST VIEW CALLED - ULTRA-FAST MODE ACTIVATED!")
        from django.contrib.admin.views.main import ChangeList
        from django.core.paginator import Paginator
        from django.http import JsonResponse
        from django.core.cache import cache
        from django.utils.safestring import mark_safe
        import time
        
        # Check if this is an AJAX request for pagination
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' and 'page' in request.GET:
            start_time = time.time()
            
            # Get cached IDs for this page
            page_number = int(request.GET.get('page', 1))
            cache_key = f'user_profile_ids_page_{page_number}'
            cached_ids = cache.get(cache_key)
            
            if cached_ids:
                # Return cached IDs
                return JsonResponse({
                    'ids': cached_ids,
                    'cached': True,
                    'load_time': time.time() - start_time
                })
            
            # Generate IDs for the requested page
            queryset = self.get_queryset(request)
            paginator = Paginator(queryset.values_list('id', flat=True), self.list_per_page)
            page = paginator.get_page(page_number)
            
            # Cache the IDs for 5 minutes
            cache.set(cache_key, list(page.object_list), 300)
            
            return JsonResponse({
                'ids': list(page.object_list),
                'has_next': page.has_next(),
                'has_previous': page.has_previous(),
                'current_page': page_number,
                'total_pages': paginator.num_pages,
                'cached': False,
                'load_time': time.time() - start_time
            })
        
        # For regular requests, use ultra-fast custom view
        from django.shortcuts import render
        import time
        
        start_time = time.time()
        
        # Get optimized queryset
        queryset = self.get_queryset(request)
        
        # Simple pagination
        paginator = Paginator(queryset, self.list_per_page)
        page_number = int(request.GET.get('page', 1))
        page = paginator.get_page(page_number)
        
        # Pre-render all display data
        profiles_data = []
        for obj in page.object_list:
            profile_data = {
                'id': obj.id,
                'user': obj.user,
                'username': obj.user.username,
                'email': obj.user.email,
                'first_name': obj.user.first_name,
                'last_name': obj.user.last_name,
                'can_access_disambiguator': obj.can_access_disambiguator,
                'disambiguator_languages': getattr(obj, '_pre_rendered_disambiguator', 'No languages assigned'),
                'annotator_languages': getattr(obj, '_pre_rendered_annotator', 'No languages assigned'),
                'created_at': obj.created_at,
                'updated_at': obj.updated_at,
            }
            profiles_data.append(profile_data)
        
        execution_time = (time.time() - start_time) * 1000
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>User Profiles (Ultra-Fast Mode)</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .profile-item {{ border: 1px solid #ddd; margin: 10px 0; padding: 15px; background: #f9f9f9; }}
                .profile-header {{ font-weight: bold; color: #333; margin-bottom: 10px; }}
                .profile-details {{ font-size: 14px; color: #666; }}
                .languages {{ display: inline-block; background: #e0e0e0; padding: 3px 8px; margin: 2px; border-radius: 3px; font-size: 12px; }}
                .execution-time {{ color: #007cba; font-weight: bold; margin-bottom: 20px; }}
            </style>
        </head>
        <body>
            <h1>User Profiles (Ultra-Fast Mode)</h1>
            <div class="execution-time">⚡ Execution Time: {execution_time:.2f}ms</div>
            <p>Found {len(profiles_data)} user profiles</p>
        """
        
        for profile in profiles_data:
            html_content += f"""
            <div class="profile-item">
                <div class="profile-header">
                    <a href="/admin/core/userprofile/{profile['id']}/change/">{profile['username']}</a>
                    {f"({profile['first_name']} {profile['last_name']})" if profile['first_name'] or profile['last_name'] else ""}
                </div>
                <div class="profile-details">
                    <strong>Email:</strong> {profile['email']}<br>
                    <strong>Disambiguator Access:</strong> 
                    {'<span style="color: green;">✓ Enabled</span>' if profile['can_access_disambiguator'] else '<span style="color: red;">✗ Disabled</span>'}
                    <br><strong>Disambiguator Languages:</strong> {profile['disambiguator_languages']}<br>
                    <strong>Annotator Languages:</strong> {profile['annotator_languages']}<br>
                    <strong>Created:</strong> {profile['created_at'].strftime('%Y-%m-%d %H:%M')}
                    <strong>Updated:</strong> {profile['updated_at'].strftime('%Y-%m-%d %H:%M')}
                </div>
            </div>
            """
        
        html_content += """
        </body>
        </html>
        """
        
        return HttpResponse(html_content)


# Note: User and UserProfile are registered with the custom admin site in custom_site.py


