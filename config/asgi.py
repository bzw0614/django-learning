"""ASGI 入口（异步部署：uvicorn / daphne，配合 Django 异步视图与 Channels）。

启动示例：
    uvicorn config.asgi:application --host 127.0.0.1 --port 8000
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_asgi_application()
