"""accounts 视图：注册、登录（使用内置视图）、个人中心、权限演示。

Django 已经把认证相关的事情做得很好，能用内置视图就不要自己造：
- LoginView / LogoutView / PasswordChangeView / PasswordResetView 等
- 通过 template_name / success_url / form_class 定制外观与行为

这里只自己实现三个页面视图：
1. RegisterView：注册成功后自动登录；
2. ProfileView：一个页面同时编辑 User 和 Profile 两个表单；
3. PermissionDemoView：展示当前用户的权限与分组；
另有 staff_only 函数视图演示「已登录但非 staff → 403」。
"""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView

from .forms import ProfileForm, RegisterForm, UserForm
from .models import Profile


class RegisterView(CreateView):
    """注册：CreateView 负责表单校验与保存，我们只补「自动登录」这一步。"""

    form_class = RegisterForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("core:home")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            messages.info(request, "你已经登录，无需重复注册。")
            return redirect("core:home")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)  # 注册后直接登录
        messages.success(self.request, f"欢迎加入，{self.object.display_name}！")
        return response


class ProfileView(LoginRequiredMixin, TemplateView):
    """个人中心：同时编辑 UserForm 与 ProfileForm。

    GET  ：展示两个未绑定表单 + 统计信息
    POST ：分别校验两个表单，全部通过才一起保存（避免部分成功）
    """

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        profile, _ = Profile.objects.get_or_create(user=user)
        context.setdefault("user_form", UserForm(instance=user))
        context.setdefault("profile_form", ProfileForm(instance=profile))
        context.update(
            {
                "profile": profile,
                "post_count": user.posts.count(),
                "comment_count": user.comments.count(),
                "liked_count": user.liked_posts.count(),
                "permissions": sorted(user.get_all_permissions()),
                "groups": user.groups.all(),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        user = request.user
        profile, _ = Profile.objects.get_or_create(user=user)
        user_form = UserForm(request.POST, request.FILES, instance=user)
        profile_form = ProfileForm(request.POST, instance=profile)

        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "资料已更新。")
            return redirect("accounts:profile")

        messages.error(request, "表单里有错误，请检查后再提交。")
        return self.render_to_response(
            self.get_context_data(user_form=user_form, profile_form=profile_form)
        )


class PermissionDemoView(LoginRequiredMixin, TemplateView):
    """权限演示：展示当前用户的权限、分组，以及常见的权限判断结果。"""

    template_name = "accounts/permission.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["permissions"] = sorted(user.get_all_permissions())
        context["groups"] = user.groups.all()
        context["checks"] = [
            ("request.user.is_authenticated", user.is_authenticated),
            ("request.user.is_staff", user.is_staff),
            ("request.user.is_superuser", user.is_superuser),
            ('user.has_perm("blog.add_post")', user.has_perm("blog.add_post")),
            ('user.has_perm("blog.change_post")', user.has_perm("blog.change_post")),
            ('user.has_perm("blog.delete_post")', user.has_perm("blog.delete_post")),
            ('user.has_perm("core.view_feedback")', user.has_perm("core.view_feedback")),
        ]
        return context


@login_required
def staff_only(request):
    """只有 staff 才能访问。

    这里显式抛出 PermissionDenied，演示「已登录但无权限 → 403」的标准做法。
    注意：user_passes_test 在用户未通过判断时总是重定向到登录页（无论是否已登录），
    所以需要 403 语义时，显式抛 PermissionDenied 更清晰。
    """
    if not request.user.is_staff:
        raise PermissionDenied("只有 staff 可以访问这个页面。")
    return render(request, "accounts/staff_only.html")
