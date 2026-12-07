"""WSGI 入口（同步部署：gunicorn / uWSGI / mod_wsgi）。

生产部署示例：
    gunicorn config.wsgi:application --bind 0.0.0.0:8000
"""

import os

from django.core.wsgi import get_wsgi_application

# 生产默认使用 config.settings.prod，可用环境变量覆盖
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
