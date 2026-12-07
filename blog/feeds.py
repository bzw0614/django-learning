"""RSS / Atom 订阅（django.contrib.syndication）。

订阅是博客的「标准配置」：读者用阅读器订阅后，新文章会自动推送。
Django 的 Feed 基类只需要我们实现 items() 和几个 item_* 方法。
"""

from django.contrib.syndication.views import Feed

from .models import Post


class LatestPostsFeed(Feed):
    title = "Django 学习实验室 · 最新文章"
    description = "记录 Django 学习过程中的笔记、示例与踩坑经验。"
    # feed_type 是「生成器类」（默认 RSS 2.0），不是 MIME 字符串；
    # 输出的 Content-Type 由 feed_type.content_type 决定。
    link = "/blog/"

    def items(self):
        return Post.objects.published().select_related("author", "category")[:10]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.excerpt or item.content[:200]

    def item_link(self, item):
        return item.get_absolute_url()

    def item_pubdate(self, item):
        return item.published_at or item.created_at

    def item_author_name(self, item):
        return item.author.display_name

    def item_categories(self, item):
        names = [item.category.name] if item.category else []
        return names + [tag.name for tag in item.tags.all()]
