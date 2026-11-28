from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100


def paginate(request, queryset, serializer_class, **context):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    context.setdefault('request', request)
    return paginator.get_paginated_response(serializer_class(page, many=True, context=context).data)
