import pytest
from core.pagination import StandardPagination


class TestStandardPaginationConfig:
    def test_default_page_size_is_10(self):
        assert StandardPagination.page_size == 10

    def test_max_page_size_is_100(self):
        assert StandardPagination.max_page_size == 100

    def test_page_size_query_param(self):
        assert StandardPagination.page_size_query_param == "page_size"


@pytest.mark.django_db
class TestPaginationIntegration:
    """Tests pagination behaviour through the real API endpoints."""

    def test_withdrawals_list_is_paginated(self, api_client, customer, active_account):
        from decimal import Decimal
        from apps.transactions.services import WithdrawalService

        for _ in range(3):
            WithdrawalService.execute(active_account.id, Decimal("10.00"))

        url = f"/api/v1/customers/{customer.id}/withdrawals/"
        response = api_client.get(url, {"page_size": 2})

        assert response.status_code == 200
        assert response.data["count"] == 3
        assert len(response.data["results"]) == 2
        assert response.data["next"] is not None

    def test_pagination_next_page_works(self, api_client, customer, active_account):
        from decimal import Decimal
        from apps.transactions.services import WithdrawalService

        for _ in range(3):
            WithdrawalService.execute(active_account.id, Decimal("10.00"))

        url = f"/api/v1/customers/{customer.id}/withdrawals/"
        page1 = api_client.get(url, {"page_size": 2})
        page2 = api_client.get(url, {"page_size": 2, "page": 2})

        assert len(page2.data["results"]) == 1
        assert page2.data["previous"] is not None

    def test_default_page_size_applied(self, api_client, customer, active_account):
        from decimal import Decimal
        from apps.transactions.services import WithdrawalService

        for _ in range(5):
            WithdrawalService.execute(active_account.id, Decimal("10.00"))

        url = f"/api/v1/customers/{customer.id}/withdrawals/"
        response = api_client.get(url)
        assert len(response.data["results"]) == 5  # all fit in default page of 10
