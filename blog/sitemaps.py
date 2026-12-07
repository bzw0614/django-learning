"""站点地图：告诉搜索引擎哪些页面值得抓取（django.contrib.sitemaps）。"""

from django.contrib.sitemaps import Sitemap

from .models import Post


class PostSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        # items() 返回的对象必须有 get_absolute_url()
        return Post.objects.published()

    def lastmod(self, obj):
        return obj.updated_at
