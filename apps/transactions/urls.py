from django.urls import path
from .views import (
    CustomerTransfersView,
    CustomerWithdrawalsView,
    DepositView,
    TransferView,
    WithdrawalView,
)

urlpatterns = [
    path(
        'accounts/<uuid:account_pk>/deposit/',
        DepositView.as_view(),
        name='deposit',
    ),
    path(
        'accounts/<uuid:account_pk>/withdraw/',
        WithdrawalView.as_view(),
        name='withdrawal',
    ),
    path(
        'transfers/',
        TransferView.as_view(),
        name='transfer',
    ),
    path(
        'customers/<uuid:customer_pk>/withdrawals/',
        CustomerWithdrawalsView.as_view(),
        name='customer-withdrawals',
    ),
    path(
        'customers/<uuid:customer_pk>/transfers/',
        CustomerTransfersView.as_view(),
        name='customer-transfers',
    ),
]
