from decimal import Decimal
from rest_framework import serializers
from .models import Transaction


class DepositRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=15, decimal_places=2, min_value=Decimal('0.01')
    )


class WithdrawalRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=15, decimal_places=2, min_value=Decimal('0.01')
    )


class TransferRequestSerializer(serializers.Serializer):
    source_account_id      = serializers.UUIDField()
    destination_account_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=15, decimal_places=2, min_value=Decimal('0.01')
    )

    def validate(self, data):
        if data['source_account_id'] == data['destination_account_id']:
            raise serializers.ValidationError(
                {'destination_account_id': 'Source and destination accounts must be different.'}
            )
        return data


class TransactionSerializer(serializers.ModelSerializer):
    source_account_number = serializers.CharField(
        source='source_account.account_number', read_only=True
    )
    destination_account_number = serializers.CharField(
        source='destination_account.account_number',
        read_only=True,
        allow_null=True,
        default=None,
    )

    class Meta:
        model = Transaction
        fields = [
            'id', 'type', 'amount', 'source_account_number',
            'destination_account_number', 'status', 'failure_reason', 'created_at',
        ]
