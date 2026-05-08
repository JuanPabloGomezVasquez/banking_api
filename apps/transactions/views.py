from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.customers.models import Customer
from core.exceptions import CustomerNotFoundError
from core.pagination import StandardPagination
from .models import Transaction
from .serializers import (
    DepositRequestSerializer,
    TransactionSerializer,
    TransferRequestSerializer,
    WithdrawalRequestSerializer,
)
from .services import DepositService, TransferService, WithdrawalService


class DepositView(APIView):
    def post(self, request, account_pk):
        serializer = DepositRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tx = DepositService.execute(
            account_id=account_pk,
            amount=serializer.validated_data['amount'],
        )

        account = tx.source_account
        return Response({
            'id': str(tx.id),
            'account_number': account.account_number,
            'amount': str(tx.amount),
            'balance_after': str(account.balance),
            'status': tx.status,
            'created_at': tx.created_at,
        }, status=status.HTTP_200_OK)


class WithdrawalView(APIView):
    def post(self, request, account_pk):
        serializer = WithdrawalRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tx = WithdrawalService.execute(
            account_id=account_pk,
            amount=serializer.validated_data['amount'],
        )

        # tx.source_account is cached in-memory from the service (no extra query)
        account = tx.source_account
        return Response({
            'id': str(tx.id),
            'account_number': account.account_number,
            'amount': str(tx.amount),
            'balance_after': str(account.balance),
            'status': tx.status,
            'created_at': tx.created_at,
        }, status=status.HTTP_200_OK)


class TransferView(APIView):
    def post(self, request):
        serializer = TransferRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tx = TransferService.execute(
            source_id=serializer.validated_data['source_account_id'],
            destination_id=serializer.validated_data['destination_account_id'],
            amount=serializer.validated_data['amount'],
        )

        source      = tx.source_account
        destination = tx.destination_account
        return Response({
            'id': str(tx.id),
            'source_account_number': source.account_number,
            'destination_account_number': destination.account_number,
            'amount': str(tx.amount),
            'source_balance_after': str(source.balance),
            'destination_balance_after': str(destination.balance),
            'status': tx.status,
            'created_at': tx.created_at,
        }, status=status.HTTP_200_OK)


class CustomerWithdrawalsView(ListAPIView):
    serializer_class = TransactionSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        customer_pk = self.kwargs['customer_pk']
        if not Customer.objects.filter(id=customer_pk, is_active=True).exists():
            raise CustomerNotFoundError()

        return (
            Transaction.objects
            .filter(
                source_account__customer_id=customer_pk,
                type=Transaction.Type.WITHDRAWAL,
            )
            .select_related('source_account')
            .order_by('-created_at')
        )


class CustomerTransfersView(ListAPIView):
    serializer_class = TransactionSerializer
    pagination_class = StandardPagination

    def get_queryset(self):
        customer_pk = self.kwargs['customer_pk']
        if not Customer.objects.filter(id=customer_pk, is_active=True).exists():
            raise CustomerNotFoundError()

        return (
            Transaction.objects
            .filter(
                source_account__customer_id=customer_pk,
                type=Transaction.Type.TRANSFER,
            )
            .select_related('source_account', 'destination_account')
            .order_by('-created_at')
        )
