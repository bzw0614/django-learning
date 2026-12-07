"""Django 学习实验室 —— 所有环境共享的基础配置。

阅读顺序建议：
1. 先看 BASE_DIR / SECRET_KEY / DEBUG / ALLOWED_HOSTS 四个最基础的设置；
2. INSTALLED_APPS / MIDDLEWARE —— Django 的功能“插槽”；
3. TEMPLATES / DATABASES / STATIC / MEDIA —— 三大资源（模板、数据、文件）；
4. 认证、国际化、缓存、邮件、DRF、日志等专项配置。

更详细的逐项说明见 docs/01-环境搭建与项目结构.md 与 docs/17-安全与部署.md。
"""

from __future__ import annotations

from pathlib import Path

from config.env import env_bool, env_int, env_list, env_str, load_env_file

# .env 必须在读取任何配置之前加载
load_env_file()

# ---------------------------------------------------------------------------
# 路径
# ---------------------------------------------------------------------------
# config/settings/base.py -> config/settings -> config -> 项目根目录
BASE_DIR = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# 核心
# ---------------------------------------------------------------------------
# 开发环境兜底密钥；生产环境必须在 .env 中提供 DJANGO_SECRET_KEY
SECRET_KEY = env_str(
    "DJANGO_SECRET_KEY",
    "django-insecure-dev-only-key-change-me-before-deploy-0123456789",
)

# 基础配置默认关闭调试；dev.py 会覆盖为 True
DEBUG = env_bool("DJANGO_DEBUG", default=False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", default=[])

# 站点展示信息（自定义设置，通过 core.context_processors.site_context 注入模板）
SITE_NAME = "Django 学习实验室"
SITE_DESCRIPTION = "一个可以边读文档、边跑代码、边看效果的综合 Django 学习项目"
SITE_VERSION = "1.0.0"
SITE_AUTHOR = "Django 学习者"

# ---------------------------------------------------------------------------
# 应用
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    # ---- Django 内置应用 ----
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # humanize：模板里提供 intcomma / naturaltime 等人性化过滤器
    "django.contrib.humanize",
    # sitemap：站点地图框架
    "django.contrib.sitemaps",
    # ---- 第三方应用 ----
    "rest_framework",            # Django REST framework
    "rest_framework.authtoken",  # Token 认证（会生成 authtoken_token 表）
    # ---- 本地应用 ----
    "core",     # 学习中心、实验室示例、中间件、模板标签、管理命令
    "accounts", # 自定义用户、认证、权限
    "blog",     # 博客：模型关系、CBV、分页搜索、评论点赞、Admin、Feed
    "api",      # DRF 接口
]

# ---------------------------------------------------------------------------
# 中间件（请求 -> 响应 的洋葱模型，顺序很重要）
# ---------------------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # 语言本地化：按 ?language=/Cookie/Accept-Language 激活当前语言，
    # 必须放在 SessionMiddleware 之后、CommonMiddleware 之前。
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # ---- 自定义中间件（教学示例，见 core/middleware.py）----
    "core.middleware.RequestTimingMiddleware",  # 统计请求耗时，注入 X-Response-Time-Ms 响应头
    "core.middleware.LabVisitMiddleware",       # 只在实验页面记录访问日志
]

ROOT_URLCONF = "config.urls"

# ---------------------------------------------------------------------------
# 模板
# ---------------------------------------------------------------------------
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # 项目级模板目录，优先于应用内 templates/
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # 自定义上下文处理器：把站点名、导航等注入所有模板
                "core.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# 数据库
# ---------------------------------------------------------------------------
# 未设置 DB_ENGINE（或设为 sqlite）时使用 SQLite：零配置、开箱即用。
# 本项目实际的 .env 当前配置为远程 MySQL（DB_ENGINE=mysql，见 .env / .env.example）。
# 想切 MySQL：设置 DB_ENGINE=mysql 并填好 DB_* 变量；
# 想切 PostgreSQL：DB_ENGINE=postgres（需要 psycopg）。
DB_ENGINE = env_str("DB_ENGINE", "sqlite").lower()

