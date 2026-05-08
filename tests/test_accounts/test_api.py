import uuid

import pytest
from rest_framework import status

from apps.accounts.models import Account


def accounts_url(customer_pk):
    return f"/api/v1/customers/{customer_pk}/accounts/"


def account_detail_url(pk):
    return f"/api/v1/accounts/{pk}/"


# ---------------------------------------------------------------------------
# Create account
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCreateAccount:
    def test_success_returns_201(self, api_client, customer):
        resp = api_client.post(accounts_url(customer.id))
        assert resp.status_code == status.HTTP_201_CREATED

    def test_response_has_account_number(self, api_client, customer):
        resp = api_client.post(accounts_url(customer.id))
        assert "account_number" in resp.data
        assert resp.data["account_number"].startswith("ACC-")

    def test_new_account_is_active_and_zero_balance(self, api_client, customer):
        resp = api_client.post(accounts_url(customer.id))
        assert resp.data["status"] == Account.Status.ACTIVE
        assert resp.data["balance"] == "0.00"

    def test_account_persisted_in_db(self, api_client, customer):
        resp = api_client.post(accounts_url(customer.id))
        assert Account.objects.filter(id=resp.data["id"]).exists()

    def test_multiple_accounts_have_unique_numbers(self, api_client, customer):
        r1 = api_client.post(accounts_url(customer.id))
        r2 = api_client.post(accounts_url(customer.id))
        assert r1.data["account_number"] != r2.data["account_number"]

    def test_nonexistent_customer_returns_404(self, api_client, db):
        resp = api_client.post(accounts_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "CUSTOMER_NOT_FOUND"

    def test_soft_deleted_customer_returns_404(self, api_client, customer):
        customer.soft_delete()
        resp = api_client.post(accounts_url(customer.id))
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_account_linked_to_customer(self, api_client, customer):
        resp = api_client.post(accounts_url(customer.id))
        account = Account.objects.get(id=resp.data["id"])
        assert account.customer_id == customer.id


# ---------------------------------------------------------------------------
# List accounts
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestListAccounts:
    def test_success_returns_200(self, api_client, customer, active_account):
        resp = api_client.get(accounts_url(customer.id))
        assert resp.status_code == status.HTTP_200_OK

    def test_returns_correct_account(self, api_client, customer, active_account):
        resp = api_client.get(accounts_url(customer.id))
        ids = [a["id"] for a in resp.data]
        assert str(active_account.id) in ids

    def test_empty_when_customer_has_no_accounts(self, api_client, customer):
        resp = api_client.get(accounts_url(customer.id))
        assert resp.data == []

    def test_excludes_soft_deleted_accounts(self, api_client, customer, active_account):
        active_account.soft_delete()
        resp = api_client.get(accounts_url(customer.id))
        ids = [a["id"] for a in resp.data]
        assert str(active_account.id) not in ids

    def test_nonexistent_customer_returns_404(self, api_client, db):
        resp = api_client.get(accounts_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "CUSTOMER_NOT_FOUND"

    def test_does_not_return_other_customers_accounts(
        self, api_client, customer, second_customer
    ):
        other_account = Account.objects.create(
            customer=second_customer,
            account_number="ACC-OTHER-001",
        )
        resp = api_client.get(accounts_url(customer.id))
        ids = [a["id"] for a in resp.data]
        assert str(other_account.id) not in ids


# ---------------------------------------------------------------------------
# Account detail
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAccountDetail:
    def test_success_returns_200(self, api_client, active_account):
        resp = api_client.get(account_detail_url(active_account.id))
        assert resp.status_code == status.HTTP_200_OK

    def test_response_contains_expected_fields(self, api_client, active_account):
        resp = api_client.get(account_detail_url(active_account.id))
        for field in ("id", "account_number", "balance", "status"):
            assert field in resp.data

    def test_returns_correct_account(self, api_client, active_account):
        resp = api_client.get(account_detail_url(active_account.id))
        assert resp.data["id"] == str(active_account.id)
        assert resp.data["account_number"] == active_account.account_number

    def test_nonexistent_account_returns_404(self, api_client, db):
        resp = api_client.get(account_detail_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_soft_deleted_account_returns_404(self, api_client, active_account):
        active_account.soft_delete()
        resp = api_client.get(account_detail_url(active_account.id))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
