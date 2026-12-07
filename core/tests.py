"""core 应用测试：公开页面、健康检查、表单、中间件、信号、Markdown、管理命令。

运行方式：
    python manage.py test core
    python manage.py test core.tests.PublicPageTests.test_home_page
"""

import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.template import Context
from django.urls import reverse

from blog.models import Category, Post
from core.forms import FeedbackForm
from core.markdown_utils import render_markdown
from core.models import Feedback, SignalLog, VisitLog
from core.templatetags.core_tags import query_string, reading_time

User = get_user_model()


class PublicPageTests(TestCase):
    """公开页面都应该能正常打开（不依赖数据库数据）。"""

    def test_home_page(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertContains(response, "学习路线")
        self.assertContains(response, "Django 学习实验室")

    def test_health_endpoint(self):
        response = self.client.get(reverse("core:health"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("django", data)
        self.assertIn("time", data)

    def test_all_lab_pages(self):
        """实验室相关页面逐一访问（含索引与整页缓存演示页），防止模板/视图改坏。"""
        lab_url_names = [
            "core:lab_index",
            "core:lab_request",
            "core:lab_template",
            "core:lab_orm",
            "core:lab_form",
            "core:lab_cbv",
            "core:lab_cache",
            "core:lab_cache_page",
            "core:lab_session",
            "core:lab_pagination",
            "core:lab_signals",
            "core:lab_messages",
            "core:lab_i18n",
            "core:lab_middleware",
        ]
        for name in lab_url_names:
            with self.subTest(url_name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200, msg=f"{name} 返回了 {response.status_code}")

    def test_upload_lab_requires_login(self):
        """上传实验需要登录：上传接口必须做身份校验。"""
        response = self.client.get(reverse("core:lab_upload"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_upload_lab_available_after_login(self):
        uploader = User.objects.create_user(username="uploader", password="LearnDjango2024")
        self.client.force_login(uploader)
        response = self.client.get(reverse("core:lab_upload"))
        self.assertEqual(response.status_code, 200)

    def test_lab_pagination_handles_invalid_page(self):
        """实验室用 Paginator.get_page()，非法页码会兜底到第一页。"""
        response = self.client.get(reverse("core:lab_pagination"), {"page": "999"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 1)

    def test_docs_index(self):
        response = self.client.get(reverse("core:docs_index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "文档中心")
        self.assertContains(response, "学习路线")

    def test_docs_detail_renders_markdown(self):
        response = self.client.get(reverse("core:docs_detail", args=["00-roadmap"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "第 0")
        self.assertIn("content", response.context)
        self.assertTrue(response.context["content"])

    def test_docs_detail_unknown_slug_is_404(self):
        response = self.client.get(reverse("core:docs_detail", args=["not-a-real-chapter"]))
        self.assertEqual(response.status_code, 404)

    def test_custom_404_page(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "这个页面不存在", status_code=404)


class MiddlewareTests(TestCase):
    def test_response_timing_header(self):
        response = self.client.get(reverse("core:home"))
        self.assertIn("X-Response-Time-Ms", response)
        self.assertGreaterEqual(float(response["X-Response-Time-Ms"]), 0)
        self.assertEqual(response["X-Demo-Middleware"], "RequestTimingMiddleware")

    def test_lab_visit_is_logged(self):
        before = VisitLog.objects.count()
        self.client.get(reverse("core:lab_index"))
        self.assertEqual(VisitLog.objects.count(), before + 1)
        latest = VisitLog.objects.order_by("-created_at", "-pk").first()
        self.assertEqual(latest.path, "/lab/")
        self.assertEqual(latest.status_code, 200)

    def test_non_lab_request_is_not_logged(self):
        before = VisitLog.objects.count()
        self.client.get(reverse("core:home"))
        self.assertEqual(VisitLog.objects.count(), before)


class FeedbackFormTests(TestCase):
    url = reverse("core:lab_form")

    def test_valid_feedback_redirects_and_saves(self):
        response = self.client.post(
            self.url,
            {"name": "小明", "email": "ming@example.com", "rating": 5, "message": "这个项目写得非常清楚！"},
        )
        self.assertRedirects(response, self.url)
        self.assertEqual(Feedback.objects.count(), 1)
        self.assertEqual(Feedback.objects.first().name, "小明")

    def test_short_message_is_rejected(self):
        response = self.client.post(
            self.url, {"name": "小明", "rating": 5, "message": "太短"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Feedback.objects.count(), 0)
        self.assertContains(response, "至少 10 个字")

    def test_low_rating_requires_email(self):
        form = FeedbackForm(
            data={"name": "路人", "email": "", "rating": 1, "message": "这段反馈有十个字以上。"}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_feedback_post_save_signal_writes_log(self):
        Feedback.objects.create(name="测试", rating=5, message="触发 post_save 信号。")
        self.assertTrue(
            SignalLog.objects.filter(event__contains="post_save").exists()
        )


class SignalTests(TestCase):
    def test_custom_signal_can_be_sent_from_view(self):
        response = self.client.post(
            reverse("core:lab_signals"), {"action": "ping", "message": "hello signal"}
        )
        self.assertRedirects(response, reverse("core:lab_signals"))
        self.assertTrue(
            SignalLog.objects.filter(event__contains="lab_ping", detail="hello signal").exists()
        )

    def test_signal_logs_are_rendered(self):
        SignalLog.objects.create(event="测试信号", detail="用于渲染测试")
        response = self.client.get(reverse("core:lab_signals"))
        self.assertContains(response, "测试信号")


class MarkdownUtilsTests(TestCase):
    def test_headings_paragraphs_and_code(self):
        html, toc = render_markdown(
            "# 一级标题\n\n正文**粗体**与`代码`。\n\n- 列表项 A\n- 列表项 B\n\n```python\nprint('hi')\n```"
        )
        self.assertIn("<h1", html)
        self.assertIn("<strong>粗体</strong>", html)
        self.assertIn("<code>代码</code>", html)
        self.assertIn("<ul>", html)
        self.assertIn("language-python", html)
        self.assertEqual(toc[0]["level"], 1)
        self.assertEqual(toc[0]["title"], "一级标题")

    def test_html_is_escaped(self):
        html, _ = render_markdown("<script>alert(1)</script>")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_unsafe_link_protocol_is_ignored(self):
        html, _ = render_markdown("[点我](javascript:alert(1))")
        self.assertNotIn("javascript:", html)

    def test_double_quotes_are_escaped(self):
        html, _ = render_markdown('他说："你好"')
        self.assertIn("&quot;", html)
        self.assertNotIn('"你好"', html)


class TemplateTagTests(TestCase):
    def test_query_string_preserves_other_params(self):
        request = RequestFactory().get("/blog/?search=django&page=1")
        result = query_string(Context({"request": request}), page=2)
        self.assertIn("search=django", result)
        self.assertIn("page=2", result)

    def test_query_string_can_remove_param(self):
        request = RequestFactory().get("/blog/?category=orm&page=3")
        result = query_string(Context({"request": request}), category="", page=1)
        self.assertNotIn("category=", result)
        self.assertIn("page=1", result)

    def test_reading_time(self):
        self.assertEqual(reading_time(""), 1)
        self.assertEqual(reading_time("字" * 400), 1)
        self.assertEqual(reading_time("字" * 1200), 3)


class I18nTests(TestCase):
    """验证 LocaleMiddleware + set_language 真的能切换语言。"""

    def test_language_switch_takes_effect(self):
        url = reverse("core:lab_i18n")
        response = self.client.get(url)
        self.assertEqual(response.context["current_language"], "zh-hans")

        self.client.post(reverse("set_language"), {"language": "en", "next": url})
        response = self.client.get(url)
        self.assertEqual(response.context["current_language"], "en")


class AdminSmokeTests(TestCase):
    """Admin 是 Django 的招牌功能，至少保证登录页和管理首页能打开。"""

    def test_admin_redirects_anonymous_to_login(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_admin_index_after_login(self):
        admin_user = User.objects.create_superuser(
            username="root", email="root@example.com", password="LearnDjango2024"
        )
        self.client.force_login(admin_user)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)
        # core/apps.py 的 ready() 里定制了站点标题
        self.assertContains(response, "管理后台")
        # 各应用的模型都已注册
        self.assertContains(response, "文章")
        self.assertContains(response, "用户")


class ManagementCommandTests(TestCase):
    def test_stats_command(self):
        output = StringIO()
        call_command("stats", stdout=output)
        self.assertIn("数据概览", output.getvalue())

    def test_export_posts_creates_csv(self):
        user = User.objects.create_user(username="exporter", password="LearnDjango2024")
        Post.objects.create(
            title="导出的文章",
            author=user,
            content="这是一篇用于验证 CSV 导出的文章正文内容。",
            status=Post.Status.PUBLISHED,
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "posts.csv"
            call_command("export_posts", output=str(csv_path))
            self.assertTrue(csv_path.exists())
            content = csv_path.read_text(encoding="utf-8-sig")
            self.assertIn("导出的文章", content)
            self.assertIn("标题", content)

    def test_seed_demo_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        first_counts = (User.objects.count(), Post.objects.count(), Feedback.objects.count())
        call_command("seed_demo", verbosity=0)
        second_counts = (User.objects.count(), Post.objects.count(), Feedback.objects.count())
        self.assertEqual(first_counts, second_counts)
        self.assertTrue(Post.objects.published().exists())
        self.assertTrue(Category.objects.exists())
