from django.db import models
from core.models import BaseModel


class Transaction(BaseModel):
    class Type(models.TextChoices):
        DEPOSIT    = 'DEPOSIT',    'Deposit'
        WITHDRAWAL = 'WITHDRAWAL', 'Withdrawal'
        TRANSFER   = 'TRANSFER',   'Transfer'

    class Status(models.TextChoices):
        SUCCESS = 'SUCCESS', 'Success'
        FAILED  = 'FAILED',  'Failed'

    type   = models.CharField(max_length=15, choices=Type.choices)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    source_account = models.ForeignKey(
        'accounts.Account',
        on_delete=models.PROTECT,
        related_name='outgoing_transactions',
    )
    destination_account = models.ForeignKey(
        'accounts.Account',
        on_delete=models.PROTECT,
        related_name='incoming_transactions',
        null=True,
        blank=True,
    )
    status         = models.CharField(max_length=10, choices=Status.choices)
    failure_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = 'transactions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['type', 'status']),
            models.Index(fields=['source_account', 'type']),
        ]

    def __str__(self):
        return f'{self.type} — {self.amount} — {self.status}'
