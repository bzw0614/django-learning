"""python manage.py stats —— 用 ORM 聚合出一份数据概览。

这个命令演示：
- BaseCommand.handle 的组织方式；
- Count / Avg / Max / Sum 聚合；
- values() + annotate() 分组统计；
- 用 self.stdout.write 输出彩色文本。
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Max, Q, Sum

from blog.models import Category, Comment, Post
from core.models import Feedback, SignalLog, VisitLog

User = get_user_model()


class Command(BaseCommand):
    help = "打印项目数据统计概览"

    def handle(self, *args, **options):
        posts = Post.objects.all()
        published = posts.published()

        self.stdout.write(self.style.MIGRATE_HEADING("=" * 58))
        self.stdout.write(self.style.MIGRATE_HEADING("  Django 学习实验室 · 数据概览"))
        self.stdout.write(self.style.MIGRATE_HEADING("=" * 58))

        # ---- 基础计数 ----
        overview = {
            "用户": User.objects.count(),
            "文章总数": posts.count(),
            "已发布文章": published.count(),
            "草稿": posts.filter(status=Post.Status.DRAFT).count(),
            "评论": Comment.objects.count(),
            "反馈": Feedback.objects.count(),
            "信号日志": SignalLog.objects.count(),
            "实验访问记录": VisitLog.objects.count(),
        }
        for label, value in overview.items():
            self.stdout.write(f"  {label:<10}{value:>6}")

        # ---- 文章阅读数据 ----
        article_stats = published.aggregate(
            total_views=Sum("views"),
            avg_views=Avg("views"),
            max_views=Max("views"),
        )
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("  文章阅读"))
        self.stdout.write(
            f"  总浏览 {article_stats['total_views'] or 0} · "
            f"平均 {article_stats['avg_views'] or 0:.1f} · "
            f"最高 {article_stats['max_views'] or 0}"
        )

        # ---- 分类分布 ----
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("  分类分布"))
        categories = Category.objects.annotate(
            published_count=Count(
                "posts", filter=Q(posts__status=Post.Status.PUBLISHED)
            )
        ).order_by("-published_count")
        for category in categories:
            bar = "█" * min(category.published_count, 30)
            self.stdout.write(f"  {category.name:<14}{category.published_count:>3}  {bar}")

        # ---- 最热文章 ----
        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("  阅读最多的 5 篇文章"))
        for post in published.order_by("-views")[:5]:
            self.stdout.write(f"  {post.views:>5}  {post.title}")
        self.stdout.write("")
