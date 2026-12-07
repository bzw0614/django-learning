"""blog 视图：类视图（CBV）的完整实战（详见 docs/07）。

覆盖了五个通用类视图：
- ListView    文章列表（分页 + 搜索 + 分类/标签筛选 + 排序）
- DetailView  文章详情（浏览量自增、评论、点赞状态、相关推荐）
- CreateView  新建文章（LoginRequiredMixin + form_valid 设置作者）
- UpdateView  编辑文章（UserPassesTestMixin 做对象级权限）
- DeleteView  删除文章（危险操作二次确认）

另外两个函数视图演示「小而专」的场景：
- comment_create：只接受 POST 的评论提交；
- post_like：AJAX 点赞，返回 JsonResponse。
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CommentForm, PostForm
from .models import Category, Comment, Post, Tag


# ===========================================================================
# 列表页：分页 + 搜索 + 分类/标签筛选 + 排序
# ===========================================================================
class PostListView(ListView):
    model = Post
    template_name = "blog/list.html"
    context_object_name = "posts"
    paginate_by = 6

    def get_queryset(self):
        # select_related / prefetch_related 一次取回关联对象，避免列表页 N+1 查询
        queryset = (
            Post.objects.published()
            .select_related("author", "category")
            .prefetch_related("tags")
        )

        search = self.request.GET.get("search", "").strip()
        category = self.request.GET.get("category", "").strip()
        tag = self.request.GET.get("tag", "").strip()
        ordering = self.request.GET.get("ordering", "newest")

        if search:
            queryset = queryset.search(search)
        if category:
            queryset = queryset.filter(category__slug=category)
        if tag:
            queryset = queryset.filter(tags__slug=tag)

        if ordering == "popular":
            queryset = queryset.order_by("-views", "-created_at")
        else:
            queryset = queryset.order_by("-created_at")
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "search": self.request.GET.get("search", "").strip(),
                "current_category": self.request.GET.get("category", "").strip(),
                "current_tag": self.request.GET.get("tag", "").strip(),
                "ordering": self.request.GET.get("ordering", "newest"),
                "total_count": self.object_list.count(),
                "categories": Category.objects.annotate(
                    post_count=Count(
                        "posts", filter=Q(posts__status=Post.Status.PUBLISHED)
                    )
                ).order_by("-post_count"),
                "tags": Tag.objects.annotate(
                    post_count=Count(
                        "posts", filter=Q(posts__status=Post.Status.PUBLISHED)
                    )
                ).order_by("-post_count")[:12],
            }
        )
        return context


# ===========================================================================
# 详情页：浏览量、评论、点赞、相关文章
# ===========================================================================
class PostDetailView(DetailView):
    model = Post
    template_name = "blog/detail.html"
    context_object_name = "post"

    def get_queryset(self):
        # visible_to() 统一决定「谁能看到哪些文章」：匿名只看已发布，
        # 作者看自己的草稿，staff 可以预览所有草稿（修复编辑后跳回 404 的问题）。
        return (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .visible_to(self.request.user)
        )

    def get_object(self, queryset=None):
        post = super().get_object(queryset)
        # 用 F 表达式在数据库层面自增，避免并发时 count 覆盖
        Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
        post.refresh_from_db(fields=["views"])
        return post

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        post = self.object
        user = self.request.user

        comments = post.comments.filter(active=True).select_related("author")
        if post.category_id:
            related = (
                Post.objects.published()
                .filter(category_id=post.category_id)
                .exclude(pk=post.pk)
                .select_related("author", "category")[:3]
            )
        else:
            related = Post.objects.published().exclude(pk=post.pk).select_related("author", "category")[:3]

        context.update(
            {
                "comment_form": CommentForm(),
                "comments": comments,
                "comment_count": comments.count(),
                "related_posts": related,
                "like_count": post.likes.count(),
                "is_liked": post.is_liked_by(user),
                "can_edit": bool(
                    user.is_authenticated
                    and (user == post.author or user.is_staff)
                ),
            }
        )
        return context


# ===========================================================================
# 新建 / 编辑 / 删除：CBV 的权限控制
# ===========================================================================
class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    template_name = "blog/post_form.html"
    extra_context = {"page_title": "写文章", "submit_label": "保存文章"}

    def form_valid(self, form):
        form.instance.author = self.request.user  # 作者只能是自己
        messages.success(self.request, "文章已保存。")
        return super().form_valid(form)


class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = "blog/post_form.html"
    extra_context = {"page_title": "编辑文章", "submit_label": "保存修改"}

    def test_func(self):
        """对象级权限：作者本人或 staff 才能改。"""
        post = self.get_object()
        return self.request.user == post.author or self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "修改已保存。")
        return super().form_valid(form)


class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    template_name = "blog/post_confirm_delete.html"
    context_object_name = "post"
    success_url = reverse_lazy("blog:post_list")

    def test_func(self):
        post = self.get_object()
        return self.request.user == post.author or self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "文章已删除。")
        return super().form_valid(form)


class MyPostsView(LoginRequiredMixin, ListView):
    """我的文章：包含草稿，按更新时间倒序。"""

    model = Post
    template_name = "blog/my_posts.html"
    context_object_name = "posts"
    paginate_by = 10

    def get_queryset(self):
        return (
            Post.objects.filter(author=self.request.user)
            .select_related("category")
            .order_by("-updated_at")
        )


# ===========================================================================
# 函数视图：评论与点赞
# ===========================================================================
@login_required
@require_POST
def comment_create(request, slug):
    """只接受 POST 的评论提交；校验失败时用 messages 提示并重定向回文章。

    用 visible_to() 取文章：匿名/他人不能对草稿评论，也拿不到草稿详情。
    """
    post = get_object_or_404(Post.objects.visible_to(request.user), slug=slug)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        parent_id = request.POST.get("parent")
        if parent_id:
            # 简单校验：父评论必须属于同一篇文章
            comment.parent = post.comments.filter(pk=parent_id).first()
        comment.save()
        messages.success(request, "评论已发布。")
    else:
        messages.error(request, "评论提交失败：" + "；".join(form.errors.get("body", ["请检查内容"])))
    return redirect(f"{post.get_absolute_url()}#comments")


@login_required
@require_POST
def post_like(request, slug):
    """点赞/取消点赞：AJAX 返回 JSON，普通表单提交则重定向回文章。

    同样通过 visible_to() 限制：只能给「自己看得到的文章」点赞。
    """
    post = get_object_or_404(Post.objects.visible_to(request.user), slug=slug)
    if post.likes.filter(pk=request.user.pk).exists():
        post.likes.remove(request.user)
        liked = False
    else:
        post.likes.add(request.user)
        liked = True

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(
            {"liked": liked, "like_count": post.likes.count(), "post": post.title}
        )

    messages.success(request, "已点赞。" if liked else "已取消点赞。")
    return redirect(post.get_absolute_url())
