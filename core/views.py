"""core 应用的视图：学习中心、文档中心、13 个实验室示例、错误页。

这里刻意混用「函数视图」和「类视图」，方便对照学习（详见 docs/02、docs/07）。

每个实验页面顶部都会说明对应的文档章节与源码位置，建议按下面的顺序阅读：
02 请求与响应 → 03 模板 → 05 ORM → 06 表单 → 07 类视图 → 10 中间件/信号
→ 11 上传 → 12 缓存/会话 → 13 分页 → 14 消息/国际化
"""

from __future__ import annotations

import json
import logging

import django
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.files.storage import FileSystemStorage
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone, translation
from django.views.decorators.cache import cache_page
from django.views.generic import TemplateView

from blog.models import Category, Comment, Post, Tag

from .curriculum import CHAPTERS, LABS
from .forms import FeedbackForm, UploadForm
from .markdown_utils import render_markdown
from .models import Feedback, SignalLog, VisitLog
from .signals import lab_ping

logger = logging.getLogger("django_learning")


# ===========================================================================
# 学习中心 / 文档中心
# ===========================================================================
def home(request):
    """首页：学习路线总览 + 数据统计 + 最新文章。"""
    latest_posts = (
        Post.objects.published()
        .select_related("author", "category")
        .prefetch_related("tags")[:3]
    )
    stats = [
        {"label": "学习章节", "value": len(CHAPTERS)},
        {"label": "实验室示例", "value": len(LABS)},
        {"label": "已发布文章", "value": Post.objects.published().count()},
        {"label": "累计评论", "value": Comment.objects.filter(active=True).count()},
    ]
    context = {
        "chapters": CHAPTERS,
        "labs": LABS[:6],
        "lab_total": len(LABS),
        "latest_posts": latest_posts,
        "stats": stats,
        "quickstart": [
            ("激活环境", "conda activate python-learn"),
            ("执行迁移", "python manage.py migrate"),
            ("生成演示数据", "python manage.py seed_demo"),
            ("启动服务", "python manage.py runserver"),
            ("跑测试", "python manage.py test"),
        ],
    }
    return render(request, "core/home.html", context)


def health(request):
    """健康检查接口：演示 JsonResponse 的典型用法（运维常用）。"""
    return JsonResponse(
        {
            "status": "ok",
            "service": settings.SITE_NAME,
            "django": django.get_version(),
            "debug": settings.DEBUG,
            "time": timezone.now().isoformat(),
        }
    )


def docs_index(request):
    """文档中心：列出全部章节。"""
    return render(request, "core/docs_index.html", {"chapters": CHAPTERS})


def docs_detail(request, doc_slug):
    """渲染 docs/ 下的一个 Markdown 章节。

    安全要点：
    - 只允许访问 CHAPTERS 白名单中的文件；
    - 仍然用 resolve() + relative_to() 二次校验，防止路径穿越。
    """
    chapter = next((item for item in CHAPTERS if item["slug"] == doc_slug), None)
    if chapter is None:
        raise Http404("章节不存在")

    docs_dir = (settings.BASE_DIR / "docs").resolve()
    doc_path = (docs_dir / chapter["file"]).resolve()
    try:
        doc_path.relative_to(docs_dir)
    except ValueError:
        raise Http404("非法路径") from None

    if not doc_path.is_file():
        return render(
            request,
            "core/docs_missing.html",
            {"chapter": chapter, "doc_path": f"docs/{chapter['file']}"},
            status=404,
        )

    content, toc = render_markdown(doc_path.read_text(encoding="utf-8"))
    index = CHAPTERS.index(chapter)
    context = {
        "chapters": CHAPTERS,
        "current": chapter,
        "content": content,
        "toc": toc,
        "prev_chapter": CHAPTERS[index - 1] if index > 0 else None,
        "next_chapter": CHAPTERS[index + 1] if index < len(CHAPTERS) - 1 else None,
    }
    return render(request, "core/docs_detail.html", context)


# ===========================================================================
# 实验室首页
# ===========================================================================
def lab_index(request):
    """实验室导航：所有可交互的示例页面。"""
    return render(
        request,
        "core/lab_index.html",
        {"labs": LABS, "experiment_count": len(LABS)},
    )


