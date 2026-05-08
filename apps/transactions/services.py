import logging
from decimal import Decimal

from django.db import transaction as db_transaction

from apps.accounts.models import Account
from apps.audit.services import AuditService
from core.exceptions import (
    AccountBlockedError,
    AccountNotFoundError,
    InsufficientBalanceError,
    InvalidAmountError,
    SameAccountTransferError,
)
from .models import Transaction

logger = logging.getLogger(__name__)


class WithdrawalService:
    @staticmethod
    def execute(account_id, amount: Decimal) -> Transaction:
        if amount <= Decimal('0'):
            raise InvalidAmountError()

        try:
            with db_transaction.atomic():
                try:
                    account = Account.objects.select_for_update().get(
                        id=account_id, is_active=True
                    )
                except Account.DoesNotExist:
                    raise AccountNotFoundError()

                if account.status == Account.Status.BLOCKED:
                    raise AccountBlockedError()

                if account.balance < amount:
                    raise InsufficientBalanceError()

                account.balance -= amount
                account.save(update_fields=['balance', 'updated_at'])

                tx = Transaction.objects.create(
                    type=Transaction.Type.WITHDRAWAL,
                    amount=amount,
                    source_account=account,
                    status=Transaction.Status.SUCCESS,
                )

                AuditService.log_success(
                    operation='WITHDRAWAL',
                    entity_type='Transaction',
                    entity_id=tx.id,
                    details={
                        'account_number': account.account_number,
                        'amount': str(amount),
                        'balance_after': str(account.balance),
                    },
                )

                return tx

        except (AccountNotFoundError, AccountBlockedError, InsufficientBalanceError) as exc:
            # Write failure log outside the atomic block so it is not rolled back
            AuditService.log_failure(
                operation='WITHDRAWAL',
                entity_type='Account',
                entity_id=str(account_id),
                failure_reason=exc.message,
                details={'amount': str(amount)},
            )
            raise


class TransferService:
    @staticmethod
    def execute(source_id, destination_id, amount: Decimal) -> Transaction:
        if amount <= Decimal('0'):
            raise InvalidAmountError()

        if str(source_id) == str(destination_id):
            raise SameAccountTransferError()

        try:
            with db_transaction.atomic():
                # Lock both rows in deterministic order (by id) to prevent deadlocks
                # when two concurrent transfers cross the same pair of accounts.
                accounts = list(
                    Account.objects
                    .select_for_update()
                    .filter(id__in=[source_id, destination_id], is_active=True)
                    .order_by('id')
                )

                account_map = {str(acc.id): acc for acc in accounts}

                if str(source_id) not in account_map:
                    raise AccountNotFoundError('Source account not found')
                if str(destination_id) not in account_map:
                    raise AccountNotFoundError('Destination account not found')

                source      = account_map[str(source_id)]
                destination = account_map[str(destination_id)]

                if source.status == Account.Status.BLOCKED:
                    raise AccountBlockedError('Source account is blocked')
                if destination.status == Account.Status.BLOCKED:
                    raise AccountBlockedError('Destination account is blocked')

                if source.balance < amount:
                    raise InsufficientBalanceError()

                source.balance      -= amount
                destination.balance += amount

                source.save(update_fields=['balance', 'updated_at'])
                destination.save(update_fields=['balance', 'updated_at'])

                tx = Transaction.objects.create(
                    type=Transaction.Type.TRANSFER,
                    amount=amount,
                    source_account=source,
                    destination_account=destination,
                    status=Transaction.Status.SUCCESS,
                )

                AuditService.log_success(
                    operation='TRANSFER',
                    entity_type='Transaction',
                    entity_id=tx.id,
                    details={
                        'source_account': source.account_number,
                        'destination_account': destination.account_number,
                        'amount': str(amount),
                        'source_balance_after': str(source.balance),
                        'destination_balance_after': str(destination.balance),
                    },
                )

                return tx

        except (AccountNotFoundError, AccountBlockedError, InsufficientBalanceError) as exc:
            AuditService.log_failure(
                operation='TRANSFER',
                entity_type='Account',
                entity_id=f'{source_id}->{destination_id}',
                failure_reason=exc.message,
                details={
                    'source_id': str(source_id),
                    'destination_id': str(destination_id),
                    'amount': str(amount),
                },
            )
            raise


class DepositService:
    @staticmethod
    def execute(account_id, amount: Decimal) -> Transaction:
        if amount <= Decimal('0'):
            raise InvalidAmountError()

        try:
            with db_transaction.atomic():
                try:
                    account = Account.objects.select_for_update().get(
                        id=account_id, is_active=True
                    )
                except Account.DoesNotExist:
                    raise AccountNotFoundError()

                if account.status == Account.Status.BLOCKED:
                    raise AccountBlockedError()

                account.balance += amount
                account.save(update_fields=['balance', 'updated_at'])

                tx = Transaction.objects.create(
                    type=Transaction.Type.DEPOSIT,
                    amount=amount,
                    source_account=account,
                    status=Transaction.Status.SUCCESS,
                )

                AuditService.log_success(
                    operation='DEPOSIT',
                    entity_type='Transaction',
                    entity_id=tx.id,
                    details={
                        'account_number': account.account_number,
                        'amount': str(amount),
                        'balance_after': str(account.balance),
                    },
                )

                return tx

        except (AccountNotFoundError, AccountBlockedError) as exc:
            AuditService.log_failure(
                operation='DEPOSIT',
                entity_type='Account',
                entity_id=str(account_id),
                failure_reason=exc.message,
                details={'amount': str(amount)},
            )
            raise
