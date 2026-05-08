import uuid
from decimal import Decimal

import pytest
from rest_framework import status

from apps.transactions.models import Transaction
from apps.transactions.services import DepositService, TransferService, WithdrawalService

TRANSFER_URL = "/api/v1/transfers/"


def deposit_url(account_pk):
    return f"/api/v1/accounts/{account_pk}/deposit/"


def withdrawal_url(account_pk):
    return f"/api/v1/accounts/{account_pk}/withdraw/"


def withdrawals_history_url(customer_pk):
    return f"/api/v1/customers/{customer_pk}/withdrawals/"


def transfers_history_url(customer_pk):
    return f"/api/v1/customers/{customer_pk}/transfers/"


# ---------------------------------------------------------------------------
# Deposit endpoint
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDepositEndpoint:
    def test_success_returns_200(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "500.00"}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_response_has_expected_fields(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "500.00"}, format="json")
        for field in ("id", "account_number", "amount", "balance_after", "status"):
            assert field in resp.data

    def test_balance_after_reflects_addition(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "200.00"}, format="json")
        assert Decimal(resp.data["balance_after"]) == Decimal("1200.00")

    def test_deposit_into_zero_balance_account(self, api_client, zero_balance_account):
        resp = api_client.post(deposit_url(zero_balance_account.id), {"amount": "1000.00"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert Decimal(resp.data["balance_after"]) == Decimal("1000.00")

    def test_status_is_success(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "100.00"}, format="json")
        assert resp.data["status"] == Transaction.Status.SUCCESS

    def test_zero_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "0.00"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_negative_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {"amount": "-50.00"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(deposit_url(active_account.id), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_account_not_found_returns_404(self, api_client, db):
        resp = api_client.post(deposit_url(uuid.uuid4()), {"amount": "100.00"}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "ACCOUNT_NOT_FOUND"

    def test_blocked_account_returns_409(self, api_client, blocked_account):
        resp = api_client.post(deposit_url(blocked_account.id), {"amount": "100.00"}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "ACCOUNT_BLOCKED"

    def test_deposit_updates_balance_in_db(self, api_client, active_account):
        api_client.post(deposit_url(active_account.id), {"amount": "300.00"}, format="json")
        active_account.refresh_from_db()
        assert active_account.balance == Decimal("1300.00")

    def test_deposit_enables_subsequent_withdrawal(self, api_client, zero_balance_account):
        api_client.post(deposit_url(zero_balance_account.id), {"amount": "500.00"}, format="json")
        resp = api_client.post(withdrawal_url(zero_balance_account.id), {"amount": "200.00"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert Decimal(resp.data["balance_after"]) == Decimal("300.00")


# ---------------------------------------------------------------------------
# Withdrawal endpoint
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestWithdrawalEndpoint:
    def test_success_returns_200(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "100.00"}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_response_has_expected_fields(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "100.00"}, format="json")
        for field in ("id", "account_number", "amount", "balance_after", "status"):
            assert field in resp.data

    def test_response_status_is_success(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "100.00"}, format="json")
        assert resp.data["status"] == Transaction.Status.SUCCESS

    def test_balance_after_reflects_deduction(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "400.00"}, format="json")
        assert Decimal(resp.data["balance_after"]) == Decimal("600.00")

    def test_zero_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "0.00"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_negative_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": "-10.00"}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_amount_returns_400(self, api_client, active_account):
        resp = api_client.post(withdrawal_url(active_account.id), {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_account_not_found_returns_404(self, api_client, db):
        resp = api_client.post(withdrawal_url(uuid.uuid4()), {"amount": "100.00"}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "ACCOUNT_NOT_FOUND"

    def test_blocked_account_returns_409(self, api_client, blocked_account):
        resp = api_client.post(withdrawal_url(blocked_account.id), {"amount": "50.00"}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "ACCOUNT_BLOCKED"

    def test_insufficient_balance_returns_409(self, api_client, active_account):
        excess = str(active_account.balance + Decimal("0.01"))
        resp = api_client.post(withdrawal_url(active_account.id), {"amount": excess}, format="json")
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "INSUFFICIENT_BALANCE"

    def test_withdrawal_updates_balance_in_db(self, api_client, active_account):
        api_client.post(withdrawal_url(active_account.id), {"amount": "100.00"}, format="json")
        active_account.refresh_from_db()
        assert active_account.balance == Decimal("900.00")

    def test_zero_balance_account_cannot_withdraw(self, api_client, zero_balance_account):
        resp = api_client.post(
            withdrawal_url(zero_balance_account.id), {"amount": "0.01"}, format="json"
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "INSUFFICIENT_BALANCE"


# ---------------------------------------------------------------------------
# Transfer endpoint
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestTransferEndpoint:
    def _payload(self, source, destination, amount="200.00"):
        return {
            "source_account_id": str(source.id),
            "destination_account_id": str(destination.id),
            "amount": amount,
        }

    def test_success_returns_200(self, api_client, active_account, second_account):
        resp = api_client.post(TRANSFER_URL, self._payload(active_account, second_account), format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_response_has_expected_fields(self, api_client, active_account, second_account):
        resp = api_client.post(TRANSFER_URL, self._payload(active_account, second_account), format="json")
        for field in (
            "id", "source_account_number", "destination_account_number",
            "amount", "source_balance_after", "destination_balance_after", "status",
        ):
            assert field in resp.data

    def test_response_status_is_success(self, api_client, active_account, second_account):
        resp = api_client.post(TRANSFER_URL, self._payload(active_account, second_account), format="json")
        assert resp.data["status"] == Transaction.Status.SUCCESS

    def test_source_balance_after_is_correct(self, api_client, active_account, second_account):
        resp = api_client.post(
            TRANSFER_URL, self._payload(active_account, second_account, "300.00"), format="json"
        )
        assert Decimal(resp.data["source_balance_after"]) == Decimal("700.00")

    def test_destination_balance_after_is_correct(self, api_client, active_account, second_account):
        resp = api_client.post(
            TRANSFER_URL, self._payload(active_account, second_account, "200.00"), format="json"
        )
        assert Decimal(resp.data["destination_balance_after"]) == Decimal("700.00")

    def test_same_account_returns_400(self, api_client, active_account):
        payload = {
            "source_account_id": str(active_account.id),
            "destination_account_id": str(active_account.id),
            "amount": "100.00",
        }
        resp = api_client.post(TRANSFER_URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_source_not_found_returns_404(self, api_client, second_account):
        payload = {
            "source_account_id": str(uuid.uuid4()),
            "destination_account_id": str(second_account.id),
            "amount": "100.00",
        }
        resp = api_client.post(TRANSFER_URL, payload, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "ACCOUNT_NOT_FOUND"

    def test_destination_not_found_returns_404(self, api_client, active_account):
        payload = {
            "source_account_id": str(active_account.id),
            "destination_account_id": str(uuid.uuid4()),
            "amount": "100.00",
        }
        resp = api_client.post(TRANSFER_URL, payload, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "ACCOUNT_NOT_FOUND"

    def test_source_blocked_returns_409(self, api_client, blocked_account, second_account):
        resp = api_client.post(
            TRANSFER_URL, self._payload(blocked_account, second_account), format="json"
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "ACCOUNT_BLOCKED"

    def test_destination_blocked_returns_409(self, api_client, active_account, blocked_account):
        resp = api_client.post(
            TRANSFER_URL, self._payload(active_account, blocked_account), format="json"
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "ACCOUNT_BLOCKED"

    def test_insufficient_balance_returns_409(self, api_client, active_account, second_account):
        excess = str(active_account.balance + Decimal("0.01"))
        resp = api_client.post(
            TRANSFER_URL, self._payload(active_account, second_account, excess), format="json"
        )
        assert resp.status_code == status.HTTP_409_CONFLICT
        assert resp.data["error"] == "INSUFFICIENT_BALANCE"

    def test_missing_fields_returns_400(self, api_client, db):
        resp = api_client.post(TRANSFER_URL, {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_zero_amount_returns_400(self, api_client, active_account, second_account):
        resp = api_client.post(
            TRANSFER_URL, self._payload(active_account, second_account, "0.00"), format="json"
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_transfer_updates_db_balances(self, api_client, active_account, second_account):
        api_client.post(
            TRANSFER_URL, self._payload(active_account, second_account, "200.00"), format="json"
        )
        active_account.refresh_from_db()
        second_account.refresh_from_db()
        assert active_account.balance == Decimal("800.00")
        assert second_account.balance == Decimal("700.00")


# ---------------------------------------------------------------------------
# History endpoints
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestWithdrawalsHistory:
    def test_returns_200_for_valid_customer(self, api_client, customer):
        resp = api_client.get(withdrawals_history_url(customer.id))
        assert resp.status_code == status.HTTP_200_OK

    def test_empty_when_no_withdrawals(self, api_client, customer):
        resp = api_client.get(withdrawals_history_url(customer.id))
        assert resp.data["count"] == 0

    def test_returns_withdrawal_after_one_is_made(self, api_client, customer, active_account):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        resp = api_client.get(withdrawals_history_url(customer.id))
        assert resp.data["count"] == 1

    def test_response_contains_transaction_fields(self, api_client, customer, active_account):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        resp = api_client.get(withdrawals_history_url(customer.id))
        tx = resp.data["results"][0]
        for field in ("id", "type", "amount", "status", "source_account_number", "created_at"):
            assert field in tx

    def test_type_is_always_withdrawal(self, api_client, customer, active_account):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        resp = api_client.get(withdrawals_history_url(customer.id))
        for tx in resp.data["results"]:
            assert tx["type"] == Transaction.Type.WITHDRAWAL

    def test_transfers_not_included_in_withdrawal_history(
        self, api_client, customer, active_account, second_account
    ):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        resp = api_client.get(withdrawals_history_url(customer.id))
        assert resp.data["count"] == 0

    def test_paginated_response(self, api_client, customer, active_account):
        for _ in range(3):
            WithdrawalService.execute(active_account.id, Decimal("10.00"))
        resp = api_client.get(withdrawals_history_url(customer.id), {"page_size": 2})
        assert resp.data["count"] == 3
        assert len(resp.data["results"]) == 2
        assert resp.data["next"] is not None

    def test_nonexistent_customer_returns_404(self, api_client, db):
        resp = api_client.get(withdrawals_history_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "CUSTOMER_NOT_FOUND"


@pytest.mark.django_db
class TestTransfersHistory:
    def test_returns_200_for_valid_customer(self, api_client, customer):
        resp = api_client.get(transfers_history_url(customer.id))
        assert resp.status_code == status.HTTP_200_OK

    def test_empty_when_no_transfers(self, api_client, customer):
        resp = api_client.get(transfers_history_url(customer.id))
        assert resp.data["count"] == 0

    def test_returns_transfer_after_one_is_made(
        self, api_client, customer, active_account, second_account
    ):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        resp = api_client.get(transfers_history_url(customer.id))
        assert resp.data["count"] == 1

    def test_response_contains_destination_account_number(
        self, api_client, customer, active_account, second_account
    ):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        resp = api_client.get(transfers_history_url(customer.id))
        tx = resp.data["results"][0]
        assert tx["destination_account_number"] == second_account.account_number

    def test_type_is_always_transfer(
        self, api_client, customer, active_account, second_account
    ):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        resp = api_client.get(transfers_history_url(customer.id))
        for tx in resp.data["results"]:
            assert tx["type"] == Transaction.Type.TRANSFER

    def test_withdrawals_not_included_in_transfer_history(
        self, api_client, customer, active_account
    ):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        resp = api_client.get(transfers_history_url(customer.id))
        assert resp.data["count"] == 0

    def test_nonexistent_customer_returns_404(self, api_client, db):
        resp = api_client.get(transfers_history_url(uuid.uuid4()))
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert resp.data["error"] == "CUSTOMER_NOT_FOUND"

    def test_created_at_field_present(
        self, api_client, customer, active_account, second_account
    ):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        resp = api_client.get(transfers_history_url(customer.id))
        assert "created_at" in resp.data["results"][0]
