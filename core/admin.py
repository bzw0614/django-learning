"""core 应用的后台配置：管理反馈、信号日志、访问日志。

这里演示 Admin 最常用的一批定制点（详见 docs/08-Admin后台定制.md）：
- list_display / list_filter / search_fields / ordering
- list_editable / readonly_fields / date_hierarchy
- actions（批量操作）
- 自定义 admin 方法并用 admin.display 装饰
- 只读模型（无增删改按钮）
"""

from django.contrib import admin
from django.utils.html import format_html

from .models import Feedback, SignalLog, VisitLog


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("name", "rating_stars", "short_message", "is_handled", "created_at")
    list_filter = ("rating", "is_handled", "created_at")
    search_fields = ("name", "email", "message")
    list_editable = ("is_handled",)
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    actions = ("mark_handled", "mark_unhandled")

    @admin.display(description="满意度", ordering="rating")
    def rating_stars(self, obj):
        return format_html("{} {}", "★" * obj.rating, "☆" * (5 - obj.rating))

    @admin.display(description="内容摘要")
    def short_message(self, obj):
        return obj.message[:40] + ("…" if len(obj.message) > 40 else "")

    @admin.action(description="把选中的反馈标记为「已处理」")
    def mark_handled(self, request, queryset):
        updated = queryset.update(is_handled=True)
        self.message_user(request, f"已处理 {updated} 条反馈。")

    @admin.action(description="把选中的反馈标记为「未处理」")
    def mark_unhandled(self, request, queryset):
        updated = queryset.update(is_handled=False)
        self.message_user(request, f"已重置 {updated} 条反馈。")


@admin.register(SignalLog)
class SignalLogAdmin(admin.ModelAdmin):
    list_display = ("event", "short_detail", "created_at")
    list_filter = ("event", "created_at")
    search_fields = ("event", "detail")
    readonly_fields = ("event", "detail", "created_at")
    ordering = ("-created_at",)

    @admin.display(description="详情")
    def short_detail(self, obj):
        return obj.detail[:60] + ("…" if len(obj.detail) > 60 else "")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(VisitLog)
class VisitLogAdmin(admin.ModelAdmin):
    list_display = ("method", "path", "status_code", "duration_ms", "created_at")
    list_filter = ("method", "status_code")
    search_fields = ("path",)
    readonly_fields = ("path", "method", "status_code", "duration_ms", "created_at")
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False
