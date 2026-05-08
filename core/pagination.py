from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import ValidationError


class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_page_size(self, request):
        page_size = super().get_page_size(request)
        if page_size is not None and (page_size < 1 or page_size > self.max_page_size):
            raise ValidationError(
                {'page_size': f'Must be between 1 and {self.max_page_size}.'}
            )
        return page_size
