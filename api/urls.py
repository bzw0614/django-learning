"""api 路由：DefaultRouter 自动生成 RESTful 路由。

最终接口前缀是 /api/v1/：
    /api/v1/                 API 根（Browsable API 页面）
    /api/v1/posts/           文章集合
    /api/v1/posts/{slug}/    单篇文章（lookup_field = slug）
    /api/v1/comments/        评论集合
    /api/v1/categories/      分类
    /api/v1/tags/            标签
    /api/v1/users/           用户
    /api/v1/users/me/        当前登录用户
    /api/v1/auth/token/      获取 Token

路由命名规则：{basename}-list / {basename}-detail，命名空间为 api，
所以模板里写 {% url 'api:post-list' %}。
"""

from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet,
    CommentViewSet,
    PostViewSet,
    TagViewSet,
    UserViewSet,
)

app_name = "api"

router = DefaultRouter()
router.register("posts", PostViewSet, basename="post")
router.register("comments", CommentViewSet, basename="comment")
router.register("categories", CategoryViewSet, basename="category")
router.register("tags", TagViewSet, basename="tag")
router.register("users", UserViewSet, basename="user")

urlpatterns = [
    path("v1/auth/token/", obtain_auth_token, name="token"),
    path("v1/", include(router.urls)),
]
