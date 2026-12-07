"""accounts 应用测试：注册、登录、资料、权限、密码。

重点学习：
- TestCase（每个测试独立事务、结束后回滚）
- setUpTestData：类级别数据，只创建一次，执行更快
- self.client.force_login(user)：跳过登录表单，直接以某用户身份发请求
- assertRedirects / assertContains / assertTemplateUsed 等断言
"""

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .forms import RegisterForm

User = get_user_model()

PASSWORD = "LearnDjango2024"


class RegisterTests(TestCase):
    url = reverse("accounts:register")

    def _payload(self, **overrides):
        data = {
            "username": "newbie",
            "email": "newbie@example.com",
            "nickname": "新人",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "agreement": "on",
        }
        data.update(overrides)
        return data

    def test_register_creates_user_profile_and_logs_in(self):
        response = self.client.post(self.url, self._payload())
        self.assertRedirects(response, reverse("core:home"))

        user = User.objects.get(username="newbie")
        self.assertEqual(user.nickname, "新人")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        # 信号自动创建 Profile（一对一）
        self.assertTrue(hasattr(user, "profile"))
        # 注册后自动登录
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(username="old", email="newbie@example.com", password=PASSWORD)
        response = self.client.post(self.url, self._payload())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())
        self.assertContains(response, "邮箱已经注册过")

    def test_agreement_is_required(self):
        payload = self._payload()
        payload.pop("agreement")
        response = self.client.post(self.url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(username="newbie").count(), 0)

    def test_weak_password_is_rejected(self):
        response = self.client.post(
            self.url, self._payload(password1="12345678", password2="12345678")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())

    def test_register_form_email_is_normalized(self):
        form = RegisterForm(
            data=self._payload(email="  NEWBIE@example.com ")
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["email"], "newbie@example.com")

    def test_logged_in_user_is_redirected_away_from_register(self):
        user = User.objects.create_user(username="existing", password=PASSWORD)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse("core:home"))


class LoginLogoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="student", email="student@example.com", password=PASSWORD
        )

    def test_login_then_logout(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "student", "password": PASSWORD}
        )
        self.assertRedirects(response, "/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, "/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_failure_shows_error(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "student", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "正确的用户名和密码")

    def test_login_respects_next_parameter(self):
        profile_url = reverse("accounts:profile")
        response = self.client.post(
            reverse("accounts:login") + f"?next={profile_url}",
            {"username": "student", "password": PASSWORD},
        )
        self.assertRedirects(response, profile_url)

    def test_profile_requires_login(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)


class ProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="student", email="student@example.com", password=PASSWORD
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_profile_page_renders_forms(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile.html")
        self.assertIn("user_form", response.context)
        self.assertIn("profile_form", response.context)

    def test_update_user_and_profile_in_one_submit(self):
        response = self.client.post(
            reverse("accounts:profile"),
            {
                "nickname": "新昵称",
                "email": "student@example.com",
                "bio": "正在学习 Django。",
                "birthday": "2000-01-01",
                "website": "https://example.com",
                "location": "上海",
                "company": "学习实验室",
                "github": "student",
                "motto": "每天进步一点点",
            },
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.nickname, "新昵称")
        self.assertEqual(self.user.profile.location, "上海")
        self.assertEqual(self.user.profile.company, "学习实验室")

    def test_password_change(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": PASSWORD,
                "new_password1": "NewStrongPass2025",
                "new_password2": "NewStrongPass2025",
            },
        )
        self.assertRedirects(response, reverse("accounts:password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrongPass2025"))


class PermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.normal = User.objects.create_user(username="normal", password=PASSWORD)
        cls.staff = User.objects.create_user(
            username="staff", password=PASSWORD, is_staff=True
        )

    def test_staff_only_redirects_anonymous(self):
        response = self.client.get(reverse("accounts:staff_only"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_normal_user_gets_403(self):
        self.client.force_login(self.normal)
        response = self.client.get(reverse("accounts:staff_only"))
        self.assertEqual(response.status_code, 403)

    def test_staff_user_can_access(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("accounts:staff_only"))
        self.assertEqual(response.status_code, 200)

    def test_permission_page_lists_checks(self):
        self.client.force_login(self.normal)
        response = self.client.get(reverse("accounts:permission"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "is_staff")
        self.assertContains(response, "has_perm")


class PasswordResetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="student", email="student@example.com", password=PASSWORD
        )

    def test_reset_sends_email(self):
        response = self.client.post(
            reverse("accounts:password_reset"), {"email": "student@example.com"}
        )
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("重置", mail.outbox[0].subject)
        self.assertIn("/accounts/password/reset/", mail.outbox[0].body)

    def test_reset_done_page(self):
        response = self.client.get(reverse("accounts:password_reset_done"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "邮件已发送")
