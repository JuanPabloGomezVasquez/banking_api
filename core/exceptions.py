import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response

logger = logging.getLogger(__name__)


class BankingAPIException(Exception):
    error_code = 'BANKING_ERROR'
    default_message = 'An error occurred'
    status_code = 400

    def __init__(self, message=None):
        self.message = message or self.default_message
        super().__init__(self.message)


class AccountNotFoundError(BankingAPIException):
    error_code = 'ACCOUNT_NOT_FOUND'
    default_message = 'Account not found'
    status_code = 404


class CustomerNotFoundError(BankingAPIException):
    error_code = 'CUSTOMER_NOT_FOUND'
    default_message = 'Customer not found'
    status_code = 404


class AccountBlockedError(BankingAPIException):
    error_code = 'ACCOUNT_BLOCKED'
    default_message = 'Account is blocked'
    status_code = 409


class InsufficientBalanceError(BankingAPIException):
    error_code = 'INSUFFICIENT_BALANCE'
    default_message = 'Insufficient balance for this operation'
    status_code = 409


class SameAccountTransferError(BankingAPIException):
    error_code = 'SAME_ACCOUNT_TRANSFER'
    default_message = 'Source and destination accounts must be different'
    status_code = 400


class InvalidAmountError(BankingAPIException):
    error_code = 'INVALID_AMOUNT'
    default_message = 'Amount must be greater than zero'
    status_code = 400


class IdempotencyMismatchError(BankingAPIException):
    error_code = 'IDEMPOTENCY_MISMATCH'
    default_message = 'Request payload does not match the original request for this idempotency key'
    status_code = 422


class IdempotencyConflictError(BankingAPIException):
    error_code = 'IDEMPOTENCY_CONFLICT'
    default_message = 'A request with this idempotency key is currently being processed'
    status_code = 409


def banking_exception_handler(exc, context):
    if isinstance(exc, BankingAPIException):
        return Response(
            {'error': exc.error_code, 'message': exc.message},
            status=exc.status_code,
        )

    response = exception_handler(exc, context)

    if response is None:
        logger.exception('Unexpected error in %s: %s', context.get('view'), exc)
        return Response(
            {'error': 'INTERNAL_ERROR', 'message': 'An unexpected error occurred'},
            status=500,
        )

    return response
