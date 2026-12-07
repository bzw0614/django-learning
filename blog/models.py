"""blog 模型：整个项目里最完整的 ORM 示例（详见 docs/04、docs/05）。

包含的 Django 知识点：
- 三种关系：ForeignKey（多对一）、ManyToManyField（多对多）、OneToOneField（见 accounts.Profile）；
- 自关联：Comment.parent -> Comment（回复功能的数据结构）；
- TextChoices：文章状态枚举；
- 自定义 QuerySet（published / search）与自定义 Manager（published）；
- ImageField 上传封面（依赖 Pillow）；
- Meta.ordering / indexes / verbose_name；
- 重写 save() 自动生成唯一 slug、自动补充发布时间；
- get_absolute_url() 与反向解析配合。
"""

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Category(models.Model):
    """文章分类（一对多中的「一」）。"""

    name = models.CharField("名称", max_length=50, unique=True)
    slug = models.SlugField("别名", max_length=60, unique=True, blank=True, allow_unicode=True)
    description = models.CharField("描述", max_length=200, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "分类"
        verbose_name_plural = "分类"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True) or "category"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"{reverse('blog:post_list')}?category={self.slug}"


class Tag(models.Model):
    """文章标签（多对多中的一端）。"""

    name = models.CharField("名称", max_length=30, unique=True)
    slug = models.SlugField("别名", max_length=40, unique=True, blank=True, allow_unicode=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "标签"
        verbose_name_plural = "标签"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True) or "tag"
        super().save(*args, **kwargs)


class PostQuerySet(models.QuerySet):
    """自定义 QuerySet：把常用查询封装成可链式调用的方法。

    好处：views 里的代码更短、更语义化，也方便统一优化。
    """

    def published(self):
        """只取已发布的文章。"""
        return self.filter(status=self.model.Status.PUBLISHED)

    def search(self, keyword: str):
        """标题 / 摘要 / 正文 / 标签 模糊搜索（用 Q 组合 OR 条件）。"""
        keyword = (keyword or "").strip()
        if not keyword:
            return self
        return self.filter(
            models.Q(title__icontains=keyword)
            | models.Q(excerpt__icontains=keyword)
            | models.Q(content__icontains=keyword)
            | models.Q(tags__name__icontains=keyword)
        ).distinct()

    def visible_to(self, user):
        """按访问者身份过滤可见文章。

        - 匿名用户：只看已发布；
        - 普通登录用户：已发布 + 自己的草稿；
        - staff：全部（方便后台/管理场景预览他人草稿）。

        把这条规则收敛在 QuerySet 方法里，详情页、评论、点赞、API 都复用，
        避免各处分别写 Q 条件而出现越权。
        """
        if user is not None and user.is_authenticated:
            if user.is_staff:
                return self
            return self.filter(
                models.Q(status=self.model.Status.PUBLISHED) | models.Q(author=user)
            )
        return self.published()


class PublishedManager(models.Manager.from_queryset(PostQuerySet)):
    """自定义 Manager：Post.published.all() 永远只包含已发布文章。"""

    def get_queryset(self):
        return super().get_queryset().published()


class Post(models.Model):
    """博客文章：项目中使用最频繁的模型。"""

    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PUBLISHED = "published", "已发布"

    title = models.CharField("标题", max_length=200)
    slug = models.SlugField(
        "URL 别名",
        max_length=100,
        unique=True,
        blank=True,
        allow_unicode=True,
        editable=False,
        help_text="留空会自动根据标题生成（支持中文）",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="作者",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
        verbose_name="分类",
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts", verbose_name="标签")
    cover = models.ImageField("封面图", upload_to="covers/%Y/%m/", blank=True)
    excerpt = models.CharField("摘要", max_length=300, blank=True)
    content = models.TextField("正文")
    status = models.CharField(
        "状态", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    views = models.PositiveIntegerField("浏览量", default=0)
    likes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="liked_posts",
        verbose_name="点赞用户",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    published_at = models.DateTimeField("发布时间", null=True, blank=True)

    # objects 是默认管理器；published 是额外注册的「已发布」管理器
    objects = PostQuerySet.as_manager()
    published = PublishedManager()

    class Meta:
        verbose_name = "文章"
        verbose_name_plural = "文章"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="post_status_created_idx"),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # 1) 自动生成唯一 slug（中文标题也支持）
        if not self.slug:
            self.slug = self._build_unique_slug()
        # 2) 第一次发布时补上发布时间
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def _build_unique_slug(self) -> str:
        base = slugify(self.title, allow_unicode=True)[:80] or f"post-{timezone.now():%Y%m%d%H%M%S}"
        slug, index = base, 2
        while Post.objects.exclude(pk=self.pk).filter(slug=slug).exists():
            slug = f"{base}-{index}"
            index += 1
        return slug

    def get_absolute_url(self):
        return reverse("blog:post_detail", kwargs={"slug": self.slug})

    def is_liked_by(self, user) -> bool:
        """当前用户是否点过赞（模板与 API 都会用到）。"""
        return bool(user and user.is_authenticated and self.likes.filter(pk=user.pk).exists())

    @property
    def status_badge(self) -> str:
        return self.get_status_display()

    @property
    def reading_minutes(self) -> int:
        return max(1, round(len(self.content) / 400))


class Comment(models.Model):
    """评论：ForeignKey + 自关联（parent 支持盖楼回复）。"""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="文章",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="评论者",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies",
        verbose_name="父评论",
    )
    body = models.TextField("内容", max_length=500)
    active = models.BooleanField("是否显示", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "评论"
        verbose_name_plural = "评论"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["post", "created_at"], name="comment_post_created_idx")]

    def __str__(self):
        return f"{self.author}: {self.body[:20]}"
