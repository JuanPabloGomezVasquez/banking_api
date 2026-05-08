import random
import string
from datetime import datetime

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.customers.models import Customer
from core.exceptions import CustomerNotFoundError
from .models import Account
from .serializers import AccountSerializer


def _generate_account_number() -> str:
    date_str = datetime.now().strftime('%Y%m%d')
    suffix = ''.join(random.choices(string.digits, k=6))
    return f'ACC-{date_str}-{suffix}'


class CustomerAccountsView(APIView):
    def _get_customer(self, customer_pk):
        try:
            return Customer.objects.get(pk=customer_pk, is_active=True)
        except Customer.DoesNotExist:
            raise CustomerNotFoundError()

    def get(self, request, customer_pk):
        self._get_customer(customer_pk)
        accounts = Account.objects.filter(
            customer_id=customer_pk, is_active=True
        ).order_by('-created_at')
        serializer = AccountSerializer(accounts, many=True)
        return Response(serializer.data)

    def post(self, request, customer_pk):
        customer = self._get_customer(customer_pk)

        account_number = _generate_account_number()
        while Account.objects.filter(account_number=account_number).exists():
            account_number = _generate_account_number()

        account = Account.objects.create(
            customer=customer,
            account_number=account_number,
        )
        return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


class AccountDetailView(RetrieveAPIView):
    serializer_class = AccountSerializer
    queryset = Account.objects.filter(is_active=True)
