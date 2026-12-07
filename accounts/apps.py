"""accounts 应用配置：注册用户保存后自动创建 Profile 的信号。"""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "账号与权限"

    def ready(self):
        from . import signals  # noqa: F401
