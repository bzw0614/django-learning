"""生产环境配置。

启用方式（二选一）：
1. 设置环境变量 DJANGO_SETTINGS_MODULE=config.settings.prod
2. gunicorn/uwsgi 使用 config/wsgi.py（内部默认切到本文件）

上线前务必：
- 设置 DJANGO_SECRET_KEY / DJANGO_ALLOWED_HOSTS / DJANGO_DEBUG=0
- 执行 python manage.py check --deploy
- 执行 python manage.py collectstatic
- 参考 docs/17-安全与部署.md 的完整清单
"""

from django.core.exceptions import ImproperlyConfigured

from config.env import env_bool, env_int, env_list, env_str

from .base import *  # noqa: F401,F403

DEBUG = False

# 生产环境必须显式提供密钥与域名
SECRET_KEY = env_str("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("生产环境必须设置环境变量 DJANGO_SECRET_KEY")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("生产环境必须设置环境变量 DJANGO_ALLOWED_HOSTS")

# ---------------------------------------------------------------------------
# HTTPS 与安全响应头
# ---------------------------------------------------------------------------
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", 31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # 前端 JS 读取 CSRF token 时需要
X_FRAME_OPTIONS = "DENY"

# ---------------------------------------------------------------------------
# 静态文件：生产环境用 ManifestStaticFilesStorage 做文件名指纹（配合 WhiteNoise/Nginx）
# ---------------------------------------------------------------------------
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
    },
}

# ---------------------------------------------------------------------------
# 邮件：通过环境变量配置 SMTP
# ---------------------------------------------------------------------------
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env_str("EMAIL_HOST", "smtp.example.com")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "noreply@example.com")

# ---------------------------------------------------------------------------
# 缓存：生产建议换成 Redis
# Django 5.x 内置 RedisCache 后端，需要安装 redis 客户端包：pip install redis
# ---------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env_str("REDIS_URL", "redis://127.0.0.1:6379/1"),
        "TIMEOUT": 300,
    }
}

# 生产环境减少日志噪音
LOGGING["root"]["level"] = "INFO"  # noqa: F405
LOGGING["handlers"]["console"]["formatter"] = "verbose"  # noqa: F405
