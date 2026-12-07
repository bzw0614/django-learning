"""core 应用的模型：为「表单 / 信号 / 中间件 / 文档」等演示提供数据落点。

学习重点：
- TextChoices / IntegerChoices 枚举；
- auto_now_add / auto_now 的区别；
- Meta.ordering、verbose_name、索引；
- 一个应用可以同时放多个互不相干的小模型。
"""

from django.db import models


class Feedback(models.Model):
    """学习反馈：用于演示 ModelForm、后台管理和 post_save 信号。"""

    class Rating(models.IntegerChoices):
        ONE = 1, "1 星 · 很差"
        TWO = 2, "2 星 · 一般"
        THREE = 3, "3 星 · 还行"
        FOUR = 4, "4 星 · 不错"
        FIVE = 5, "5 星 · 很好"

    name = models.CharField("昵称", max_length=50)
    email = models.EmailField("邮箱", blank=True, help_text="选填，方便我们回访")
    rating = models.PositiveSmallIntegerField(
        "满意度", choices=Rating.choices, default=Rating.FIVE
    )
    message = models.TextField("反馈内容")
    is_handled = models.BooleanField("已处理", default=False)
    created_at = models.DateTimeField("提交时间", auto_now_add=True)

    class Meta:
        verbose_name = "学习反馈"
        verbose_name_plural = "学习反馈"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["-created_at"], name="feedback_created_idx")]

    def __str__(self):
        return f"{self.name}：{self.message[:20]}"


class SignalLog(models.Model):
    """记录信号触发情况，供「信号实验室」页面展示。"""

    event = models.CharField("信号名称", max_length=80)
    detail = models.TextField("详情", blank=True)
    created_at = models.DateTimeField("触发时间", auto_now_add=True)

    class Meta:
        verbose_name = "信号日志"
        verbose_name_plural = "信号日志"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event} @ {self.created_at:%H:%M:%S}"


class VisitLog(models.Model):
    """中间件在每次访问 /lab/ 时写入的访问日志。"""

    path = models.CharField("路径", max_length=255)
    method = models.CharField("方法", max_length=10)
    status_code = models.PositiveSmallIntegerField("状态码", null=True, blank=True)
    duration_ms = models.FloatField("耗时（毫秒）", default=0)
    created_at = models.DateTimeField("访问时间", auto_now_add=True)

    class Meta:
        verbose_name = "实验访问日志"
        verbose_name_plural = "实验访问日志"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.method} {self.path} -> {self.status_code}"