if DB_ENGINE == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env_str("DB_NAME", "django_learning"),
            "USER": env_str("DB_USER", "root"),
            "PASSWORD": env_str("DB_PASSWORD", ""),
            "HOST": env_str("DB_HOST", "127.0.0.1"),
            "PORT": env_str("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4"},
            # 使用事务型表（MySQL 默认引擎要确认是 InnoDB）
            "TEST": {"CHARSET": "utf8mb4"},
        }
    }
elif DB_ENGINE == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env_str("DB_NAME", "django_learning"),
            "USER": env_str("DB_USER", "postgres"),
            "PASSWORD": env_str("DB_PASSWORD", ""),
            "HOST": env_str("DB_HOST", "127.0.0.1"),
            "PORT": env_str("DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            # 学习项目可设置超时，避免并发写入时偶发 database is locked
            "OPTIONS": {"timeout": 20},
        }
    }

# 数据库连接复用（每个请求保持连接），生产环境建议开启。
# 注意：CONN_MAX_AGE 是「每个数据库配置项」，不是全局 setting。
DATABASES["default"]["CONN_MAX_AGE"] = env_int("DB_CONN_MAX_AGE", 0)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# 密码校验（用户注册 / 修改密码时自动执行，见 docs/09）
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# 认证与登录跳转
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"  # 自定义用户模型，必须在首次 migrate 前确定

LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# 密码重置链接的有效期（秒）：本项目设为 1 天（Django 默认是 3 天）
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

# ---------------------------------------------------------------------------
# 国际化
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True
LANGUAGES = [
    ("zh-hans", "简体中文"),
    ("en", "English"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]

# ---------------------------------------------------------------------------
# 静态文件与媒体文件
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]  # 开发时直接编辑的静态资源
STATIC_ROOT = BASE_DIR / "staticfiles"    # collectstatic 的输出目录（部署用）

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"           # 用户上传文件

# ---------------------------------------------------------------------------
# 缓存（默认进程内缓存；生产可换 Redis，见 docs/12）
# ---------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "django-learning",
        "TIMEOUT": 300,
        "OPTIONS": {"MAX_ENTRIES": 1000},
    }
}
# 模板片段缓存与整页缓存默认使用 default 别名
CACHE_MIDDLEWARE_ALIAS = "default"
CACHE_MIDDLEWARE_SECONDS = 60
CACHE_MIDDLEWARE_KEY_PREFIX = "lab"

# 会话（默认数据库存储）
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7  # 一周
SESSION_SAVE_EVERY_REQUEST = False

# ---------------------------------------------------------------------------
# 邮件（开发环境输出到控制台；真正发信见 docs/09 密码重置）
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env_str(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = env_str("EMAIL_HOST", "")
EMAIL_PORT = env_int("EMAIL_PORT", 25)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "学习实验室 <noreply@example.com>")
# 测试时把邮件写入文件/内存，不会真的发送
EMAIL_FILE_PATH = BASE_DIR / "sent_emails"

# ---------------------------------------------------------------------------
# 上传限制
# ---------------------------------------------------------------------------
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024   # 内存中处理的最大上传体积：5MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # POST 数据最大值：10MB
DATA_UPLOAD_MAX_NUMBER_FIELDS = 2000

# ---------------------------------------------------------------------------
# DRF 配置（见 docs/16）
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # 浏览器里用 Session（可登录后台后直接逛 API）
        "rest_framework.authentication.SessionAuthentication",
        # 客户端用 Token（Authorization: Token xxx）
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_PAGINATION_CLASS": "api.pagination.StandardPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/min", "user": "600/min"},
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    # 版本化：本项目用 URL 前缀 /api/v1/ 表达版本，因此不启用 DRF 的版本化类
    "DEFAULT_METADATA_CLASS": "rest_framework.metadata.SimpleMetadata",
    "DATETIME_FORMAT": "%Y-%m-%d %H:%M:%S",
}

# ---------------------------------------------------------------------------
# 日志
# ---------------------------------------------------------------------------
LOG_LEVEL = env_str("DJANGO_LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        },
        "simple": {"format": "{levelname} {message}", "style": "{"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        # 项目自己的日志命名空间，方便统一管理
        "django_learning": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}

# ---------------------------------------------------------------------------
# 安全相关（多数生产设置放在 prod.py）
# ---------------------------------------------------------------------------
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
