from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Q
from core.models import UserActivityLog


@admin.register(UserActivityLog)
class UserActivityLogAdmin(admin.ModelAdmin):
    """Admin interface for UserActivityLog"""

    list_display = (
        'user_display',
        'action',
        'timestamp',
        'ip_address',
        'country',
        'url_short',
        'details_short'
    )

    list_filter = (
        'action',
        'timestamp',
        'country',
        'user',
    )

    search_fields = (
        'user__username',
        'user__first_name',
        'user__last_name',
        'ip_address',
        'country',
        'url',
        'details'
    )

    readonly_fields = (
        'user_display',
        'action',
        'ip_address',
        'country',
        'user_agent',
        'url',
        'details',
        'session_key',
        'timestamp'
    )

    ordering = ('-timestamp',)

    list_per_page = 50

    def get_queryset(self, request):
        """Optimize queryset for admin list view"""
        return super().get_queryset(request).select_related('user')

    def url_short(self, obj):
        """Display shortened URL"""
        if obj.url:
            url = obj.url
            if len(url) > 50:
                return format_html('<span title="{}">{}</span>', url, url[:47] + '...')
            return url
        return '-'
    url_short.short_description = 'URL'
    url_short.admin_order_field = 'url'

    def details_short(self, obj):
        """Display shortened details"""
        if obj.details:
            details = obj.details
            if len(details) > 100:
                return format_html('<span title="{}">{}</span>', details, details[:97] + '...')
            return details
        return '-'
    details_short.short_description = 'Details'

    def user_display(self, obj):
        """Display user with fallback for null users"""
        if obj.user:
            return str(obj.user)
        return 'Unknown User'
    user_display.short_description = 'User'

    def has_add_permission(self, request):
        """Disable adding logs manually"""
        return False

    def has_change_permission(self, request, obj=None):
        """Disable editing logs"""
        return False

    def has_delete_permission(self, request, obj=None):
        """Allow superusers to delete logs if needed"""
        return request.user.is_superuser

