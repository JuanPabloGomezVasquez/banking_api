from rest_framework import serializers
from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            'id', 'first_name', 'last_name', 'age', 'phone',
            'document_id', 'email', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'is_active', 'created_at', 'updated_at']

    def validate_age(self, value):
        if value < 18:
            raise serializers.ValidationError('Customer must be at least 18 years old.')
        return value

    def validate_email(self, value):
        qs = Customer.objects.filter(email=value, is_active=True)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A customer with this email already exists.')
        return value

    def validate_document_id(self, value):
        qs = Customer.objects.filter(document_id=value, is_active=True)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A customer with this document ID already exists.')
        return value
