"""DRF 序列化器：模型 <-> JSON 的双向转换（详见 docs/16）。

三类序列化器对照学习：
- UserSerializer / PostListSerializer / PostDetailSerializer：只读输出，嵌套关联对象；
- PostWriteSerializer：可写，用 SlugRelatedField 让客户端传分类/标签的 slug；
- CommentSerializer：可写但 author/post 的处理方式不同（author 只读、post 可写）。
"""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from blog.models import Category, Comment, Post, Tag

User = get_user_model()


class AuthorSerializer(serializers.ModelSerializer):
    """嵌套在文章/评论里的精简用户信息。"""

    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "display_name", "avatar")


class UserSerializer(serializers.ModelSerializer):
    """用户详情（只读）。"""

    display_name = serializers.CharField(read_only=True)
    post_count = serializers.IntegerField(source="posts.count", read_only=True)
    comment_count = serializers.IntegerField(source="comments.count", read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "display_name",
            "email",
            "avatar",
            "bio",
            "post_count",
            "comment_count",
        )
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    post_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "description", "post_count")

    def get_post_count(self, obj) -> int:
        return obj.posts.filter(status=Post.Status.PUBLISHED).count()


class TagSerializer(serializers.ModelSerializer):
    post_count = serializers.SerializerMethodField()

    class Meta:
        model = Tag
        fields = ("id", "name", "slug", "post_count")

    def get_post_count(self, obj) -> int:
        return obj.posts.filter(status=Post.Status.PUBLISHED).count()


class PostListSerializer(serializers.ModelSerializer):
    """列表页用的轻量序列化器：不含正文，但带统计数字。"""

    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    like_count = serializers.IntegerField(source="likes.count", read_only=True)
    comment_count = serializers.IntegerField(source="comments.count", read_only=True)

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "excerpt",
            "status",
            "views",
            "like_count",
            "comment_count",
            "created_at",
            "published_at",
        )
        read_only_fields = fields


class PostDetailSerializer(PostListSerializer):
    """详情页序列化器：在列表字段基础上加正文。"""

    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + ("content", "updated_at")
        read_only_fields = fields


class PostWriteSerializer(serializers.ModelSerializer):
    """写入用序列化器：作者由服务端设置，分类/标签用 slug 指定。"""

    category = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Category.objects.all(),
        required=False,
        allow_null=True,
    )
    tags = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Tag.objects.all(),
        many=True,
        required=False,
    )
    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "cover",
            "excerpt",
            "content",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("slug", "created_at", "updated_at")

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError("标题至少 3 个字。")
        return value.strip()

    def validate_content(self, value):
        if len(value.strip()) < 20:
            raise serializers.ValidationError("正文至少 20 个字。")
        return value

    def validate(self, attrs):
        """跨字段校验：已发布的文章必须有像样的正文。"""
        status_value = attrs.get("status", getattr(self.instance, "status", None))
        content = attrs.get("content", getattr(self.instance, "content", ""))
        if status_value == Post.Status.PUBLISHED and len(content.strip()) < 50:
            raise serializers.ValidationError(
                {"content": "发布状态的文章正文至少 50 个字符。"}
            )
        return attrs


class CommentSerializer(serializers.ModelSerializer):
    """评论：author 只读（由登录用户决定），post 可写（传文章 id）。"""

    author = AuthorSerializer(read_only=True)
    post_title = serializers.CharField(source="post.title", read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "post", "post_title", "author", "body", "active", "created_at")
        read_only_fields = ("author", "created_at")

    def validate_body(self, value):
        body = value.strip()
        if len(body) < 2:
            raise serializers.ValidationError("评论太短了。")
        if len(body) > 500:
            raise serializers.ValidationError("评论最多 500 个字符。")
        return body

    def validate_post(self, value):
        """只能评论「已发布」或「自己的」草稿文章，防止对他人草稿留言。"""
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if value.status == Post.Status.DRAFT:
            allowed = bool(
                user
                and user.is_authenticated
                and (value.author_id == user.pk or user.is_staff)
            )
            if not allowed:
                raise serializers.ValidationError("只能评论已发布的文章。")
        return value
