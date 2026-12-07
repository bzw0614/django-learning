"""静态页面站点地图：把学习中心、实验室、文档中心等公开页面也加进 sitemap.xml。

和 blog.sitemaps.PostSitemap 的区别：
- PostSitemap 的 items() 返回模型对象，靠 get_absolute_url() 取地址；
- StaticViewSitemap 的 items() 返回 URL 名称字符串，用 reverse() 取地址。
"""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticViewSitemap(Sitemap):
    priority = 0.6
    changefreq = "weekly"

    def items(self):
        return [
            "core:home",
            "core:docs_index",
            "core:lab_index",
            "blog:post_list",
            "api:api-root",
        ]

    def location(self, item):
        return reverse(item)
