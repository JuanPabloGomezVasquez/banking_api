from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display  = ['operation', 'entity_type', 'entity_id', 'status', 'created_at']
    list_filter   = ['operation', 'status']
    search_fields = ['entity_id', 'operation']
    readonly_fields = [
        'id', 'operation', 'entity_type', 'entity_id',
        'status', 'details', 'failure_reason', 'created_at', 'updated_at',
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False
