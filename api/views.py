"""DRF 视图集：REST API 的核心（详见 docs/16）。

设计说明：
- PostViewSet / CommentViewSet 是完整的 ModelViewSet（增删改查 + 自定义 action）；
- Category/Tag/User 使用 ReadOnlyModelViewSet，只提供查询；
- 列表接口支持手动筛选（search / category / tag / ordering），
  不引入 django-filter，保持零额外依赖，也顺便复习 Q 查询。
"""

from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from blog.models import Category, Comment, Post, Tag

from .permissions import IsAuthorOrReadOnly
from .serializers import (
    CategorySerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
    UserSerializer,
)

User = get_user_model()


class PostViewSet(viewsets.ModelViewSet):
    """文章接口：/api/v1/posts/

    GET    /api/v1/posts/            列表（分页、搜索、筛选、排序）
    POST   /api/v1/posts/            新建（登录用户）
    GET    /api/v1/posts/{slug}/     详情
    PUT/PATCH/DELETE .../{slug}/     修改/删除（作者或 staff）
    POST   /api/v1/posts/{slug}/like/ 点赞/取消点赞
    GET    /api/v1/posts/{slug}/comments/ 该文章的评论
    """

    lookup_field = "slug"
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        # visible_to() 与网页端共用同一套可见性规则（匿名/作者/staff 各不相同）
        queryset = (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .visible_to(user)
        )

        params = self.request.query_params
        search = params.get("search", "").strip()
        category = params.get("category", "").strip()
        tag = params.get("tag", "").strip()
        ordering = params.get("ordering", "newest")

        if search:
            queryset = queryset.search(search)
        if category:
            queryset = queryset.filter(category__slug=category)
        if tag:
            queryset = queryset.filter(tags__slug=tag)
        if ordering == "popular":
            queryset = queryset.order_by("-views", "-created_at")
        else:
            queryset = queryset.order_by("-created_at")
        return queryset

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return PostWriteSerializer
        if self.action == "list":
            return PostListSerializer
        return PostDetailSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def create(self, request, *args, **kwargs):
        """创建成功后返回详情序列化器的数据（比默认的写入字段更完整）。"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        output = PostDetailSerializer(
            serializer.instance, context=self.get_serializer_context()
        )
        headers = self.get_success_headers(output.data)
        return Response(output.data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def like(self, request, slug=None):
        """点赞/取消点赞：POST /api/v1/posts/{slug}/like/"""
        post = self.get_object()
        if post.likes.filter(pk=request.user.pk).exists():
            post.likes.remove(request.user)
            liked = False
        else:
            post.likes.add(request.user)
            liked = True
        return Response({"liked": liked, "like_count": post.likes.count()})

    @action(detail=True, methods=["get"])
    def comments(self, request, slug=None):
        """文章评论：GET /api/v1/posts/{slug}/comments/"""
        post = self.get_object()
        queryset = post.comments.filter(active=True).select_related("author")
        page = self.paginate_queryset(queryset)
        serializer = CommentSerializer(page if page is not None else queryset, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


class CommentViewSet(viewsets.ModelViewSet):
    """评论接口：/api/v1/comments/?post=<文章id>"""

    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        user = self.request.user
        queryset = Comment.objects.filter(active=True).select_related("author", "post")
        # 草稿的评论只对作者本人和 staff 可见，避免匿名用户在评论接口里
        # 通过 post_title 看到未发布文章的标题。
        if user.is_authenticated:
            if not user.is_staff:
                queryset = queryset.filter(
                    Q(post__status=Post.Status.PUBLISHED) | Q(post__author=user)
                )
        else:
            queryset = queryset.filter(post__status=Post.Status.PUBLISHED)

        post_id = self.request.query_params.get("post")
        if post_id:
            queryset = queryset.filter(post_id=post_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """分类接口：只读。"""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """标签接口：只读。"""

    queryset = Tag.objects.all()
    serializer_class = TagSerializer


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """用户接口：列表/详情仅 staff 可见（避免匿名枚举邮箱），/me 供登录用户。"""

    queryset = User.objects.order_by("-date_joined")
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def me(self, request):
        """GET /api/v1/users/me/"""
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)