# ===========================================================================
# 实验 1：请求与响应对象（docs/02）
# ===========================================================================
def lab_request(request):
    """演示 HttpRequest 的常用属性与 JsonResponse。"""
    submitted = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        age_raw = request.POST.get("age", "").strip()
        errors: list[str] = []
        age = None
        if not name:
            errors.append("name 不能为空")
        if age_raw:
            try:
                age = int(age_raw)
            except ValueError:
                errors.append("age 必须是整数")
        else:
            errors.append("age 不能为空")
        submitted = {"name": name, "age": age, "errors": errors}

    meta_keys = [
        "REQUEST_METHOD",
        "PATH_INFO",
        "QUERY_STRING",
        "HTTP_HOST",
        "HTTP_USER_AGENT",
        "CONTENT_TYPE",
        "REMOTE_ADDR",
    ]
    context = {
        "method": request.method,
        "path": request.path,
        "full_path": request.get_full_path(),
        "is_ajax": request.headers.get("x-requested-with") == "XMLHttpRequest",
        "get_items": request.GET.lists(),
        "post_items": request.POST.lists(),
        "cookies": request.COOKIES,
        "meta_rows": {key: request.META.get(key, "（无）") for key in meta_keys},
        "submitted": submitted,
        "sample_json": {
            "code": 200,
            "message": "这是 JsonResponse 返回的示例数据",
            "items": [{"id": 1, "name": "Django"}, {"id": 2, "name": "DRF"}],
        },
    }
    return render(request, "lab/request.html", context)


# ===========================================================================
# 实验 2：模板进阶（docs/03）
# ===========================================================================
def lab_template(request):
    """模板语法演示：过滤器、标签、include、verbatim、自定义标签。"""
    context = {
        "now": timezone.localtime(),
        "number": 1234567,
        "price": 9876.5,
        "post": Post.objects.published().select_related("category").first(),
        "tags": Tag.objects.all()[:6],
        "fruits": ["苹果", "香蕉", "橙子"],
        "empty_list": [],
        "raw_html": "<strong>这段 HTML 会被转义</strong>",
        "safe_html": "<strong>这段 HTML 被 mark_safe 标记为安全</strong>",
        "long_text": "Django 的模板系统故意做得很轻量，它鼓励你把业务逻辑放在视图和模型里，"
        "模板只负责展示。这种设计让模板更容易被前端同学接手。",
    }
    return render(request, "lab/template.html", context)


# ===========================================================================
# 实验 3：ORM 查询实验室（docs/05）
# ===========================================================================
def _sql_of(queryset) -> str:
    """把 QuerySet 编译后的 SQL 取出来（只用于教学展示）。"""
    try:
        return str(queryset.query)
    except Exception:  # 聚合、切片等情况下可能取不到
        return "（该 QuerySet 无法直接编译出 SQL，例如聚合或切片之后）"


def _preview(rows, limit: int = 6) -> str:
    rows = [str(row) for row in list(rows)[:limit]]
    if not rows:
        return "（暂无数据，先执行 python manage.py seed_demo 生成演示数据）"
    return "\n".join(rows)


