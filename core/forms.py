"""core 应用的表单：ModelForm 与 Form 的对比示范。

学习重点：
- ModelForm 自动根据模型生成字段；
- clean_<field>() 做单字段校验，clean() 做跨字段校验；
- 自定义 widget、help_text、错误信息；
- 文件字段上传时如何校验大小与扩展名。
"""

from pathlib import Path

from django import forms

from .models import Feedback

# 上传演示允许的扩展名（白名单比黑名单安全）
ALLOWED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md", ".pdf", ".zip"}
MAX_UPLOAD_SIZE = 2 * 1024 * 1024  # 2MB


class FeedbackForm(forms.ModelForm):
    """学习反馈表单：ModelForm 的典型用法。"""

    class Meta:
        model = Feedback
        fields = ["name", "email", "rating", "message"]
        widgets = {
            "message": forms.Textarea(
                attrs={"rows": 5, "placeholder": "说说你希望项目补充什么内容……"}
            ),
            "rating": forms.RadioSelect,
        }

    def clean_message(self):
        """字段级校验：clean_<字段名>，返回校验后的值。"""
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("反馈内容至少 10 个字，这样才方便我们理解问题。")
        return message

    def clean(self):
        """表单级校验：需要多个字段一起判断时使用。"""
        cleaned_data = super().clean()
        rating = cleaned_data.get("rating")
        email = cleaned_data.get("email")
        if rating and rating <= 2 and not email:
            # add_error 会把错误挂到指定字段上，模板里可通过 field.errors 显示
            self.add_error("email", "评分较低时请留下邮箱，方便我们回访。")
        return cleaned_data


class UploadForm(forms.Form):
    """普通 Form 的典型用法：不绑定模型，字段完全自定义。"""

    file = forms.FileField(
        label="选择文件",
        widget=forms.ClearableFileInput(attrs={"class": "form-control"}),
        help_text="支持图片、文本、Markdown、PDF、ZIP，最大 2MB",
    )
    description = forms.CharField(
        label="文件说明",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "这个文件是做什么的？（选填）"}),
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if uploaded.size > MAX_UPLOAD_SIZE:
            raise forms.ValidationError(
                f"文件太大了（{uploaded.size / 1024 / 1024:.2f}MB），最大允许 2MB。"
            )
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
            raise forms.ValidationError(f"不支持 {suffix or '无扩展名'} 类型的文件。")
        return uploaded
