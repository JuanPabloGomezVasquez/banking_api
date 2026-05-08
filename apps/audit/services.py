import logging
from .models import AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    @staticmethod
    def log(operation, entity_type, entity_id, status, details=None, failure_reason=''):
        try:
            AuditLog.objects.create(
                operation=operation,
                entity_type=entity_type,
                entity_id=str(entity_id),
                status=status,
                details=details or {},
                failure_reason=failure_reason,
            )
        except Exception as exc:
            # Audit failure must never crash the main flow
            logger.error('Failed to write audit log for %s/%s: %s', operation, entity_id, exc)

    @staticmethod
    def log_success(operation, entity_type, entity_id, details=None):
        AuditService.log(
            operation=operation,
            entity_type=entity_type,
            entity_id=entity_id,
            status=AuditLog.Status.SUCCESS,
            details=details,
        )

    @staticmethod
    def log_failure(operation, entity_type, entity_id, failure_reason, details=None):
        AuditService.log(
            operation=operation,
            entity_type=entity_type,
            entity_id=entity_id,
            status=AuditLog.Status.FAILED,
            failure_reason=failure_reason,
            details=details,
        )