def lab_orm(request):
    """把「代码 → SQL → 结果」放在一起，理解 ORM 到底做了什么。"""
    demos = []

    published = Post.objects.published()
    demos.append(
        {
            "title": "1. 基础过滤 + 自定义 QuerySet",
            "code": 'Post.objects.published().order_by("-created_at")',
            "sql": _sql_of(published),
            "count": published.count(),
            "result": _preview(f"{p.created_at:%Y-%m-%d}  {p.title}" for p in published[:5]),
            "note": "published() 是自定义的 QuerySet 方法，见 blog/models.py。",
        }
    )

    joined = published.select_related("author", "category")
    demos.append(
        {
            "title": "2. 外键 JOIN：select_related",
            "code": 'Post.objects.published().select_related("author", "category")',
            "sql": _sql_of(joined),
            "count": joined.count(),
            "result": _preview(f"{p.title} / 作者={p.author.username} / 分类={p.category}" for p in joined[:5]),
            "note": "select_related 用 SQL JOIN 一次取回外键对象，避免 N+1 查询。",
        }
    )

    with_tags = published.prefetch_related("tags")
    demos.append(
        {
            "title": "3. 多对多：prefetch_related",
            "code": 'Post.objects.published().prefetch_related("tags")',
            "sql": '（prefetch_related 会额外执行 "SELECT ... WHERE post_id IN (...)" 查询）',
            "count": with_tags.count(),
            "result": _preview(
                f"{p.title} / 标签={', '.join(tag.name for tag in p.tags.all()) or '无'}"
                for p in with_tags[:5]
            ),
            "note": "多对多关系用 prefetch_related 分两次查询再在 Python 里拼装。",
        }
    )

    category_stats = Category.objects.annotate(
        post_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
    ).order_by("-post_count")
    demos.append(
        {
            "title": "4. 分组统计：annotate + Count(filter=...)",
            "code": (
                'Category.objects.annotate(\n'
                '    post_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))\n'
                ').order_by("-post_count")'
            ),
            "sql": _sql_of(category_stats),
            "count": category_stats.count(),
            "result": _preview(f"{item['name']}: {item['post_count']} 篇" for item in category_stats.values("name", "post_count")),
            "note": "filter= 参数用于条件聚合；主键分组是 annotate 的默认行为。",
        }
    )

    tag_stats = Tag.objects.annotate(post_count=Count("posts")).order_by("-post_count")
    demos.append(
        {
            "title": "5. 多对多反向查询 + 聚合",
            "code": 'Tag.objects.annotate(post_count=Count("posts")).order_by("-post_count")',
            "sql": _sql_of(tag_stats),
            "count": tag_stats.count(),
            "result": _preview(f"{item['name']}: {item['post_count']} 篇" for item in tag_stats.values("name", "post_count")),
            "note": "related_name='posts' 让 Tag 可以反向访问所有关联文章。",
        }
    )

    keyword = Q(title__icontains="django") | Q(content__icontains="orm")
    search = published.filter(keyword)
    demos.append(
        {
            "title": "6. 组合条件：Q 对象（OR / NOT）",
            "code": 'Post.objects.published().filter(Q(title__icontains="django") | Q(content__icontains="orm"))',
            "sql": _sql_of(search),
            "count": search.count(),
            "result": _preview(p.title for p in search[:5]),
            "note": "Q 对象之间可以用 |（或）、&（与）、~（非）组合。",
        }
    )

    aggregate = Comment.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(active=True)),
    )
    demos.append(
        {
            "title": "7. 聚合：aggregate（返回单个字典）",
            "code": (
                'Comment.objects.aggregate(\n'
                '    total=Count("id"),\n'
                '    active=Count("id", filter=Q(active=True)),\n'
                ')'
            ),
            "sql": "（aggregate 会生成包含聚合函数的单行查询）",
            "count": 1,
            "result": json.dumps(aggregate, ensure_ascii=False, default=str),
            "note": "aggregate 作用于整个 QuerySet，返回 dict；annotate 是逐行附加字段。",
        }
    )

    grouped = published.values("category__name").annotate(n=Count("id")).order_by("-n")
    demos.append(
        {
            "title": "8. values / values_list：直接拿字典",
            "code": 'Post.objects.published().values("category__name").annotate(n=Count("id"))',
            "sql": _sql_of(grouped),
            "count": grouped.count(),
            "result": _preview(f"{row['category__name'] or '未分类'}: {row['n']} 篇" for row in grouped),
            "note": "只需要部分字段时用 values()，比取完整对象更省内存。",
        }
    )

    sliced = published[:3]
    demos.append(
        {
            "title": "9. 切片与 exists：只关心是否存在/前几条",
            "code": 'Post.objects.published()[:3]  # 等价于 SQL 的 LIMIT 3\nPost.objects.published().filter(title__icontains="django").exists()',
            "sql": _sql_of(sliced),
            "count": len(list(sliced)),
            "result": f"前 3 条：{', '.join(p.title for p in sliced)}",
            "note": "切片后的 QuerySet 不能再链式调用 filter()；exists() 比 count() 更适合判空。",
        }
    )

    demos.append(
        {
            "title": "10. F 表达式与事务（示例代码，未真的修改数据）",
            "code": (
                "from django.db import transaction\n"
                "from django.db.models import F\n\n"
                "with transaction.atomic():\n"
                '    Post.objects.filter(pk=1).update(views=F("views") + 1)\n'
                "    # F() 让自增在数据库端原子完成，避免并发覆盖\n"
            ),
            "sql": "（示例代码不会执行；see views.lab_orm 的实现与 docs/05）",
            "count": 0,
            "result": "提示：F() 表达式适合计数、库存扣减等并发场景。",
            "note": "把数据变更包进 transaction.atomic()，要么全部成功，要么全部回滚。",
        }
    )

    raw_rows = list(Post.objects.raw("SELECT * FROM blog_post ORDER BY views DESC LIMIT 3"))
    demos.append(
        {
            "title": "11. 原生 SQL：raw()",
            "code": 'Post.objects.raw("SELECT * FROM blog_post ORDER BY views DESC LIMIT 3")',
            "sql": "SELECT * FROM blog_post ORDER BY views DESC LIMIT 3",
            "count": len(raw_rows),
            "result": _preview(f"{p.title}（views={p.views}）" for p in raw_rows),
            "note": "复杂报表可以退化到原生 SQL，但仍然可以用 .raw() 拿到模型对象。",
        }
    )

    return render(
        request,
        "lab/orm.html",
        {"demos": demos, "post_count": published.count()},
    )


