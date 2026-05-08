from django.db import models
from core.models import BaseModel


class Customer(BaseModel):
    first_name  = models.CharField(max_length=100)
    last_name   = models.CharField(max_length=100)
    age         = models.PositiveIntegerField()
    phone       = models.CharField(max_length=20)
    document_id = models.CharField(max_length=50, unique=True)
    email       = models.EmailField(unique=True)

    class Meta:
        db_table = 'customers'
        constraints = [
            models.CheckConstraint(
                check=models.Q(age__gte=18),
                name='customer_age_gte_18',
            )
        ]

    def __str__(self):
        return f'{self.first_name} {self.last_name} ({self.document_id})'
