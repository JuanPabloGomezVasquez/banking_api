from django.contrib import admin
from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display  = ['document_id', 'first_name', 'last_name', 'email', 'age', 'is_active', 'created_at']
    list_filter   = ['is_active']
    search_fields = ['document_id', 'email', 'first_name', 'last_name']
    readonly_fields = ['id', 'created_at', 'updated_at', 'deleted_at']
