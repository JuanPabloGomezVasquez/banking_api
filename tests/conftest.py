from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Account
from apps.customers.models import Customer


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def customer(db):
    return Customer.objects.create(
        first_name="John",
        last_name="Doe",
        age=30,
        phone="1234567890",
        document_id="DOC-001",
        email="john@example.com",
    )


@pytest.fixture
def second_customer(db):
    return Customer.objects.create(
        first_name="Jane",
        last_name="Smith",
        age=25,
        phone="0987654321",
        document_id="DOC-002",
        email="jane@example.com",
    )


@pytest.fixture
def active_account(customer):
    return Account.objects.create(
        customer=customer,
        account_number="ACC-TEST-001",
        balance=Decimal("1000.00"),
        status=Account.Status.ACTIVE,
    )


@pytest.fixture
def second_account(customer):
    return Account.objects.create(
        customer=customer,
        account_number="ACC-TEST-002",
        balance=Decimal("500.00"),
        status=Account.Status.ACTIVE,
    )


@pytest.fixture
def blocked_account(customer):
    return Account.objects.create(
        customer=customer,
        account_number="ACC-TEST-003",
        balance=Decimal("200.00"),
        status=Account.Status.BLOCKED,
    )


@pytest.fixture
def zero_balance_account(customer):
    return Account.objects.create(
        customer=customer,
        account_number="ACC-TEST-004",
        balance=Decimal("0.00"),
        status=Account.Status.ACTIVE,
    )
