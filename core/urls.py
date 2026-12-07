"""core 应用路由。

注意 app_name：它给本应用的所有 URL 建立命名空间，
模板里用 {% url 'core:home' %} 反向解析，避免不同应用之间重名。
"""

from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    # 学习中心
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
    # 文档中心
    path("docs/", views.docs_index, name="docs_index"),
    path("docs/<slug:doc_slug>/", views.docs_detail, name="docs_detail"),
    # 实验室
    path("lab/", views.lab_index, name="lab_index"),
    path("lab/request/", views.lab_request, name="lab_request"),
    path("lab/template/", views.lab_template, name="lab_template"),
    path("lab/orm/", views.lab_orm, name="lab_orm"),
    path("lab/form/", views.lab_form, name="lab_form"),
    path("lab/cbv/", views.LabCBVDemo.as_view(), name="lab_cbv"),
    path("lab/cache/", views.lab_cache, name="lab_cache"),
    path("lab/cache/page/", views.lab_cache_page, name="lab_cache_page"),
    path("lab/session/", views.lab_session, name="lab_session"),
    path("lab/upload/", views.lab_upload, name="lab_upload"),
    path("lab/pagination/", views.lab_pagination, name="lab_pagination"),
    path("lab/signals/", views.lab_signals, name="lab_signals"),
    path("lab/messages/", views.lab_messages, name="lab_messages"),
    path("lab/i18n/", views.lab_i18n, name="lab_i18n"),
    path("lab/middleware/", views.lab_middleware, name="lab_middleware"),
]
