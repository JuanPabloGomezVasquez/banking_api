from django.contrib import admin
from .models import Account


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display  = ['account_number', 'customer', 'balance', 'status', 'is_active', 'created_at']
    list_filter   = ['status', 'is_active']
    search_fields = ['account_number', 'customer__document_id', 'customer__email']
    readonly_fields = ['id', 'account_number', 'balance', 'created_at', 'updated_at', 'deleted_at']
