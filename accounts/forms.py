"""accounts 表单：注册、资料编辑。

学习要点：
- 继承 UserCreationForm 可直接获得 password1/password2 的「两次输入 + 校验」逻辑；
- UserCreationForm.Meta.fields 只默认包含 username，需要显式加上自定义字段；
- ModelForm 的 instance 参数用于「编辑已有对象」。
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Profile, User


class RegisterForm(UserCreationForm):
    """注册表单：用户名 + 邮箱 + 昵称 + 两次密码 + 学习守则。"""

    email = forms.EmailField(
        label="邮箱",
        required=True,
        help_text="用于找回密码，请填写真实邮箱",
    )
    nickname = forms.CharField(
        label="昵称",
        required=False,
        max_length=50,
        help_text="选填，显示在文章和评论上",
    )
    agreement = forms.BooleanField(
        label="我已阅读并同意《学习守则》",
        required=True,
        error_messages={"required": "需要先同意学习守则才能注册。"},
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "nickname")

    def clean_email(self):
        """邮箱唯一性校验（内置 User 的 email 字段并没有 unique=True）。"""
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("这个邮箱已经注册过了，试试直接登录。")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.nickname = self.cleaned_data.get("nickname", "")
        if commit:
            user.save()
        return user


class UserForm(forms.ModelForm):
    """编辑用户基本资料。头像用 ImageField，会自动用 Pillow 校验图片。"""

    class Meta:
        model = User
        fields = ("nickname", "email", "avatar", "birthday", "website", "bio")
        widgets = {
            "birthday": forms.DateInput(attrs={"type": "date"}),
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "介绍一下你自己……"}),
        }


class ProfileForm(forms.ModelForm):
    """编辑一对一扩展资料。"""

    class Meta:
        model = Profile
        fields = ("location", "company", "github", "motto")
        widgets = {
            "motto": forms.TextInput(attrs={"placeholder": "用一句话总结你正在学什么"}),
        }
