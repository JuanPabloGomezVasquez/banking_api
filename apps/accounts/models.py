from django.db import models
from core.models import BaseModel


class Account(BaseModel):
    class Status(models.TextChoices):
        ACTIVE  = 'ACTIVE',  'Active'
        BLOCKED = 'BLOCKED', 'Blocked'

    account_number = models.CharField(max_length=30, unique=True)
    balance        = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    status         = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    customer = models.ForeignKey(
        'customers.Customer',
        on_delete=models.PROTECT,
        related_name='accounts',
    )

    class Meta:
        db_table = 'accounts'
        constraints = [
            models.CheckConstraint(
                check=models.Q(balance__gte=0),
                name='account_balance_gte_0',
            )
        ]

    def __str__(self):
        return f'{self.account_number} ({self.status})'
