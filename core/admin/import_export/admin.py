from django.contrib import admin
from core.models import ImportExportLog

class ImportExportLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'status', 'message')
    readonly_fields = ('timestamp', 'user', 'action', 'status', 'message', 'details')
    search_fields = ('user__username', 'action', 'status', 'message', 'details')
    list_filter = ('action', 'status', 'user')
    ordering = ('-timestamp',)
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

