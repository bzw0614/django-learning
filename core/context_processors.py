"""上下文处理器：给「每一个模板」自动注入变量。

注意：它会在每次模板渲染时执行，因此只做轻量操作（读配置、取版本号），
不要在这里查数据库或做重计算。
"""

import platform

import django
from django.conf import settings
from django.utils import timezone


def site_context(request):
    """注入站点信息、框架版本等全局变量。"""
    return {
        "site_name": settings.SITE_NAME,
        "site_description": settings.SITE_DESCRIPTION,
        "site_version": settings.SITE_VERSION,
        "django_version": django.get_version(),
        "python_version": platform.python_version(),
        "current_year": timezone.localdate().year,
    }
