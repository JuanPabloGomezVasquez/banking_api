from django.contrib import admin
from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display  = ['type', 'amount', 'source_account', 'destination_account', 'status', 'created_at']
    list_filter   = ['type', 'status']
    search_fields = ['source_account__account_number', 'destination_account__account_number']
    readonly_fields = [
        'id', 'type', 'amount', 'source_account', 'destination_account',
        'status', 'failure_reason', 'created_at', 'updated_at',
    ]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
