"""core 应用配置。

除了常规配置，这里演示了 AppConfig.ready() 的两个常见用途：
1. 注册信号接收器（signals）；
2. 在应用启动后定制 Django Admin 的品牌信息。
"""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "学习中心"

    def ready(self):
        """应用注册完成后执行：导入信号模块，让 @receiver 生效。"""
        from . import signals  # noqa: F401  （导入即注册）

        from django.contrib import admin

        admin.site.site_header = "Django 学习实验室 · 管理后台"
        admin.site.site_title = "Django 学习实验室"
        admin.site.index_title = "内容管理"
