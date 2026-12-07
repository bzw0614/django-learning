"""信号（Signals）：让代码在「某个事件发生时」被动通知，实现解耦。

信号的三要素：
1. Signal 实例（Django 内置的 post_save / user_logged_in，或自定义的 lab_ping）；
2. send / send_robust：事件发生时广播；
3. receiver 装饰器：接收者订阅信号并执行逻辑。

本项目在 core/apps.py 的 ready() 中 import 本模块，从而完成注册。
"""

from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import post_delete, post_save
from django.dispatch import Signal, receiver

from .models import Feedback, SignalLog

# ---------------------------------------------------------------------------
# 自定义信号：任何代码都可以 send() 它，接收者们各司其职
# ---------------------------------------------------------------------------
lab_ping = Signal()


@receiver(post_save, sender=Feedback)
def log_feedback_created(sender, instance, created, **kwargs):
    """Feedback 保存后自动记一条日志（created 区分新增还是更新）。"""
    if created:
        SignalLog.objects.create(
            event="post_save → Feedback（内置信号）",
            detail=f"收到来自「{instance.name}」的新反馈：{instance.message[:40]}",
        )


@receiver(post_delete, sender=Feedback)
def log_feedback_deleted(sender, instance, **kwargs):
    SignalLog.objects.create(
        event="post_delete → Feedback（内置信号）",
        detail=f"反馈被删除：「{instance.name}」",
    )


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    SignalLog.objects.create(
        event="user_logged_in（内置信号）",
        detail=f"用户 {user.username} 登录成功",
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    if user is not None:
        SignalLog.objects.create(
            event="user_logged_out（内置信号）",
            detail=f"用户 {user.username} 已退出",
        )


@receiver(lab_ping)
def log_lab_ping(sender, message="", **kwargs):
    """接收自定义信号 lab_ping。"""
    SignalLog.objects.create(
        event="lab_ping（自定义信号）",
        detail=message or "收到一次 ping，但没有携带 message",
    )
