import uuid
from decimal import Decimal

import pytest

from apps.audit.models import AuditLog
from apps.transactions.models import Transaction
from apps.transactions.services import DepositService, TransferService, WithdrawalService
from core.exceptions import (
    AccountBlockedError,
    AccountNotFoundError,
    InsufficientBalanceError,
    InvalidAmountError,
    SameAccountTransferError,
)


# ---------------------------------------------------------------------------
# WithdrawalService
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestWithdrawalServiceHappyPath:
    def test_returns_transaction_object(self, active_account):
        tx = WithdrawalService.execute(active_account.id, Decimal("100.00"))
        assert isinstance(tx, Transaction)

    def test_transaction_type_is_withdrawal(self, active_account):
        tx = WithdrawalService.execute(active_account.id, Decimal("100.00"))
        assert tx.type == Transaction.Type.WITHDRAWAL

    def test_transaction_status_is_success(self, active_account):
        tx = WithdrawalService.execute(active_account.id, Decimal("100.00"))
        assert tx.status == Transaction.Status.SUCCESS

    def test_transaction_amount_matches_request(self, active_account):
        tx = WithdrawalService.execute(active_account.id, Decimal("150.00"))
        assert tx.amount == Decimal("150.00")

    def test_balance_decreases_by_amount(self, active_account):
        initial = active_account.balance
        WithdrawalService.execute(active_account.id, Decimal("300.00"))
        active_account.refresh_from_db()
        assert active_account.balance == initial - Decimal("300.00")

    def test_exact_balance_withdrawal_succeeds(self, active_account):
        tx = WithdrawalService.execute(active_account.id, active_account.balance)
        assert tx.status == Transaction.Status.SUCCESS
        active_account.refresh_from_db()
        assert active_account.balance == Decimal("0.00")

    def test_transaction_record_persisted(self, active_account):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.WITHDRAWAL,
            status=Transaction.Status.SUCCESS,
        ).exists()

    def test_success_audit_log_created(self, active_account):
        WithdrawalService.execute(active_account.id, Decimal("50.00"))
        assert AuditLog.objects.filter(
            operation="WITHDRAWAL",
            status=AuditLog.Status.SUCCESS,
        ).exists()

    def test_source_account_cached_on_returned_tx(self, active_account):
        tx = WithdrawalService.execute(active_account.id, Decimal("50.00"))
        assert tx.source_account.account_number == active_account.account_number


@pytest.mark.django_db
class TestWithdrawalServiceValidation:
    def test_zero_amount_raises_invalid_amount(self, active_account):
        with pytest.raises(InvalidAmountError):
            WithdrawalService.execute(active_account.id, Decimal("0.00"))

    def test_negative_amount_raises_invalid_amount(self, active_account):
        with pytest.raises(InvalidAmountError):
            WithdrawalService.execute(active_account.id, Decimal("-1.00"))

    def test_invalid_amount_does_not_write_audit_log(self, active_account):
        with pytest.raises(InvalidAmountError):
            WithdrawalService.execute(active_account.id, Decimal("0.00"))
        assert not AuditLog.objects.filter(operation="WITHDRAWAL").exists()


