"""本地开发配置。

启动方式：python manage.py runserver
"""

from config.env import env_bool, env_list

from .base import *  # noqa: F401,F403  （分层配置的标准写法：继承基础配置）

# ---------------------------------------------------------------------------
# 开发模式
# ---------------------------------------------------------------------------
DEBUG = True

# 开发环境允许本机访问；也可在 .env 用 DJANGO_ALLOWED_HOSTS 覆盖
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", default=["127.0.0.1", "localhost", "0.0.0.0"]
)

# 调试时可以在浏览器里看到详细报错页（只在 DEBUG=True 时可用）
INTERNAL_IPS = ["127.0.0.1"]

# ---------------------------------------------------------------------------
# 开发便利
# ---------------------------------------------------------------------------
# 邮件直接打印到控制台，方便观察密码重置邮件内容
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# 默认使用 SQLite；如果你在 .env 里配置了 DB_ENGINE=mysql，base.py 已经处理好了

# ---------------------------------------------------------------------------
# 可选：打印每一条 SQL（学习 ORM 时非常有用）
# 开启方式：在 .env 中设置 DJANGO_LOG_SQL=1
# ---------------------------------------------------------------------------
if env_bool("DJANGO_LOG_SQL", default=False):
    LOGGING["loggers"]["django.db.backends"] = {  # noqa: F405
        "handlers": ["console"],
        "level": "DEBUG",
        "propagate": False,
    }

# ---------------------------------------------------------------------------
# 开发环境的安全设置放宽（否则 http 访问会有问题）
# ---------------------------------------------------------------------------
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
