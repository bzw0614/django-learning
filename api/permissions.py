"""自定义 DRF 权限。

DRF 的权限分两层：
- has_permission：请求级别（列表、创建），拿不到具体对象；
- has_object_permission：对象级别（详情、更新、删除），拿到 obj 后再判断。

本项目文章/评论都遵循「任何人可读，只有作者（或 staff）可改」。
"""

from rest_framework import permissions


class IsAuthorOrReadOnly(permissions.BasePermission):
    """只读开放；写操作要求是对象作者或 staff。"""

    message = "只有作者本人（或管理员）可以修改这个对象。"

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        owner = getattr(obj, "author", None)
        if owner is None:
            return bool(request.user and request.user.is_staff)
        return bool(
            request.user
            and request.user.is_authenticated
            and (owner == request.user or request.user.is_staff)
        )


class IsStaffOrReadOnly(permissions.BasePermission):
    """只读开放；写操作仅 staff。"""

    message = "这个操作需要 staff 权限。"

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)