@pytest.mark.django_db
class TestWithdrawalServiceErrors:
    def test_account_not_found_raises(self, db):
        with pytest.raises(AccountNotFoundError):
            WithdrawalService.execute(uuid.uuid4(), Decimal("100.00"))

    def test_blocked_account_raises(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            WithdrawalService.execute(blocked_account.id, Decimal("100.00"))

    def test_insufficient_balance_raises(self, active_account):
        excess = active_account.balance + Decimal("0.01")
        with pytest.raises(InsufficientBalanceError):
            WithdrawalService.execute(active_account.id, excess)

    def test_failure_audit_log_written_for_blocked(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            WithdrawalService.execute(blocked_account.id, Decimal("100.00"))
        assert AuditLog.objects.filter(
            operation="WITHDRAWAL",
            status=AuditLog.Status.FAILED,
        ).exists()

    def test_failure_audit_log_written_for_insufficient(self, active_account):
        with pytest.raises(InsufficientBalanceError):
            WithdrawalService.execute(active_account.id, active_account.balance + Decimal("1"))
        assert AuditLog.objects.filter(
            operation="WITHDRAWAL",
            status=AuditLog.Status.FAILED,
        ).exists()

    def test_balance_unchanged_on_blocked(self, blocked_account):
        initial = blocked_account.balance
        with pytest.raises(AccountBlockedError):
            WithdrawalService.execute(blocked_account.id, Decimal("10.00"))
        blocked_account.refresh_from_db()
        assert blocked_account.balance == initial

    def test_balance_unchanged_on_insufficient(self, active_account):
        initial = active_account.balance
        with pytest.raises(InsufficientBalanceError):
            WithdrawalService.execute(active_account.id, initial + Decimal("100"))
        active_account.refresh_from_db()
        assert active_account.balance == initial

    def test_no_transaction_created_on_blocked(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            WithdrawalService.execute(blocked_account.id, Decimal("10.00"))
        assert not Transaction.objects.filter(
            source_account=blocked_account,
            status=Transaction.Status.SUCCESS,
        ).exists()

    def test_no_transaction_created_on_insufficient(self, active_account):
        with pytest.raises(InsufficientBalanceError):
            WithdrawalService.execute(active_account.id, active_account.balance + Decimal("1"))
        assert not Transaction.objects.filter(
            source_account=active_account,
            status=Transaction.Status.SUCCESS,
        ).exists()


# ---------------------------------------------------------------------------
# TransferService
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestTransferServiceHappyPath:
    def test_returns_transaction_object(self, active_account, second_account):
        tx = TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        assert isinstance(tx, Transaction)

    def test_transaction_type_is_transfer(self, active_account, second_account):
        tx = TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        assert tx.type == Transaction.Type.TRANSFER

    def test_transaction_status_is_success(self, active_account, second_account):
        tx = TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        assert tx.status == Transaction.Status.SUCCESS

    def test_source_balance_decreases(self, active_account, second_account):
        initial = active_account.balance
        amount = Decimal("200.00")
        TransferService.execute(active_account.id, second_account.id, amount)
        active_account.refresh_from_db()
        assert active_account.balance == initial - amount

    def test_destination_balance_increases(self, active_account, second_account):
        initial = second_account.balance
        amount = Decimal("200.00")
        TransferService.execute(active_account.id, second_account.id, amount)
        second_account.refresh_from_db()
        assert second_account.balance == initial + amount

    def test_total_balance_is_conserved(self, active_account, second_account):
        total_before = active_account.balance + second_account.balance
        TransferService.execute(active_account.id, second_account.id, Decimal("300.00"))
        active_account.refresh_from_db()
        second_account.refresh_from_db()
        assert active_account.balance + second_account.balance == total_before

    def test_exact_balance_transfer_succeeds(self, active_account, second_account):
        tx = TransferService.execute(active_account.id, second_account.id, active_account.balance)
        assert tx.status == Transaction.Status.SUCCESS
        active_account.refresh_from_db()
        assert active_account.balance == Decimal("0.00")

    def test_transaction_linked_to_both_accounts(self, active_account, second_account):
        tx = TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        assert tx.source_account_id == active_account.id
        assert tx.destination_account_id == second_account.id

    def test_success_audit_log_created(self, active_account, second_account):
        TransferService.execute(active_account.id, second_account.id, Decimal("100.00"))
        assert AuditLog.objects.filter(
            operation="TRANSFER",
            status=AuditLog.Status.SUCCESS,
        ).exists()


@pytest.mark.django_db
class TestTransferServiceValidation:
    def test_zero_amount_raises(self, active_account, second_account):
        with pytest.raises(InvalidAmountError):
            TransferService.execute(active_account.id, second_account.id, Decimal("0.00"))

    def test_negative_amount_raises(self, active_account, second_account):
        with pytest.raises(InvalidAmountError):
            TransferService.execute(active_account.id, second_account.id, Decimal("-50.00"))

    def test_same_account_raises(self, active_account):
        with pytest.raises(SameAccountTransferError):
            TransferService.execute(active_account.id, active_account.id, Decimal("100.00"))

    def test_invalid_amount_no_audit_log(self, active_account, second_account):
        with pytest.raises(InvalidAmountError):
            TransferService.execute(active_account.id, second_account.id, Decimal("0.00"))
        assert not AuditLog.objects.filter(operation="TRANSFER").exists()

    def test_same_account_no_audit_log(self, active_account):
        with pytest.raises(SameAccountTransferError):
            TransferService.execute(active_account.id, active_account.id, Decimal("100.00"))
        assert not AuditLog.objects.filter(operation="TRANSFER").exists()


@pytest.mark.django_db
class TestTransferServiceErrors:
    def test_source_not_found_raises(self, second_account, db):
        with pytest.raises(AccountNotFoundError):
            TransferService.execute(uuid.uuid4(), second_account.id, Decimal("100.00"))

    def test_destination_not_found_raises(self, active_account, db):
        with pytest.raises(AccountNotFoundError):
            TransferService.execute(active_account.id, uuid.uuid4(), Decimal("100.00"))

    def test_source_blocked_raises(self, blocked_account, second_account):
        with pytest.raises(AccountBlockedError):
            TransferService.execute(blocked_account.id, second_account.id, Decimal("50.00"))

    def test_destination_blocked_raises(self, active_account, blocked_account):
        with pytest.raises(AccountBlockedError):
            TransferService.execute(active_account.id, blocked_account.id, Decimal("50.00"))

    def test_insufficient_balance_raises(self, active_account, second_account):
        excess = active_account.balance + Decimal("0.01")
        with pytest.raises(InsufficientBalanceError):
            TransferService.execute(active_account.id, second_account.id, excess)

    def test_failure_audit_log_written_for_blocked_destination(
        self, active_account, blocked_account
    ):
        with pytest.raises(AccountBlockedError):
            TransferService.execute(active_account.id, blocked_account.id, Decimal("50.00"))
        assert AuditLog.objects.filter(
            operation="TRANSFER",
            status=AuditLog.Status.FAILED,
        ).exists()

    def test_failure_audit_log_written_for_insufficient(self, active_account, second_account):
        with pytest.raises(InsufficientBalanceError):
            TransferService.execute(
                active_account.id, second_account.id, active_account.balance + Decimal("1")
            )
        assert AuditLog.objects.filter(
            operation="TRANSFER",
            status=AuditLog.Status.FAILED,
        ).exists()

    def test_no_balance_change_on_destination_blocked(self, active_account, blocked_account):
        src_initial = active_account.balance
        dst_initial = blocked_account.balance
        with pytest.raises(AccountBlockedError):
            TransferService.execute(active_account.id, blocked_account.id, Decimal("50.00"))
        active_account.refresh_from_db()
        blocked_account.refresh_from_db()
        assert active_account.balance == src_initial
        assert blocked_account.balance == dst_initial

    def test_no_balance_change_on_insufficient(self, active_account, second_account):
        src_initial = active_account.balance
        dst_initial = second_account.balance
        with pytest.raises(InsufficientBalanceError):
            TransferService.execute(
                active_account.id, second_account.id, active_account.balance + Decimal("1")
            )
        active_account.refresh_from_db()
        second_account.refresh_from_db()
        assert active_account.balance == src_initial
        assert second_account.balance == dst_initial

    def test_no_transaction_created_on_error(self, active_account, blocked_account):
        with pytest.raises(AccountBlockedError):
            TransferService.execute(active_account.id, blocked_account.id, Decimal("50.00"))
        assert not Transaction.objects.filter(
            source_account=active_account,
            status=Transaction.Status.SUCCESS,
        ).exists()


# ---------------------------------------------------------------------------
# DepositService
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDepositServiceHappyPath:
    def test_returns_transaction_object(self, active_account):
        tx = DepositService.execute(active_account.id, Decimal("500.00"))
        assert isinstance(tx, Transaction)

    def test_transaction_type_is_deposit(self, active_account):
        tx = DepositService.execute(active_account.id, Decimal("500.00"))
        assert tx.type == Transaction.Type.DEPOSIT

    def test_transaction_status_is_success(self, active_account):
        tx = DepositService.execute(active_account.id, Decimal("500.00"))
        assert tx.status == Transaction.Status.SUCCESS

    def test_balance_increases_by_amount(self, active_account):
        initial = active_account.balance
        DepositService.execute(active_account.id, Decimal("250.00"))
        active_account.refresh_from_db()
        assert active_account.balance == initial + Decimal("250.00")

    def test_deposit_into_zero_balance_account(self, zero_balance_account):
        DepositService.execute(zero_balance_account.id, Decimal("100.00"))
        zero_balance_account.refresh_from_db()
        assert zero_balance_account.balance == Decimal("100.00")

    def test_transaction_record_persisted(self, active_account):
        DepositService.execute(active_account.id, Decimal("100.00"))
        assert Transaction.objects.filter(
            source_account=active_account,
            type=Transaction.Type.DEPOSIT,
            status=Transaction.Status.SUCCESS,
        ).exists()

    def test_success_audit_log_created(self, active_account):
        DepositService.execute(active_account.id, Decimal("100.00"))
        assert AuditLog.objects.filter(
            operation="DEPOSIT",
            status=AuditLog.Status.SUCCESS,
        ).exists()

    def test_source_account_cached_on_returned_tx(self, active_account):
        tx = DepositService.execute(active_account.id, Decimal("100.00"))
        assert tx.source_account.account_number == active_account.account_number


@pytest.mark.django_db
class TestDepositServiceValidation:
    def test_zero_amount_raises(self, active_account):
        with pytest.raises(InvalidAmountError):
            DepositService.execute(active_account.id, Decimal("0.00"))

    def test_negative_amount_raises(self, active_account):
        with pytest.raises(InvalidAmountError):
            DepositService.execute(active_account.id, Decimal("-50.00"))

    def test_account_not_found_raises(self, db):
        with pytest.raises(AccountNotFoundError):
            DepositService.execute(uuid.uuid4(), Decimal("100.00"))

    def test_blocked_account_raises(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            DepositService.execute(blocked_account.id, Decimal("100.00"))

    def test_failure_audit_log_written_for_blocked(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            DepositService.execute(blocked_account.id, Decimal("100.00"))
        assert AuditLog.objects.filter(
            operation="DEPOSIT",
            status=AuditLog.Status.FAILED,
        ).exists()

    def test_balance_unchanged_on_blocked(self, blocked_account):
        initial = blocked_account.balance
        with pytest.raises(AccountBlockedError):
            DepositService.execute(blocked_account.id, Decimal("100.00"))
        blocked_account.refresh_from_db()
        assert blocked_account.balance == initial

    def test_no_transaction_created_on_error(self, blocked_account):
        with pytest.raises(AccountBlockedError):
            DepositService.execute(blocked_account.id, Decimal("100.00"))
        assert not Transaction.objects.filter(
            source_account=blocked_account,
            type=Transaction.Type.DEPOSIT,
            status=Transaction.Status.SUCCESS,
        ).exists()
