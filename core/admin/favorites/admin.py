from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from django import forms
from core.models import UserFavorite


class UserFavoriteForm(forms.ModelForm):
    """Custom form to handle empty titles properly with autocomplete"""
    
    class Meta:
        model = UserFavorite
        fields = '__all__'
        widgets = {
            'author': forms.TextInput(attrs={
                'class': 'autocomplete-field',
                'data-autocomplete-url': '/admin/favorites/search/authors/',
                'data-autocomplete-min-length': '2',
                'placeholder': 'Start typing author name...'
            }),
            'title': forms.TextInput(attrs={
                'class': 'autocomplete-field',
                'data-autocomplete-url': '/admin/favorites/search/titles/',
                'data-autocomplete-min-length': '2',
                'data-autocomplete-depends-on': 'id_author',
                'placeholder': 'Start typing title...'
            }),
        }
    
    def clean_title(self):
        """Convert empty title to None instead of 'None' string"""
        title = self.cleaned_data.get('title')
        if title == 'None' or title == '' or not title:
            return None
        return title
    
    def clean_author(self):
        """Convert empty author to None instead of 'None' string"""
        author = self.cleaned_data.get('author')
        if author == 'None' or author == '' or not author:
            return None
        return author


class UserFavoriteAdmin(admin.ModelAdmin):
    """Admin interface for UserFavorite model"""
    
    form = UserFavoriteForm
    list_display = ['user', 'favorite_type', 'get_display_info', 'display_name', 'created_at']
    
    class Media:
        js = ('admin/js/userfavorite_autocomplete.js',)
    list_filter = ['user', 'favorite_type', 'created_at', 'updated_at']
    search_fields = ['user__username', 'author', 'title', 'tag_name', 'tag_code', 'display_name']
    readonly_fields = ['created_at', 'updated_at']
    ordering = ['user', 'favorite_type', 'display_name']
    
    fieldsets = (
        ('Favorite Information', {
            'fields': ('user', 'favorite_type', 'display_name')
        }),
        ('Text Favorite Fields', {
            'fields': ('author', 'title'),
            'classes': ('collapse',),
            'description': 'Fields for text favorites (author-title pairs)'
        }),
        ('Tag Favorite Fields', {
            'fields': ('tag_name', 'tag_code', 'tag_hierarchy_path'),
            'classes': ('collapse',),
            'description': 'Fields for tag favorites (tag hierarchy items)'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        """Filter favorites by user if not superuser"""
        qs = super().get_queryset(request)
        if not request.user.is_superuser:
            qs = qs.filter(user=request.user)
        return qs
    
    def has_add_permission(self, request):
        """Allow users to add their own favorites"""
        return True
    
    def has_change_permission(self, request, obj=None):
        """Allow users to change their own favorites"""
        if obj is None:
            return True
        return obj.user == request.user or request.user.is_superuser
    
    def has_delete_permission(self, request, obj=None):
        """Allow users to delete their own favorites"""
        if obj is None:
            return True
        return obj.user == request.user or request.user.is_superuser
    
    def get_display_info(self, obj):
        """Display relevant information based on favorite type"""
        if obj.favorite_type == 'text':
            return f"{obj.author} - {obj.title}"
        elif obj.favorite_type == 'tag':
            return f"{obj.tag_name} ({obj.tag_code})"
        return obj.display_name
    get_display_info.short_description = "Details"
    
    def save_model(self, request, obj, form, change):
        """Save the favorite with the selected user"""
        # Only auto-set user if no user is selected (for non-superusers creating their own favorites)
        if not change and not obj.user and not request.user.is_superuser:
            obj.user = request.user
        super().save_model(request, obj, form, change)
    
    def sync_to_cache_action(self, request, queryset):
        """Admin action to sync favorites to cache"""
        from django.contrib import messages
        from django.core.cache import cache
        
        synced_count = 0
        for favorite in queryset:
            cache_key = f'user_favorites_{favorite.user.id}'
            # Get all favorites for this user and sync to cache
            all_favorites = UserFavorite.objects.filter(user=favorite.user)
            favorites_list = [
                {
                    'author': fav.author,
                    'title': fav.title,
                    'display': fav.display_name
                }
                for fav in all_favorites
            ]
            cache.set(cache_key, favorites_list, 86400)  # 24 hour timeout
            synced_count += 1
        
        messages.success(request, f'Successfully synced {synced_count} user favorites to cache.')
    
    sync_to_cache_action.short_description = "Sync selected favorites to cache"
    
    actions = [sync_to_cache_action]

    def get_display_info(self, obj):
        """Display relevant information based on favorite type"""
        if obj.favorite_type == 'text':
            return f"{obj.author} - {obj.title}"
        elif obj.favorite_type == 'tag':
            return f"{obj.tag_name} ({obj.tag_code})"
        return obj.display_name
    get_display_info.short_description = "Details"
    
    def save_model(self, request, obj, form, change):
        """Save the favorite with the selected user"""
        # Only auto-set user if no user is selected (for non-superusers creating their own favorites)
        if not change and not obj.user and not request.user.is_superuser:
            obj.user = request.user
        super().save_model(request, obj, form, change)
    
    def sync_to_cache_action(self, request, queryset):
        """Admin action to sync favorites to cache"""
        from django.contrib import messages
        from django.core.cache import cache
        
        synced_count = 0
        for favorite in queryset:
            cache_key = f'user_favorites_{favorite.user.id}'
            # Get all favorites for this user and sync to cache
            all_favorites = UserFavorite.objects.filter(user=favorite.user)
            favorites_list = [
                {
                    'author': fav.author,
                    'title': fav.title,
                    'display': fav.display_name
                }
                for fav in all_favorites
            ]
            cache.set(cache_key, favorites_list, 86400)  # 24 hour timeout
            synced_count += 1
        
        messages.success(request, f'Successfully synced {synced_count} user favorites to cache.')
    
    sync_to_cache_action.short_description = "Sync selected favorites to cache"
    
    actions = [sync_to_cache_action]

    def get_display_info(self, obj):
        """Display relevant information based on favorite type"""
        if obj.favorite_type == 'text':
            return f"{obj.author} - {obj.title}"
        elif obj.favorite_type == 'tag':
            return f"{obj.tag_name} ({obj.tag_code})"
        return obj.display_name
    get_display_info.short_description = "Details"
    
    def save_model(self, request, obj, form, change):
        """Save the favorite with the selected user"""
        # Only auto-set user if no user is selected (for non-superusers creating their own favorites)
        if not change and not obj.user and not request.user.is_superuser:
            obj.user = request.user
        super().save_model(request, obj, form, change)
    
    def sync_to_cache_action(self, request, queryset):
        """Admin action to sync favorites to cache"""
        from django.contrib import messages
        from django.core.cache import cache
        
        synced_count = 0
        for favorite in queryset:
            cache_key = f'user_favorites_{favorite.user.id}'
            # Get all favorites for this user and sync to cache
            all_favorites = UserFavorite.objects.filter(user=favorite.user)
            favorites_list = [
                {
                    'author': fav.author,
                    'title': fav.title,
                    'display': fav.display_name
                }
                for fav in all_favorites
            ]
            cache.set(cache_key, favorites_list, 86400)  # 24 hour timeout
            synced_count += 1
        
        messages.success(request, f'Successfully synced {synced_count} user favorites to cache.')
    
    sync_to_cache_action.short_description = "Sync selected favorites to cache"
    
    actions = [sync_to_cache_action]