# ===========================================================================
# 实验 4：表单与 ModelForm（docs/06）
# ===========================================================================
def lab_form(request):
    """ModelForm 的校验、错误渲染与 PRG（Post/Redirect/Get）模式。"""
    if request.method == "POST":
        form = FeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save()
            messages.success(
                request,
                f"反馈已保存（id={feedback.pk}）！表单成功后立即重定向，这就是 PRG 模式。",
            )
            return redirect("core:lab_form")
        messages.error(request, "表单校验没有通过，请看下方红色提示。")
    else:
        form = FeedbackForm()

    recent = Feedback.objects.all()[:5]
    return render(
        request,
        "lab/form.html",
        {"form": form, "recent": recent, "is_bound": form.is_bound},
    )


# ===========================================================================
# 实验 5：类视图生命周期（docs/07）
# ===========================================================================
class LabCBVDemo(TemplateView):
    """在关键方法里埋点，把 CBV 的调用顺序展示出来。"""

    template_name = "lab/cbv.html"

    def dispatch(self, request, *args, **kwargs):
        self.lifecycle: list[str] = [f"dispatch()：收到 {request.method} 请求，做权限/方法分发的第一站"]
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        self.lifecycle.append("get()：处理 GET 请求，准备 context")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        self.lifecycle.append("get_context_data()：组装模板上下文")
        self.lifecycle.append("TemplateResponse 渲染模板并返回响应")
        context.update(
            {
                "lifecycle": self.lifecycle,
                "mro": [cls.__name__ for cls in type(self).__mro__],
                "view_class": f"{type(self).__module__}.{type(self).__name__}",
                "template_name": self.template_name,
            }
        )
        return context


# ===========================================================================
# 实验 6：缓存（docs/12）
# ===========================================================================
def lab_cache(request):
    """低层缓存 API：计数器与整页缓存。"""
    counter_key = "lab:cache:counter"
    counter = cache.get(counter_key, 0) + 1
    timeout = settings.CACHES["default"].get("TIMEOUT", 300)
    cache.set(counter_key, counter, timeout=timeout)

    backend = settings.CACHES["default"]["BACKEND"]
    context = {
        "counter": counter,
        "counter_key": counter_key,
        "backend": backend,
        "location": settings.CACHES["default"].get("LOCATION", ""),
        "timeout": timeout,
        "rendered_at": timezone.localtime().strftime("%H:%M:%S.%f")[:-3],
        "cache_page_seconds": 15,
    }
    return render(request, "lab/cache.html", context)


