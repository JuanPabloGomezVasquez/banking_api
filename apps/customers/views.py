from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.response import Response
from .models import Customer
from .serializers import CustomerSerializer


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    http_method_names = ['get', 'post', 'put', 'patch', 'delete']

    def get_queryset(self):
        return Customer.objects.filter(is_active=True).order_by('-created_at')

    def destroy(self, request, *args, **kwargs):
        customer = self.get_object()
        customer.soft_delete()
        # Block all active accounts to prevent operations on orphaned accounts
        customer.accounts.filter(is_active=True).update(
            status='BLOCKED',
            updated_at=timezone.now(),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
