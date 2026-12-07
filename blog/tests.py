"""blog 应用测试：模型、列表/详情、CRUD 权限、评论、点赞、Feed、Sitemap。

这是最值得反复读的测试文件：它把「一个完整业务」的行为约定全部写成了代码。
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .forms import PostForm
from .models import Category, Comment, Post, Tag

User = get_user_model()
PASSWORD = "LearnDjango2024"
LONG_CONTENT = (
    "这是一篇用于自动化测试的文章正文，内容需要足够长才能满足发布要求。"
    "我们再多写一些句子，确保它稳定超过五十个字符，这样测试关注的就是行为而不是字数边界。"
)


class BlogTestData(TestCase):
    """公共测试数据：8 篇已发布文章 + 1 篇草稿 + 分类/标签/评论。"""

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="writer", password=PASSWORD)
        cls.other = User.objects.create_user(username="other", password=PASSWORD)
        cls.staff = User.objects.create_user(username="staff", password=PASSWORD, is_staff=True)

        cls.category = Category.objects.create(name="测试分类", description="用于测试")
        cls.tag = Tag.objects.create(name="测试标签")

        cls.posts = []
        for index in range(8):
            post = Post.objects.create(
                title=f"列表文章 {index}",
                author=cls.author,
                category=cls.category,
                excerpt=f"第 {index} 篇文章的摘要",
                content=LONG_CONTENT,
                status=Post.Status.PUBLISHED,
            )
            if index == 0:
                post.tags.add(cls.tag)
            cls.posts.append(post)

        cls.post = cls.posts[0]
        cls.draft = Post.objects.create(
            title="还没写完的草稿",
            author=cls.author,
            category=cls.category,
            content=LONG_CONTENT,
            status=Post.Status.DRAFT,
        )


class PostModelTests(BlogTestData):
    def test_slug_is_auto_generated(self):
        self.assertTrue(self.post.slug)
        self.assertEqual(self.post.slug, "列表文章-0")

    def test_slug_is_unique(self):
        duplicate = Post.objects.create(
            title=self.post.title,
            author=self.author,
            content=LONG_CONTENT,
            status=Post.Status.PUBLISHED,
        )
        self.assertNotEqual(duplicate.slug, self.post.slug)
        self.assertTrue(duplicate.slug.startswith(self.post.slug))

    def test_published_manager_excludes_drafts(self):
        self.assertIn(self.post, Post.published.all())
        self.assertNotIn(self.draft, Post.published.all())

    def test_search_queryset(self):
        self.assertIn(self.post, Post.objects.search("列表文章"))
        self.assertEqual(Post.objects.search("").count(), Post.objects.count())

    def test_get_absolute_url(self):
        self.assertEqual(
            self.post.get_absolute_url(),
            reverse("blog:post_detail", kwargs={"slug": self.post.slug}),
        )

    def test_like_helper(self):
        self.assertFalse(self.post.is_liked_by(self.other))
        self.post.likes.add(self.other)
        self.assertTrue(self.post.is_liked_by(self.other))

    def test_reading_minutes(self):
        self.assertGreaterEqual(self.post.reading_minutes, 1)


class PostListViewTests(BlogTestData):
    url = reverse("blog:post_list")

    def test_first_page_pagination(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blog/list.html")
        self.assertEqual(len(response.context["posts"]), 6)

    def test_second_page(self):
        response = self.client.get(self.url, {"page": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["posts"]), 2)

    def test_invalid_page_returns_404(self):
        """ListView 默认对非法页码抛 404（对比实验页用 get_page 做兜底）。"""
        response = self.client.get(self.url, {"page": "abc"})
        self.assertEqual(response.status_code, 404)

    def test_draft_is_not_listed(self):
        response = self.client.get(self.url)
        self.assertNotIn(self.draft, response.context["posts"])

    def test_search_filter(self):
        response = self.client.get(self.url, {"search": "列表文章 3"})
        self.assertEqual(response.context["paginator"].count, 1)

    def test_category_filter(self):
        response = self.client.get(self.url, {"category": self.category.slug})
        self.assertEqual(response.context["paginator"].count, 8)

    def test_tag_filter(self):
        response = self.client.get(self.url, {"tag": self.tag.slug})
        self.assertEqual(response.context["paginator"].count, 1)

    def test_ordering_popular(self):
        self.posts[7].views = 9999
        self.posts[7].save(update_fields=["views"])
        response = self.client.get(self.url, {"ordering": "popular"})
        self.assertEqual(response.context["posts"][0].pk, self.posts[7].pk)


class PostDetailViewTests(BlogTestData):
    def test_detail_renders_and_increments_views(self):
        old_views = self.post.views
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blog/detail.html")
        self.post.refresh_from_db()
        self.assertEqual(self.post.views, old_views + 1)

    def test_draft_is_404_for_anonymous(self):
        response = self.client.get(self.draft.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_draft_is_visible_to_author(self):
        self.client.force_login(self.author)
        response = self.client.get(self.draft.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "草稿")

    def test_staff_can_preview_others_draft(self):
        """staff 可以预览他人的草稿（后台管理场景），修复编辑后跳回 404 的问题。"""
        self.client.force_login(self.staff)
        response = self.client.get(self.draft.get_absolute_url())
        self.assertEqual(response.status_code, 200)

    def test_staff_edit_redirect_target_is_accessible(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("blog:post_edit", args=[self.draft.slug]),
            {
                "title": "staff 改过的草稿",
                "content": LONG_CONTENT,
                "status": Post.Status.DRAFT,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(response.url).status_code, 200)

    def test_comment_form_and_comments(self):
        Comment.objects.create(post=self.post, author=self.other, body="第一条评论")
        response = self.client.get(self.post.get_absolute_url())
        self.assertContains(response, "第一条评论")
        self.assertIn("comment_form", response.context)


class PostCrudTests(BlogTestData):
    def test_create_requires_login(self):
        response = self.client.get(reverse("blog:post_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_logged_in_user_can_create_post(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("blog:post_create"),
            {
                "title": "我的新文章",
                "category": self.category.pk,
                "tags": [self.tag.pk],
                "excerpt": "新文章摘要",
                "content": LONG_CONTENT,
                "status": Post.Status.PUBLISHED,
            },
        )
        new_post = Post.objects.get(title="我的新文章")
        self.assertRedirects(response, new_post.get_absolute_url())
        self.assertEqual(new_post.author, self.author)
        self.assertEqual(list(new_post.tags.all()), [self.tag])
        self.assertIsNotNone(new_post.published_at)

    def test_short_content_is_rejected(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("blog:post_create"),
            {"title": "太短的正文", "content": "太短", "status": Post.Status.DRAFT},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "正文至少 20 个字")
        self.assertFalse(Post.objects.filter(title="太短的正文").exists())

    def test_published_post_requires_longer_content(self):
        """页面表单与 API 的发布规则保持一致：发布要 ≥50 字，草稿 ≥20 字。"""
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("blog:post_create"),
            {
                "title": "太短的发布文章",
                "content": "这是超过二十个字但不足五十个字的正文内容，用来验证发布规则。",
                "status": Post.Status.PUBLISHED,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "发布状态的文章正文至少 50 个字")
        self.assertFalse(Post.objects.filter(title="太短的发布文章").exists())

    def test_other_user_cannot_edit(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("blog:post_edit", args=[self.post.slug]))
        self.assertEqual(response.status_code, 403)

    def test_staff_can_edit_others_post(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("blog:post_edit", args=[self.post.slug]))
        self.assertEqual(response.status_code, 200)

    def test_owner_can_edit(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("blog:post_edit", args=[self.post.slug]),
            {
                "title": "修改后的标题",
                "category": self.category.pk,
                "excerpt": "修改后的摘要",
                "content": LONG_CONTENT + "补充内容。",
                "status": Post.Status.PUBLISHED,
            },
        )
        self.assertRedirects(response, self.post.get_absolute_url())
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "修改后的标题")
        # slug 不该随标题变化（保护已有链接）
        self.assertEqual(self.post.slug, "列表文章-0")

    def test_other_user_cannot_delete(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("blog:post_delete", args=[self.post.slug]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_owner_can_delete(self):
        self.client.force_login(self.author)
        response = self.client.post(reverse("blog:post_delete", args=[self.draft.slug]))
        self.assertRedirects(response, reverse("blog:post_list"))
        self.assertFalse(Post.objects.filter(pk=self.draft.pk).exists())

    def test_my_posts_lists_only_my_posts(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("blog:my_posts"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["paginator"].count, 0)


class CommentTests(BlogTestData):
    url = reverse("blog:comment_create", args=["列表文章-0"])

    def test_comment_requires_login(self):
        response = self.client.post(self.url, {"body": "匿名评论"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
        self.assertEqual(Comment.objects.count(), 0)

    def test_logged_in_user_can_comment(self):
        self.client.force_login(self.other)
        response = self.client.post(self.url, {"body": "这是一条正常评论"})
        self.assertRedirects(
            response, self.post.get_absolute_url() + "#comments"
        )
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.other)
        self.assertEqual(comment.post, self.post)

    def test_too_short_comment_is_rejected(self):
        self.client.force_login(self.other)
        self.client.post(self.url, {"body": "嗯"})
        self.assertEqual(Comment.objects.count(), 0)

    def test_cannot_comment_on_others_draft(self):
        """草稿只能作者本人/ staff 参与，其他人不能评论（否则会泄露草稿内容）。"""
        draft_url = reverse("blog:comment_create", args=[self.draft.slug])
        self.client.force_login(self.other)
        response = self.client.post(draft_url, {"body": "试图评论别人的草稿"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.count(), 0)

    def test_author_can_comment_on_own_draft(self):
        draft_url = reverse("blog:comment_create", args=[self.draft.slug])
        self.client.force_login(self.author)
        response = self.client.post(draft_url, {"body": "作者给自己的草稿留个标记"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Comment.objects.count(), 1)

    def test_cannot_like_others_draft(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("blog:post_like", args=[self.draft.slug]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 404)

    def test_inactive_comments_are_hidden(self):
        Comment.objects.create(post=self.post, author=self.other, body="隐藏的评论", active=False)
        response = self.client.get(self.post.get_absolute_url())
        self.assertNotContains(response, "隐藏的评论")


class LikeTests(BlogTestData):
    url = reverse("blog:post_like", args=["列表文章-0"])

    def test_like_requires_login(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)

    def test_like_toggle_with_ajax(self):
        self.client.force_login(self.other)
        response = self.client.post(self.url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["liked"])
        self.assertEqual(response.json()["like_count"], 1)

        response = self.client.post(self.url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(response.json()["liked"])
        self.assertEqual(response.json()["like_count"], 0)

    def test_like_without_ajax_redirects(self):
        self.client.force_login(self.other)
        response = self.client.post(self.url)
        self.assertRedirects(response, self.post.get_absolute_url())


class FeedAndSitemapTests(BlogTestData):
    def test_rss_feed(self):
        response = self.client.get(reverse("blog:post_feed"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/rss+xml"))
        self.assertContains(response, "列表文章 0")

    def test_sitemap(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "urlset")
        self.assertContains(response, "blog/post/")


class PostFormTests(BlogTestData):
    def test_form_rejects_short_title(self):
        form = PostForm(
            data={"title": "短", "content": LONG_CONTENT, "status": Post.Status.DRAFT}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)

    def test_form_accepts_valid_data(self):
        form = PostForm(
            data={
                "title": "合法标题",
                "content": LONG_CONTENT,
                "status": Post.Status.DRAFT,
                "category": self.category.pk,
                "tags": [self.tag.pk],
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
