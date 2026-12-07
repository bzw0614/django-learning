"""blog 后台：最常用的 Admin 定制几乎都在这里。

学习点：
- list_display / list_filter / search_fields / date_hierarchy
- list_editable：列表页直接修改字段
- list_select_related：列表页避免 N+1
- filter_horizontal：多对多字段的左右穿梭框
- readonly_fields / fieldsets：精细控制编辑页布局
- 自定义列（admin.display 装饰器）
- actions：批量发布 / 撤回
"""

from django.contrib import admin
from django.utils.html import format_html

from .models import Category, Comment, Post, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "post_count", "created_at")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="文章数")
    def post_count(self, obj):
        return obj.posts.count()


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "created_at")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "author",
        "status",
        "views",
        "like_count",
        "comment_count",
        "created_at",
    )
    list_filter = ("status", "category", "author", "created_at")
    search_fields = ("title", "excerpt", "content")
    date_hierarchy = "created_at"
    list_editable = ("status",)
    list_select_related = ("author", "category")
    filter_horizontal = ("tags",)
    readonly_fields = ("slug", "views", "created_at", "updated_at", "published_at")
    actions = ("make_published", "make_draft")
    fieldsets = (
        ("基本信息", {"fields": ("title", "slug", "author", "category", "tags", "status")}),
        ("展示内容", {"fields": ("cover", "excerpt", "content")}),
        ("统计", {"fields": ("views", "created_at", "updated_at", "published_at")}),
    )

    @admin.display(description="点赞数")
    def like_count(self, obj):
        return obj.likes.count()

    @admin.display(description="评论数")
    def comment_count(self, obj):
        return obj.comments.count()

    @admin.action(description="批量发布选中的文章")
    def make_published(self, request, queryset):
        updated = queryset.update(status=Post.Status.PUBLISHED)
        self.message_user(request, f"已发布 {updated} 篇文章。")

    @admin.action(description="批量撤回为草稿")
    def make_draft(self, request, queryset):
        updated = queryset.update(status=Post.Status.DRAFT)
        self.message_user(request, f"已撤回 {updated} 篇文章。")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("short_body", "post", "author", "active", "created_at")
    list_filter = ("active", "created_at")
    search_fields = ("body", "author__username", "post__title")
    list_editable = ("active",)
    list_select_related = ("post", "author")
    readonly_fields = ("created_at",)
    actions = ("approve", "reject")

    @admin.display(description="内容")
    def short_body(self, obj):
        return format_html("{}", obj.body[:50] + ("…" if len(obj.body) > 50 else ""))

    @admin.action(description="显示选中的评论")
    def approve(self, request, queryset):
        updated = queryset.update(active=True)
        self.message_user(request, f"已显示 {updated} 条评论。")

    @admin.action(description="隐藏选中的评论")
    def reject(self, request, queryset):
        updated = queryset.update(active=False)
        self.message_user(request, f"已隐藏 {updated} 条评论。")
