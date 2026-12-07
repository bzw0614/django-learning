"""api 应用测试：DRF 的认证、权限、分页、过滤、自定义 action。

使用 rest_framework.test.APITestCase / APIClient：
- self.client.force_authenticate(user=...) 直接以某用户身份调用接口；
- self.client.credentials(HTTP_AUTHORIZATION="Token xxx") 演示 Token 认证；
- 响应是 Response 的渲染结果，response.json() 得到结构化数据。
"""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from blog.models import Category, Comment, Post, Tag

User = get_user_model()
PASSWORD = "LearnDjango2024"
LONG_CONTENT = (
    "这是用于 API 测试的文章正文。接口要求发布状态的文章正文至少五十个字符，"
    "所以这里故意写得长一些，确保校验能够通过，也让测试更接近真实内容。"
    "再补充一句，让长度稳定超过阈值。"
)


class ApiTestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="api-author", password=PASSWORD)
        cls.other = User.objects.create_user(username="api-other", password=PASSWORD)
        cls.staff = User.objects.create_user(
            username="api-staff", password=PASSWORD, is_staff=True
        )
        cls.category = Category.objects.create(name="API 分类")
        cls.tag = Tag.objects.create(name="API 标签")

        cls.post = Post.objects.create(
            title="API 测试文章",
            author=cls.author,
            category=cls.category,
            excerpt="API 测试摘要",
            content=LONG_CONTENT,
            status=Post.Status.PUBLISHED,
        )
        cls.post.tags.add(cls.tag)

        cls.draft = Post.objects.create(
            title="API 测试草稿",
            author=cls.author,
            content=LONG_CONTENT,
            status=Post.Status.DRAFT,
        )
        cls.comment = Comment.objects.create(
            post=cls.post, author=cls.other, body="API 测试评论"
        )

    def setUp(self):
        # 节流计数存在缓存里，每个用例前清空，避免测试之间相互影响
        cache.clear()

    @property
    def post_list_url(self):
        return reverse("api:post-list")

    @property
    def post_detail_url(self):
        return reverse("api:post-detail", args=[self.post.slug])


class PostApiTests(ApiTestBase):
    def test_anonymous_can_list_published_posts(self):
        response = self.client.get(self.post_list_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["title"], "API 测试文章")
        self.assertEqual(data["results"][0]["author"]["username"], "api-author")

    def test_draft_hidden_from_anonymous(self):
        response = self.client.get(self.post_list_url)
        titles = [item["title"] for item in response.json()["results"]]
        self.assertNotIn("API 测试草稿", titles)

    def test_author_sees_own_draft(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.get(self.post_list_url)
        titles = [item["title"] for item in response.json()["results"]]
        self.assertIn("API 测试草稿", titles)

    def test_search_and_pagination_params(self):
        response = self.client.get(self.post_list_url, {"search": "API", "page_size": 1})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["count"], 1)

    def test_anonymous_cannot_create(self):
        response = self.client.post(
            self.post_list_url, {"title": "匿名创建", "content": LONG_CONTENT}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Post.objects.filter(title="匿名创建").exists())

    def test_authenticated_create(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.post(
            self.post_list_url,
            {
                "title": "通过 API 创建的文章",
                "content": LONG_CONTENT,
                "status": Post.Status.PUBLISHED,
                "category": self.category.slug,
                "tags": [self.tag.slug],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        new_post = Post.objects.get(title="通过 API 创建的文章")
        self.assertEqual(new_post.author, self.author)
        self.assertEqual(response.json()["slug"], new_post.slug)

    def test_token_authentication(self):
        token, _ = Token.objects.get_or_create(user=self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post(
            self.post_list_url,
            {"title": "Token 创建的文章", "content": LONG_CONTENT, "status": Post.Status.DRAFT},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(Post.objects.get(title="Token 创建的文章").author, self.author)

    def test_non_owner_cannot_update(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.patch(
            self.post_detail_url, {"title": "被别人改掉"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_owner_can_update(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.patch(
            self.post_detail_url, {"title": "作者自己改的标题"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "作者自己改的标题")

    def test_staff_can_delete_others_post(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.delete(self.post_detail_url)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_like_action(self):
        self.client.force_authenticate(user=self.other)
        url = reverse("api:post-like", args=[self.post.slug])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["liked"])
        self.assertEqual(response.json()["like_count"], 1)

        response = self.client.post(url)
        self.assertFalse(response.json()["liked"])

    def test_like_requires_auth(self):
        url = reverse("api:post-like", args=[self.post.slug])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 403)

    def test_comments_action(self):
        url = reverse("api:post-comments", args=[self.post.slug])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
        self.assertEqual(response.json()["results"][0]["body"], "API 测试评论")

    def test_invalid_publish_content_is_rejected(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.post(
            self.post_list_url,
            {"title": "内容太短", "content": "只有几个字", "status": Post.Status.PUBLISHED},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class CommentApiTests(ApiTestBase):
    def test_list_by_post_filter(self):
        other_post = Post.objects.create(
            title="另一篇文章", author=self.author, content=LONG_CONTENT, status=Post.Status.PUBLISHED
        )
        Comment.objects.create(post=other_post, author=self.other, body="另一条评论")
        response = self.client.get(reverse("api:comment-list"), {"post": self.post.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)

    def test_create_sets_author(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.post(
            reverse("api:comment-list"),
            {"post": self.post.pk, "body": "通过 API 发的评论"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        comment = Comment.objects.get(pk=response.json()["id"])
        self.assertEqual(comment.author, self.other)

    def test_comment_too_short_is_rejected(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.post(
            reverse("api:comment-list"), {"post": self.post.pk, "body": "嗯"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_comment_on_others_draft(self):
        """越权评论他人草稿应被 Serializer 拒绝。"""
        self.client.force_authenticate(user=self.other)
        response = self.client.post(
            reverse("api:comment-list"),
            {"post": self.draft.pk, "body": "越权评论草稿"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("post", response.json())

    def test_author_can_comment_on_own_draft(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.post(
            reverse("api:comment-list"),
            {"post": self.draft.pk, "body": "作者给自己的草稿留言"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())

    def test_draft_comments_hidden_from_anonymous(self):
        Comment.objects.create(post=self.draft, author=self.author, body="草稿下的评论")
        response = self.client.get(reverse("api:comment-list"), {"post": self.draft.pk})
        self.assertEqual(response.json()["count"], 0)

        self.client.force_authenticate(user=self.author)
        response = self.client.get(reverse("api:comment-list"), {"post": self.draft.pk})
        self.assertEqual(response.json()["count"], 1)


class MetaApiTests(ApiTestBase):
    def test_api_root(self):
        response = self.client.get(reverse("api:api-root"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("posts", data)

    def test_user_list_requires_staff(self):
        """用户列表含邮箱，匿名/普通用户不可访问；staff 可以。"""
        response = self.client.get(reverse("api:user-list"))
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(user=self.staff)
        response = self.client.get(reverse("api:user-list"))
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["count"], 3)
        self.assertIn("email", response.json()["results"][0])

    def test_me(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.get(reverse("api:user-me"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "api-author")

    def test_me_requires_auth(self):
        response = self.client.get(reverse("api:user-me"))
        self.assertEqual(response.status_code, 403)

    def test_obtain_token(self):
        response = self.client.post(
            reverse("api:token"), {"username": "api-author", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_categories_and_tags(self):
        response = self.client.get(reverse("api:category-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        response = self.client.get(reverse("api:tag-list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["name"], "API 标签")
