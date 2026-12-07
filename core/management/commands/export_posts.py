"""python manage.py export_posts —— 把文章导出成 CSV。

演示：
- 自定义命令参数（--limit / --output）；
- 用 csv 模块写文件（utf-8-sig 兼容 Excel 中文）；
- 用 annotate 顺手统计点赞数、评论数；
- Path.mkdir 自动创建输出目录。
"""

import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Count

from blog.models import Post


class Command(BaseCommand):
    help = "导出文章列表为 CSV 文件"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="最多导出多少篇（0 表示全部）",
        )
        parser.add_argument(
            "--output",
            type=str,
            default="exports/posts.csv",
            help="输出文件路径（相对于项目根目录）",
        )

    def handle(self, *args, **options):
        output_path = Path(options["output"])
        if not output_path.is_absolute():
            output_path = settings.BASE_DIR / output_path

        queryset = (
            Post.objects.select_related("author", "category")
            .annotate(
                like_total=Count("likes", distinct=True),
                comment_total=Count("comments", distinct=True),
            )
            .order_by("-created_at")
        )
        limit = options["limit"]
        if limit > 0:
            queryset = queryset[:limit]

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # utf-8-sig：带 BOM，Excel 打开中文不会乱码
        with output_path.open("w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(
                ["ID", "标题", "分类", "作者", "状态", "浏览量", "点赞", "评论", "创建时间"]
            )
            count = 0
            for post in queryset:
                writer.writerow(
                    [
                        post.pk,
                        post.title,
                        post.category.name if post.category else "",
                        post.author.username,
                        post.get_status_display(),
                        post.views,
                        post.like_total,
                        post.comment_total,
                        post.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    ]
                )
                count += 1

        self.stdout.write(
            self.style.SUCCESS(f"已导出 {count} 篇文章到：{output_path}")
        )
        self.stdout.write("用 Excel 或 VS Code 打开即可查看。")
