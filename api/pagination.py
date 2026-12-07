"""DRF 分页：在 settings 里注册为默认分页类。

支持 ?page=2&page_size=20（page_size 有上限，防止被恶意放大）。
"""

from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50
