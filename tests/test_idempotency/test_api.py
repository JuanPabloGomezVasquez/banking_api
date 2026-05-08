import uuid
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework import status

from apps.idempotency.models import IdempotencyKey
from apps.transactions.models import Transaction

DEPOSIT_URL = '/api/v1/accounts/{}/deposit/'
WITHDRAW_URL = '/api/v1/accounts/{}/withdraw/'
TRANSFER_URL = '/api/v1/transfers/'


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def idem_header(key=None):
    """Build kwargs for DRF test client with an Idempotency-Key header."""
    return {'HTTP_IDEMPOTENCY_KEY': key or str(uuid.uuid4())}


# ---------------------------------------------------------------------------
# Deposit idempotency
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDepositIdempotency:
    def test_duplicate_returns_200(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(active_account.id)

        r1 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        r2 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        assert r1.status_code == status.HTTP_200_OK
        assert r2.status_code == status.HTTP_200_OK

    def test_duplicate_returns_same_transaction_id(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(active_account.id)

        r1 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        r2 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        assert r1.data['id'] == r2.data['id']

    def test_duplicate_creates_only_one_transaction(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(active_account.id)

        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.DEPOSIT,
        ).count() == 1

    def test_duplicate_applies_balance_only_once(self, api_client, active_account):
        initial = active_account.balance
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(active_account.id)

        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        active_account.refresh_from_db()
        assert active_account.balance == initial + Decimal('100.00')

    def test_different_keys_create_independent_transactions(self, api_client, active_account):
        url = DEPOSIT_URL.format(active_account.id)

        api_client.post(url, {'amount': '50.00'}, format='json', **idem_header())
        api_client.post(url, {'amount': '50.00'}, format='json', **idem_header())

        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.DEPOSIT,
        ).count() == 2

    def test_same_key_different_payload_returns_422(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(active_account.id)

        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        r2 = api_client.post(url, {'amount': '200.00'}, format='json', **idem_header(key))

        assert r2.status_code == 422
        assert r2.data['error'] == 'IDEMPOTENCY_MISMATCH'

    def test_in_flight_key_returns_409(self, api_client, active_account):
        key = str(uuid.uuid4())
        IdempotencyKey.objects.create(
            key=key,
            operation='DEPOSIT',
            request_hash='abc123',
            expires_at=timezone.now() + timezone.timedelta(hours=24),
        )

        r = api_client.post(
            DEPOSIT_URL.format(active_account.id),
            {'amount': '100.00'},
            format='json',
            **idem_header(key),
        )

        assert r.status_code == status.HTTP_409_CONFLICT
        assert r.data['error'] == 'IDEMPOTENCY_CONFLICT'

    def test_no_key_operates_normally(self, api_client, active_account):
        r = api_client.post(
            DEPOSIT_URL.format(active_account.id),
            {'amount': '100.00'},
            format='json',
        )
        assert r.status_code == status.HTTP_200_OK

    def test_no_key_creates_no_idempotency_record(self, api_client, active_account):
        api_client.post(
            DEPOSIT_URL.format(active_account.id),
            {'amount': '100.00'},
            format='json',
        )
        assert IdempotencyKey.objects.count() == 0

    def test_with_key_creates_idempotency_record(self, api_client, active_account):
        key = str(uuid.uuid4())
        api_client.post(
            DEPOSIT_URL.format(active_account.id),
            {'amount': '100.00'},
            format='json',
            **idem_header(key),
        )
        assert IdempotencyKey.objects.filter(key=key).exists()

    def test_failed_request_deletes_key_allowing_retry(self, api_client, blocked_account):
        key = str(uuid.uuid4())
        url = DEPOSIT_URL.format(blocked_account.id)

        r1 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        assert r1.status_code == status.HTTP_409_CONFLICT
        assert not IdempotencyKey.objects.filter(key=key).exists()

        # Retry with the same key should not be blocked
        r2 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        assert r2.status_code == status.HTTP_409_CONFLICT

    def test_expired_key_is_treated_as_new(self, api_client, active_account):
        key = str(uuid.uuid4())
        # Create an already-expired record
        IdempotencyKey.objects.create(
            key=key,
            operation='DEPOSIT',
            request_hash='oldhash',
            response_status=200,
            response_body={'id': 'old-id'},
            expires_at=timezone.now() - timezone.timedelta(seconds=1),
        )

        r = api_client.post(
            DEPOSIT_URL.format(active_account.id),
            {'amount': '100.00'},
            format='json',
            **idem_header(key),
        )
        assert r.status_code == status.HTTP_200_OK
        assert r.data['id'] != 'old-id'


# ---------------------------------------------------------------------------
# Withdrawal idempotency
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestWithdrawalIdempotency:
    def test_duplicate_returns_same_transaction_id(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = WITHDRAW_URL.format(active_account.id)

        r1 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        r2 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        assert r1.status_code == status.HTTP_200_OK
        assert r1.data['id'] == r2.data['id']

    def test_duplicate_creates_only_one_transaction(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = WITHDRAW_URL.format(active_account.id)

        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))

        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.WITHDRAWAL,
        ).count() == 1

    def test_duplicate_debits_balance_only_once(self, api_client, active_account):
        initial = active_account.balance
        key = str(uuid.uuid4())
        url = WITHDRAW_URL.format(active_account.id)

        api_client.post(url, {'amount': '300.00'}, format='json', **idem_header(key))
        api_client.post(url, {'amount': '300.00'}, format='json', **idem_header(key))

        active_account.refresh_from_db()
        assert active_account.balance == initial - Decimal('300.00')

    def test_failed_request_allows_retry_with_same_key(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = WITHDRAW_URL.format(active_account.id)
        excess = str(active_account.balance + Decimal('1'))

        r1 = api_client.post(url, {'amount': excess}, format='json', **idem_header(key))
        assert r1.status_code == status.HTTP_409_CONFLICT
        assert not IdempotencyKey.objects.filter(key=key).exists()

        # Fix the amount and retry with the same key — should succeed
        r2 = api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        assert r2.status_code == status.HTTP_200_OK

    def test_same_key_different_payload_returns_422(self, api_client, active_account):
        key = str(uuid.uuid4())
        url = WITHDRAW_URL.format(active_account.id)

        api_client.post(url, {'amount': '100.00'}, format='json', **idem_header(key))
        r2 = api_client.post(url, {'amount': '50.00'}, format='json', **idem_header(key))

        assert r2.status_code == 422


# ---------------------------------------------------------------------------
# Transfer idempotency
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestTransferIdempotency:
    def test_duplicate_returns_same_transaction_id(self, api_client, active_account, second_account):
        key = str(uuid.uuid4())
        payload = {
            'source_account_id': str(active_account.id),
            'destination_account_id': str(second_account.id),
            'amount': '200.00',
        }

        r1 = api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))
        r2 = api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))

        assert r1.status_code == status.HTTP_200_OK
        assert r1.data['id'] == r2.data['id']

    def test_duplicate_creates_only_one_transaction(self, api_client, active_account, second_account):
        key = str(uuid.uuid4())
        payload = {
            'source_account_id': str(active_account.id),
            'destination_account_id': str(second_account.id),
            'amount': '200.00',
        }

        api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))
        api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))

        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.TRANSFER,
        ).count() == 1

    def test_duplicate_moves_funds_only_once(self, api_client, active_account, second_account):
        src_initial = active_account.balance
        dst_initial = second_account.balance
        key = str(uuid.uuid4())
        payload = {
            'source_account_id': str(active_account.id),
            'destination_account_id': str(second_account.id),
            'amount': '200.00',
        }

        api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))
        api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))

        active_account.refresh_from_db()
        second_account.refresh_from_db()
        assert active_account.balance == src_initial - Decimal('200.00')
        assert second_account.balance == dst_initial + Decimal('200.00')

    def test_same_key_different_payload_returns_422(self, api_client, active_account, second_account):
        key = str(uuid.uuid4())
        base_payload = {
            'source_account_id': str(active_account.id),
            'destination_account_id': str(second_account.id),
        }

        api_client.post(
            TRANSFER_URL,
            {**base_payload, 'amount': '100.00'},
            format='json',
            **idem_header(key),
        )
        r2 = api_client.post(
            TRANSFER_URL,
            {**base_payload, 'amount': '200.00'},
            format='json',
            **idem_header(key),
        )

        assert r2.status_code == 422

    def test_failed_transfer_allows_retry_with_same_key(self, api_client, active_account, second_account):
        key = str(uuid.uuid4())
        excess = str(active_account.balance + Decimal('1'))
        payload = {
            'source_account_id': str(active_account.id),
            'destination_account_id': str(second_account.id),
            'amount': excess,
        }

        r1 = api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))
        assert r1.status_code == status.HTTP_409_CONFLICT
        assert not IdempotencyKey.objects.filter(key=key).exists()

        # Retry with same key and valid amount — should succeed
        payload['amount'] = '100.00'
        r2 = api_client.post(TRANSFER_URL, payload, format='json', **idem_header(key))
        assert r2.status_code == status.HTTP_200_OK
