from django.db import models
from core.models import BaseModel


class AuditLog(BaseModel):
    class Status(models.TextChoices):
        SUCCESS = 'SUCCESS', 'Success'
        FAILED  = 'FAILED',  'Failed'

    operation      = models.CharField(max_length=50)
    entity_type    = models.CharField(max_length=50)
    entity_id      = models.CharField(max_length=50)
    status         = models.CharField(max_length=10, choices=Status.choices)
    details        = models.JSONField(default=dict)
    failure_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'audit_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['operation', 'status']),
            models.Index(fields=['entity_type', 'entity_id']),
        ]

    def __str__(self):
        return f'{self.operation} — {self.status} — {self.created_at}'
