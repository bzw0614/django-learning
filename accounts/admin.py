"""accounts 后台：把自定义 User 与 Profile 一起编辑。

BaseUserAdmin 已经处理了密码哈希、权限勾选等复杂逻辑，
我们只需要追加自定义字段（fieldsets）和内联的 Profile（inline）。
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Profile, User


class ProfileInline(admin.StackedInline):
    """在用户编辑页内联编辑一对一资料。"""

    model = Profile
    can_delete = False
    verbose_name_plural = "扩展资料"
    fk_name = "user"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "nickname", "email", "is_staff", "is_active", "date_joined")
    list_filter = ("is_staff", "is_superuser", "is_active", "groups", "date_joined")
    search_fields = ("username", "nickname", "email")
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "扩展资料",
            {"fields": ("nickname", "avatar", "bio", "birthday", "website")},
        ),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("扩展资料", {"fields": ("nickname", "email")}),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "location", "company", "github", "updated_at")
    search_fields = ("user__username", "location", "company", "motto")
    list_select_related = ("user",)
