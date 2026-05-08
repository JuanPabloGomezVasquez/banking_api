import uuid

import pytest
from rest_framework import status

from apps.accounts.models import Account
from apps.customers.models import Customer

CUSTOMERS_URL = "/api/v1/customers/"


def detail_url(pk):
    return f"/api/v1/customers/{pk}/"


@pytest.fixture
def payload():
    return {
        "first_name": "Maria",
        "last_name": "Lopez",
        "age": 28,
        "phone": "3001112233",
        "document_id": "CC-NEW-001",
        "email": "maria@example.com",
    }


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCreateCustomer:
    def test_success_returns_201(self, api_client, payload):
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

    def test_response_contains_id(self, api_client, payload):
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert "id" in resp.data

    def test_is_active_true_on_creation(self, api_client, payload):
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.data["is_active"] is True

    def test_age_exactly_18_accepted(self, api_client, payload):
        payload["age"] = 18
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

    def test_age_below_18_rejected(self, api_client, payload):
        payload["age"] = 17
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_duplicate_email_rejected(self, api_client, payload, customer):
        payload["email"] = customer.email
        payload["document_id"] = "CC-UNIQ-001"
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_duplicate_document_id_rejected(self, api_client, payload, customer):
        payload["document_id"] = customer.document_id
        payload["email"] = "unique@example.com"
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_email_format_rejected(self, api_client, payload):
        payload["email"] = "not-an-email"
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_required_fields_rejected(self, api_client):
        resp = api_client.post(CUSTOMERS_URL, {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_soft_deleted_email_still_blocked_by_db_constraint(self, api_client, payload, customer):
        """The DB UNIQUE constraint on email rejects reuse even for soft-deleted records.
        DRF's UniqueValidator runs without the is_active filter and enforces this."""
        customer.soft_delete()
        payload["email"] = customer.email
        payload["document_id"] = "CC-REUSE-001"
        resp = api_client.post(CUSTOMERS_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestListCustomers:
    def test_empty_list(self, api_client, db):
        resp = api_client.get(CUSTOMERS_URL)
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] == 0
        assert resp.data["results"] == []

    def test_returns_active_customers(self, api_client, customer):
        resp = api_client.get(CUSTOMERS_URL)
        assert resp.status_code == status.HTTP_200_OK
        ids = [c["id"] for c in resp.data["results"]]
        assert str(customer.id) in ids

    def test_excludes_soft_deleted_customers(self, api_client, customer):
        customer.soft_delete()
        resp = api_client.get(CUSTOMERS_URL)
        ids = [c["id"] for c in resp.data["results"]]
        assert str(customer.id) not in ids

    def test_response_fields_present(self, api_client, customer):
        resp = api_client.get(CUSTOMERS_URL)
        c = resp.data["results"][0]
        for field in ("id", "first_name", "last_name", "email", "is_active"):
            assert field in c


# ---------------------------------------------------------------------------
# Retrieve
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestRetrieveCustomer:
    def test_success_returns_200(self, api_client, customer):
        resp = api_client.get(detail_url(customer.id))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["id"] == str(customer.id)

    def test_nonexistent_returns_404(self, api_client, db):
        resp = api_client.get(detail_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_soft_deleted_returns_404(self, api_client, customer):
        customer.soft_delete()
        resp = api_client.get(detail_url(customer.id))
        assert resp.status_code == status.HTTP_404_NOT_FOUND


# ---------------------------------------------------------------------------
# Update (PUT / PATCH)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestUpdateCustomer:
    def test_partial_update_phone(self, api_client, customer):
        resp = api_client.patch(detail_url(customer.id), {"phone": "9999999999"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["phone"] == "9999999999"

    def test_full_update_success(self, api_client, customer):
        data = {
            "first_name": "Carlos",
            "last_name": "Ruiz",
            "age": 40,
            "phone": "5555555555",
            "document_id": customer.document_id,
            "email": customer.email,
        }
        resp = api_client.put(detail_url(customer.id), data, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["first_name"] == "Carlos"

    def test_update_age_below_18_rejected(self, api_client, customer):
        resp = api_client.patch(detail_url(customer.id), {"age": 16}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_email_to_another_customer_email_rejected(
        self, api_client, customer, second_customer
    ):
        resp = api_client.patch(
            detail_url(customer.id), {"email": second_customer.email}, format="json"
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_own_email_allowed(self, api_client, customer):
        """PUT/PATCH with the same email should not raise a uniqueness error."""
        resp = api_client.patch(
            detail_url(customer.id), {"email": customer.email}, format="json"
        )
        assert resp.status_code == status.HTTP_200_OK


# ---------------------------------------------------------------------------
# Delete (soft delete)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDeleteCustomer:
    def test_returns_204(self, api_client, customer):
        resp = api_client.delete(detail_url(customer.id))
        assert resp.status_code == status.HTTP_204_NO_CONTENT

    def test_customer_marked_inactive(self, api_client, customer):
        api_client.delete(detail_url(customer.id))
        customer.refresh_from_db()
        assert customer.is_active is False

    def test_customer_record_still_in_db(self, api_client, customer):
        api_client.delete(detail_url(customer.id))
        assert Customer.objects.filter(pk=customer.pk).exists()

    def test_active_accounts_become_blocked(self, api_client, customer, active_account):
        api_client.delete(detail_url(customer.id))
        active_account.refresh_from_db()
        assert active_account.status == Account.Status.BLOCKED

    def test_already_blocked_account_stays_blocked(self, api_client, customer, blocked_account):
        api_client.delete(detail_url(customer.id))
        blocked_account.refresh_from_db()
        assert blocked_account.status == Account.Status.BLOCKED

    def test_deleted_customer_not_in_list(self, api_client, customer):
        api_client.delete(detail_url(customer.id))
        resp = api_client.get(CUSTOMERS_URL)
        ids = [c["id"] for c in resp.data["results"]]
        assert str(customer.id) not in ids

    def test_deleted_customer_detail_returns_404(self, api_client, customer):
        api_client.delete(detail_url(customer.id))
        resp = api_client.get(detail_url(customer.id))
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_nonexistent_customer_delete_returns_404(self, api_client, db):
        resp = api_client.delete(detail_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
