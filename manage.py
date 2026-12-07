#!/usr/bin/env python
"""Django 命令行入口。

学习要点：
1. 所有 `python manage.py xxx` 命令最终都走到这里；
2. 关键在于先设置环境变量 DJANGO_SETTINGS_MODULE，Django 才知道读哪份配置；
3. 本项目使用「分层配置」：开发环境 config.settings.dev，生产环境 config.settings.prod。
   想临时切生产配置：set DJANGO_SETTINGS_MODULE=config.settings.prod
"""
import os
import sys


def main():
    """Run administrative tasks."""
    # 本项目统一使用开发配置；生产部署通过 wsgi.py / 环境变量切换
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "无法导入 Django。请确认已激活正确的 conda 环境：conda activate python-learn"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
