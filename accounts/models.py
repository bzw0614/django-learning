"""accounts 模型：自定义用户 + 一对一扩展资料。

为什么一开始就要用自定义 User？
- Django 内置的 User 字段有限，项目做大后经常要加字段；
- AUTH_USER_MODEL 必须在**第一次 migrate 之前**确定，中途更换极其麻烦，
  所以「新建项目就自定义用户模型」是最稳妥的做法。

学习要点：
- AbstractUser：保留内置字段（username/password/email/is_staff...），再加自己的字段；
- OneToOneField：给用户挂一份扩展资料（Profile），一对一的典型用法；
- related_name：让反向查询有语义，如 user.profile、user.posts。
"""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse
from django.utils import timezone


class User(AbstractUser):
    """自定义用户模型：继承 AbstractUser，扩展昵称、头像、简介等字段。"""

    nickname = models.CharField("昵称", max_length=50, blank=True)
    avatar = models.ImageField("头像", upload_to="avatars/%Y/%m/", blank=True)
    bio = models.TextField("个人简介", blank=True)
    birthday = models.DateField("生日", null=True, blank=True)
    website = models.URLField("个人网站", blank=True)
    updated_at = models.DateTimeField("资料更新时间", auto_now=True)

    class Meta:
        verbose_name = "用户"
        verbose_name_plural = "用户"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.username

    @property
    def display_name(self):
        """模板里统一用 display_name，昵称优先、用户名兜底。"""
        return self.nickname or self.username

    def get_absolute_url(self):
        return reverse("accounts:profile")

    @property
    def is_learning_staff(self):
        """示例属性：是否具备“助教”资格（staff 或 superuser）。"""
        return self.is_staff or self.is_superuser


class Profile(models.Model):
    """用户扩展资料：一对一关系，适合放非核心字段，避免 User 表过宽。"""

    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="用户",
    )
    location = models.CharField("所在城市", max_length=60, blank=True)
    company = models.CharField("公司 / 学校", max_length=80, blank=True)
    github = models.CharField("GitHub 用户名", max_length=50, blank=True)
    motto = models.CharField("个性签名", max_length=120, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "用户资料"
        verbose_name_plural = "用户资料"

    def __str__(self):
        return f"{self.user.username} 的资料"

    @property
    def member_days(self):
        """注册天数：演示 Python 属性与时间计算的配合。"""
        return max((timezone.localdate() - self.user.date_joined.date()).days, 0)
