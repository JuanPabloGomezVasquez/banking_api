import uuid
from unittest.mock import patch

import pytest

from apps.audit.models import AuditLog
from apps.audit.services import AuditService


@pytest.mark.django_db
class TestAuditServiceLogSuccess:
    def test_creates_audit_log_record(self):
        AuditService.log_success(
            operation="WITHDRAWAL",
            entity_type="Transaction",
            entity_id=uuid.uuid4(),
        )
        assert AuditLog.objects.filter(operation="WITHDRAWAL").exists()

    def test_status_is_success(self):
        AuditService.log_success("WITHDRAWAL", "Transaction", uuid.uuid4())
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.status == AuditLog.Status.SUCCESS

    def test_failure_reason_is_empty(self):
        AuditService.log_success("WITHDRAWAL", "Transaction", uuid.uuid4())
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.failure_reason == ""

    def test_details_stored(self):
        details = {"amount": "100.00", "account": "ACC-001"}
        AuditService.log_success("WITHDRAWAL", "Transaction", uuid.uuid4(), details=details)
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.details == details

    def test_entity_id_stored_as_string(self):
        entity_id = uuid.uuid4()
        AuditService.log_success("WITHDRAWAL", "Transaction", entity_id)
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.entity_id == str(entity_id)

    def test_entity_type_stored(self):
        AuditService.log_success("WITHDRAWAL", "Transaction", "some-id")
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.entity_type == "Transaction"

    def test_empty_details_default_to_empty_dict(self):
        AuditService.log_success("WITHDRAWAL", "Transaction", "id-1")
        log = AuditLog.objects.get(operation="WITHDRAWAL")
        assert log.details == {}


@pytest.mark.django_db
class TestAuditServiceLogFailure:
    def test_creates_audit_log_record(self):
        AuditService.log_failure(
            operation="TRANSFER",
            entity_type="Account",
            entity_id="acc-123",
            failure_reason="Insufficient balance",
        )
        assert AuditLog.objects.filter(operation="TRANSFER").exists()

    def test_status_is_failed(self):
        AuditService.log_failure("TRANSFER", "Account", "acc-123", "Insufficient balance")
        log = AuditLog.objects.get(operation="TRANSFER")
        assert log.status == AuditLog.Status.FAILED

    def test_failure_reason_stored(self):
        AuditService.log_failure("TRANSFER", "Account", "acc-123", "Account is blocked")
        log = AuditLog.objects.get(operation="TRANSFER")
        assert log.failure_reason == "Account is blocked"

    def test_details_stored(self):
        details = {"source_id": "a", "destination_id": "b"}
        AuditService.log_failure("TRANSFER", "Account", "id", "reason", details=details)
        log = AuditLog.objects.get(operation="TRANSFER")
        assert log.details == details


@pytest.mark.django_db
class TestAuditServiceResilience:
    def test_does_not_raise_when_db_create_fails(self):
        """AuditService must never crash the calling flow on a DB error."""
        with patch.object(AuditLog.objects, "create", side_effect=Exception("DB is down")):
            AuditService.log_success("WITHDRAWAL", "Transaction", "id-1")
            # No exception propagated

    def test_failure_log_does_not_raise_on_db_error(self):
        with patch.object(AuditLog.objects, "create", side_effect=Exception("DB is down")):
            AuditService.log_failure("TRANSFER", "Account", "id-2", "reason")
            # No exception propagated
