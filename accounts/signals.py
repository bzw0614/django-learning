"""accounts 信号：用户创建后自动补一条 Profile。

这是一种常见模式：模型表 A 创建时，自动初始化关联表 B。
注意：逻辑写在信号里要尽量简单，且要处理「已经存在」的情况（get_or_create）。
"""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """新建用户时自动创建 Profile；已存在则跳过。"""
    if created:
        Profile.objects.get_or_create(user=instance)
