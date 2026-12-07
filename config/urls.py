"""项目总路由。

URL 设计原则（详见 docs/02-URL与视图.md）：
- 每个应用维护自己的 urls.py，通过 include() 挂载，保持解耦；
- 使用 app_name 建立命名空间，模板里用 {% url 'blog:post_list' %} 反向解析；
- 静态/媒体文件只在 DEBUG 下由 Django 托管，生产交给 Nginx/WhiteNoise。
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from blog.sitemaps import PostSitemap
from core.sitemaps import StaticViewSitemap

# 站点地图中注册的内容
sitemaps = {
    "posts": PostSitemap,
    "static": StaticViewSitemap,
}

urlpatterns = [
    # 1. 管理后台（第 8 章会深度定制）
    path("admin/", admin.site.urls),
    # 2. 学习中心 + 实验室（core 应用）
    path("", include("core.urls")),
    # 3. 用户认证（accounts 应用）
    path("accounts/", include("accounts.urls")),
    # 4. 博客（blog 应用）
    path("blog/", include("blog.urls")),
    # 5. REST API（api 应用）
    path("api/", include("api.urls")),
    # 6. 国际化：切换语言的 POST 接口 /i18n/setlang/
    path("i18n/", include("django.conf.urls.i18n")),
    # 7. 站点地图
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]

# 开发环境由 Django 托管上传文件；生产环境请交给 Nginx 或对象存储
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# ---------------------------------------------------------------------------
# 自定义错误页面处理器（DEBUG=False 时生效，模板在 templates/ 根目录）
# ---------------------------------------------------------------------------
handler400 = "core.views.bad_request"
handler403 = "core.views.permission_denied"
handler404 = "core.views.page_not_found"
handler500 = "core.views.server_error"
