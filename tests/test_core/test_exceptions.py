from unittest.mock import MagicMock

import pytest
from rest_framework.exceptions import ValidationError as DRFValidationError

from core.exceptions import (
    AccountBlockedError,
    AccountNotFoundError,
    BankingAPIException,
    CustomerNotFoundError,
    InsufficientBalanceError,
    InvalidAmountError,
    SameAccountTransferError,
    banking_exception_handler,
)


def _ctx():
    return {"view": MagicMock()}


class TestExceptionCodes:
    def test_account_not_found(self):
        exc = AccountNotFoundError()
        assert exc.error_code == "ACCOUNT_NOT_FOUND"
        assert exc.status_code == 404

    def test_customer_not_found(self):
        exc = CustomerNotFoundError()
        assert exc.error_code == "CUSTOMER_NOT_FOUND"
        assert exc.status_code == 404

    def test_account_blocked(self):
        exc = AccountBlockedError()
        assert exc.error_code == "ACCOUNT_BLOCKED"
        assert exc.status_code == 409

    def test_insufficient_balance(self):
        exc = InsufficientBalanceError()
        assert exc.error_code == "INSUFFICIENT_BALANCE"
        assert exc.status_code == 409

    def test_same_account_transfer(self):
        exc = SameAccountTransferError()
        assert exc.error_code == "SAME_ACCOUNT_TRANSFER"
        assert exc.status_code == 400

    def test_invalid_amount(self):
        exc = InvalidAmountError()
        assert exc.error_code == "INVALID_AMOUNT"
        assert exc.status_code == 400

    def test_custom_message_overrides_default(self):
        exc = AccountNotFoundError("Custom detail")
        assert exc.message == "Custom detail"

    def test_default_message_used_when_no_arg(self):
        exc = AccountNotFoundError()
        assert exc.message == AccountNotFoundError.default_message

    def test_is_subclass_of_banking_exception(self):
        for cls in [
            AccountNotFoundError,
            CustomerNotFoundError,
            AccountBlockedError,
            InsufficientBalanceError,
            SameAccountTransferError,
            InvalidAmountError,
        ]:
            assert issubclass(cls, BankingAPIException)


class TestBankingExceptionHandler:
    def test_banking_exception_returns_correct_status(self):
        exc = AccountNotFoundError()
        resp = banking_exception_handler(exc, _ctx())
        assert resp.status_code == 404

    def test_banking_exception_response_has_error_code(self):
        exc = AccountBlockedError()
        resp = banking_exception_handler(exc, _ctx())
        assert resp.data["error"] == "ACCOUNT_BLOCKED"

    def test_banking_exception_response_has_message(self):
        exc = InsufficientBalanceError()
        resp = banking_exception_handler(exc, _ctx())
        assert "message" in resp.data

    def test_conflict_status_codes(self):
        for cls in [AccountBlockedError, InsufficientBalanceError]:
            resp = banking_exception_handler(cls(), _ctx())
            assert resp.status_code == 409

    def test_not_found_status_codes(self):
        for cls in [AccountNotFoundError, CustomerNotFoundError]:
            resp = banking_exception_handler(cls(), _ctx())
            assert resp.status_code == 404

    def test_drf_validation_error_handled(self):
        exc = DRFValidationError({"field": "required"})
        resp = banking_exception_handler(exc, _ctx())
        assert resp is not None
        assert resp.status_code == 400

    def test_unhandled_exception_returns_500(self):
        exc = RuntimeError("unexpected crash")
        resp = banking_exception_handler(exc, _ctx())
        assert resp.status_code == 500
        assert resp.data["error"] == "INTERNAL_ERROR"

    def test_unhandled_exception_message_is_generic(self):
        resp = banking_exception_handler(ValueError("leak"), _ctx())
        assert "unexpected" in resp.data["message"].lower()
