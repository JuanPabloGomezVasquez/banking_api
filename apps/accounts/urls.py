from django.urls import path
from .views import CustomerAccountsView, AccountDetailView

urlpatterns = [
    path(
        'customers/<uuid:customer_pk>/accounts/',
        CustomerAccountsView.as_view(),
        name='customer-accounts',
    ),
    path(
        'accounts/<uuid:pk>/',
        AccountDetailView.as_view(),
        name='account-detail',
    ),
]
