"""blog 路由：注意 app_name 建立的命名空间 blog。"""

from django.urls import path

from .feeds import LatestPostsFeed
from .views import (
    MyPostsView,
    PostCreateView,
    PostDeleteView,
    PostDetailView,
    PostListView,
    PostUpdateView,
    comment_create,
    post_like,
)

app_name = "blog"

urlpatterns = [
    path("", PostListView.as_view(), name="post_list"),
    path("feed/", LatestPostsFeed(), name="post_feed"),
    path("mine/", MyPostsView.as_view(), name="my_posts"),
    path("new/", PostCreateView.as_view(), name="post_create"),
    path("post/<str:slug>/", PostDetailView.as_view(), name="post_detail"),
    path("post/<str:slug>/edit/", PostUpdateView.as_view(), name="post_edit"),
    path("post/<str:slug>/delete/", PostDeleteView.as_view(), name="post_delete"),
    path("post/<str:slug>/comment/", comment_create, name="comment_create"),
    path("post/<str:slug>/like/", post_like, name="post_like"),
]