@cache_page(15)
def lab_cache_page(request):
    """整页缓存：15 秒内重复访问会直接返回缓存，不执行本函数体。"""
    logger.info("lab_cache_page 真正执行了视图函数（说明缓存未命中）")
    return render(
        request,
        "lab/cache_page.html",
        {
            "rendered_at": timezone.localtime().strftime("%H:%M:%S.%f")[:-3],
            "cache_seconds": 15,
        },
    )


# ===========================================================================
# 实验 7：Session 与 Cookie（docs/12）
# ===========================================================================
def lab_session(request):
    """session 读写、session_key、cookie 的写入与删除。"""
    if request.method == "POST":
        action = request.POST.get("action", "")

        if action == "increment":
            request.session["demo_visits"] = request.session.get("demo_visits", 0) + 1
            messages.success(request, "session['demo_visits'] 已 +1")
        elif action == "set":
            value = request.POST.get("value", "").strip() or "Django 学习实验室"
            request.session["demo_value"] = value
            messages.success(request, f"session['demo_value'] = {value!r}")
        elif action == "delete":
            request.session.pop("demo_value", None)
            messages.info(request, "已从 session 中删除 demo_value")
        elif action == "clear":
            request.session.flush()
            messages.warning(request, "session 已清空（flush 会同时换一个新的 session_key）")
        elif action == "cookie_set":
            response = redirect("core:lab_session")
            response.set_cookie(
                "lab_demo_cookie",
                timezone.localtime().strftime("%H:%M:%S"),
                max_age=3600,
                httponly=True,
                samesite="Lax",
            )
            messages.success(request, "已写入 Cookie：lab_demo_cookie（HttpOnly，1 小时有效）")
            return response
        elif action == "cookie_delete":
            response = redirect("core:lab_session")
            response.delete_cookie("lab_demo_cookie")
            messages.info(request, "已删除 Cookie：lab_demo_cookie")
            return response

        return redirect("core:lab_session")

    context = {
        "session_key": request.session.session_key,
        "session_items": dict(request.session.items()),
        "session_age": settings.SESSION_COOKIE_AGE,
        "session_engine": settings.SESSION_ENGINE,
        "cookie_value": request.COOKIES.get("lab_demo_cookie", "（不存在）"),
        "all_cookies": request.COOKIES,
    }
    return render(request, "lab/session.html", context)


# ===========================================================================
# 实验 8：文件上传（docs/11）
# ===========================================================================
@login_required
def lab_upload(request):
    """表单上传文件到 MEDIA_ROOT/uploads/，并校验大小与扩展名。

    登录后才能上传：真实项目里上传接口必须做身份校验，否则任何人都能往
    服务器磁盘写文件（本实验从第 11 章开始就演示这条底线）。
    """
    upload_root = settings.MEDIA_ROOT / "uploads"
    storage = FileSystemStorage(
        location=upload_root,
        base_url=f"/{settings.MEDIA_URL.strip('/')}/uploads/",
    )

    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded = form.cleaned_data["file"]
            safe_name = f"{timezone.localtime():%Y%m%d%H%M%S}_{uploaded.name}"
            saved_name = storage.save(safe_name, uploaded)
            messages.success(
                request,
                f"上传成功：{saved_name}（{uploaded.size / 1024:.1f} KB）",
            )
            return redirect("core:lab_upload")
    else:
        form = UploadForm()

    files = []
    if upload_root.exists():
        for path in sorted(upload_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:12]:
            if path.is_file():
                files.append(
                    {
                        "name": path.name,
                        "url": storage.url(path.name),
                        "size_kb": round(path.stat().st_size / 1024, 1),
                    }
                )

    return render(
        request,
        "lab/upload.html",
        {"form": form, "files": files, "upload_dir": str(upload_root)},
    )


# ===========================================================================
# 实验 9：分页（docs/13）
# ===========================================================================
def lab_pagination(request):
    """Paginator 的完整用法：get_page 会自动处理非法页码。"""
    queryset = Post.objects.published().select_related("author", "category")
    paginator = Paginator(queryset, 5)  # 每页 5 条
    page_obj = paginator.get_page(request.GET.get("page"))
    context = {
        "page_obj": page_obj,
        "paginator": paginator,
        "total": paginator.count,
        "per_page": 5,
    }
    return render(request, "lab/pagination.html", context)


# ===========================================================================
# 实验 10：信号（docs/10）
# ===========================================================================
def lab_signals(request):
    """触发内置信号（Feedback post_save）与自定义信号（lab_ping）。"""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "feedback":
            form = FeedbackForm(request.POST)
            if form.is_valid():
                form.save()  # 保存后会触发 core/signals.py 里的 post_save 接收器
                messages.success(request, "Feedback 已保存，post_save 信号已自动写入信号日志。")
                return redirect("core:lab_signals")
            messages.error(request, "表单校验失败，信号没有触发。")
            return render(
                request,
                "lab/signals.html",
                {
                    "form": form,
                    "logs": SignalLog.objects.all()[:12],
                    "received_count": SignalLog.objects.count(),
                },
            )
        if action == "ping":
            message = request.POST.get("message", "").strip() or "来自信号实验室的问候 👋"
            # send() 会依次调用所有 @receiver(lab_ping) 注册的接收器
            responses = lab_ping.send(sender=__name__, message=message)
            messages.success(
                request,
                f"lab_ping 已发送，收到 {len(responses)} 个接收器的响应。",
            )
            return redirect("core:lab_signals")

    return render(
        request,
        "lab/signals.html",
        {
            "form": FeedbackForm(),
            "logs": SignalLog.objects.all()[:12],
            "received_count": SignalLog.objects.count(),
        },
    )


# ===========================================================================
# 实验 11：消息框架（docs/14）
# ===========================================================================
MESSAGE_LEVELS = {
    "debug": messages.DEBUG,
    "info": messages.INFO,
    "success": messages.SUCCESS,
    "warning": messages.WARNING,
    "error": messages.ERROR,
}


def lab_messages(request):
    """添加一条指定级别的消息，然后重定向（PRG，刷新不会重复提交）。"""
    if request.method == "POST":
        level = request.POST.get("level", "info")
        text = request.POST.get("text", "").strip() or f"这是一条 {level} 级别消息"
        messages.add_message(request, MESSAGE_LEVELS.get(level, messages.INFO), text)
        return redirect("core:lab_messages")

    return render(request, "lab/messages.html", {"levels": list(MESSAGE_LEVELS)})


# ===========================================================================
# 实验 12：国际化（docs/14）
# ===========================================================================
def lab_i18n(request):
    """语言切换与内置翻译演示（自定义文案的翻译需要 makemessages/compilemessages）。"""
    current_language = translation.get_language()
    gettext = translation.gettext
    samples = [
        ("Password", gettext("Password")),
        ("Search", gettext("Search")),
        ("Log in", gettext("Log in")),
        ("Welcome", gettext("Welcome")),
        ("This field is required.", gettext("This field is required.")),
    ]
    context = {
        "current_language": current_language,
        "available_languages": settings.LANGUAGES,
        "samples": samples,
        "local_now": timezone.localtime(),
        "timezone": settings.TIME_ZONE,
        "use_tz": settings.USE_TZ,
    }
    return render(request, "lab/i18n.html", context)


# ===========================================================================
# 实验 13：中间件（docs/10）
# ===========================================================================
def lab_middleware(request):
    """展示中间件写入的日志列表、中间件顺序与最近的 /lab/ 访问记录。"""
    context = {
        "mw_log": getattr(request, "demo_mw_log", []),
        "middleware_list": settings.MIDDLEWARE,
        "visits": VisitLog.objects.all()[:10],
        "visit_count": VisitLog.objects.count(),
        "response_headers": {
            "X-Response-Time-Ms": "由 RequestTimingMiddleware 添加，可在浏览器开发者工具 → 网络 → 响应头中查看",
            "X-Demo-Middleware": "RequestTimingMiddleware",
        },
    }
    return render(request, "lab/middleware.html", context)


# ===========================================================================
# 自定义错误页处理器（DEBUG=False 时生效）
# ===========================================================================
def bad_request(request, exception=None):
    return render(request, "400.html", status=400)


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)
