# 第 02 章 · URL 与视图

> 本章解决两个问题：浏览器里输入的地址怎样被翻译成一次 Python 函数调用，以及视图怎样读取请求、返回响应；顺便说清 POST 为什么会被 CSRF 拦成 403。

## 学习目标

- 完整描述「浏览器 → URLconf → 视图 → 响应」这条请求链路。
- 读懂 `config/urls.py` 与各应用 `urls.py` 的 include + app_name 结构，会用 `reverse` 与 `{% url %}` 反向解析。
- 区分 `path` 的四种路径转换器，知道本项目文章 URL 为什么必须用 `str`。
- 熟练使用 `HttpRequest` 的常用属性，并选择正确的响应类。
- 解释 CSRF 中间件为什么让缺少 token 的 POST 返回 403，并能定位修复。

## 核心概念

### 一次请求的完整链路

Django 是标准的请求—响应框架。一个请求进来后，会依次经过部署服务器（WSGI/ASGI）、中间件、URLconf、视图，视图返回响应后再按相反方向穿出中间件，最后交给浏览器：

```text
浏览器 GET /blog/post/hello-world/
  → WSGI/ASGI 服务器
  → 中间件（请求方向，从上往下）
  → ROOT_URLCONF = config.urls → include 进入 blog/urls.py
  → 匹配 path("post/<str:slug>/", PostDetailView.as_view())
  → 视图执行业务逻辑，返回 TemplateResponse
  → 中间件（响应方向，从下往上）
  → 浏览器收到 HTML
```

这条链路里每一环都可能出问题：URL 写错就是 404，视图抛异常是 500，缺权限是 403，缺少 CSRF token 的 POST 也是 403。排错时要先判断「请求到底有没有走到视图」，再判断「视图里发生了什么」。

### URLconf 匹配流程与 include

Django 配置里 `ROOT_URLCONF = "config.urls"` 指定根路由表。`config/urls.py` 的 `urlpatterns` 是一个从上到下尝试匹配的列表，匹配到第一条就停止。

`include("blog.urls")` 的作用是「切掉前缀，把剩下的路径交给子应用处理」。所以 `config/urls.py` 里的 `path("blog/", include("blog.urls"))` 加 `blog/urls.py` 里的 `path("post/<str:slug>/", ...)`，实际对外地址是 `/blog/post/hello-world/`。

> 提示：应用内的 `path` 不要再写 `blog/` 前缀，否则会变成 `/blog/blog/...`。这是新手配路由的高频错误。

路径末尾的斜杠有实际含义。Django 的 `CommonMiddleware` 默认开启 `APPEND_SLASH`，当带斜杠的规则存在、访问时却少了斜杠，会先返回 301 重定向到带斜杠版本。访问 `/lab/request` 会跳到 `/lab/request/`；但访问一个根本不存在的路径，就不会有这种帮助，直接 404。

每个应用 `urls.py` 顶部的 `app_name` 建立命名空间。`core/urls.py` 写 `app_name = "core"`，`config/urls.py` 用 `include("core.urls")` 挂载，Django 就会给这组 URL 加上 `core` 命名空间。命名空间让不同应用可以起相同的 URL 名字，例如 `blog` 和 `api` 都有自己的列表路由，靠 `blog:post_list` 与 `api:post-list` 区分。

### path 与路径转换器

`path(route, view, kwargs=None, name=None)` 的 `route` 不写开头的斜杠。尖括号是路径转换器，负责把 URL 中的一段文本转换成 Python 值，再作为关键字参数传给视图。四种常用转换器：

- `str`：默认转换器，匹配除斜杠以外的任意非空字符串。
- `int`：匹配非负整数（包括 0），传给视图的是 `int` 类型。
- `slug`：匹配 ASCII 字母、数字、连字符和下划线，注意不含中文、空格和点。
- `uuid`：匹配标准 UUID 格式，传给视图的是 `uuid.UUID` 对象。

本项目里 `core/urls.py` 用 `<slug:doc_slug>` 接收文档 slug，`blog/urls.py` 用 `<str:slug>` 接收文章别名，`accounts/urls.py` 的密码重置用内置的 `<uidb64>/<token>`。目前没有用到 `int` 和 `uuid`，可以自己写一条 `path("demo/<int:number>/", view)` 体会类型转换。

`blog/urls.py` 选择 `str` 而不是 `slug` 是有原因的：`Post.slug` 定义了 `allow_unicode=True`，中文标题会生成中文 slug，例如 `/blog/post/学习django的第一天/`；而 `slug` 转换器只认 ASCII，用它匹配中文 slug 会直接 404。这是「按数据特征选转换器」的典型例子。

### 命名空间、reverse 与 {% url %}

硬编码 URL 是维护灾难：路由一改，所有模板和视图都要改。Django 的解法是给每条路由起 `name`，再用名字反向解析出真实路径。

在视图或模型里用 `reverse`：

```python
reverse("core:lab_form")                              # -> /lab/form/
reverse("blog:post_detail", kwargs={"slug": "hello-world"})  # -> /blog/post/hello-world/
```

在模板里用 `{% url %}`：

```django
<a href="{% url 'blog:post_list' %}?category={{ post.category.slug }}">{{ post.category.name }}</a>
<a href="{% url 'blog:post_detail' post.slug %}">{{ post.title }}</a>
```

两种写法都遵循「命名空间:名字」格式。位置参数按 URL 规则顺序传入，关键字参数按转换器名字传入，两者不要混用。

类视图的类属性用 `reverse_lazy`，例如 `success_url = reverse_lazy("blog:post_list")`。原因是类定义在模块导入时执行，此时 URLconf 可能还没加载完成；`reverse_lazy` 返回一个惰性对象，等到真正需要时才解析。

如果名字写错或参数不对，会抛 `NoReverseMatch`。看到这个异常，先检查 `app_name` 有没有写、名字是否拼错、参数名是否和路由里的转换器名一致。

> 提示：本项目里登录跳转也用了反向解析，`config/settings/base.py` 的 `LOGIN_URL = "/accounts/login/"` 是硬编码，但模板里用的是 `{% url 'accounts:login' %}?next=...`，后者更稳。

### HttpRequest 常用属性

视图函数的第一个参数永远叫 `request`，它封装了本次请求的所有信息。最常用的属性：

- `request.method`：字符串，一定是大写的 `"GET"`、`"POST"` 等，不要拿小写比较。
- `request.path`：只有路径，不带查询字符串，例如 `/lab/request/`。
- `request.get_full_path()`：路径加查询字符串，例如 `/lab/request/?from=lab&tag=demo`。
- `request.GET`：查询参数字典，类型是 `QueryDict`。`get("key")` 取单值，`getlist("key")` 取多值，`lists()` 返回键值对列表。
- `request.POST`：表单提交的数据，同样是 `QueryDict`，常用于非文件表单。
- `request.FILES`：上传的文件，见第 06 章。
- `request.headers`：请求头，大小写不敏感，例如 `request.headers.get("x-requested-with")`。
- `request.COOKIES`：浏览器带来的 Cookie 字典，值都是字符串。
- `request.META`：原始请求信息字典，键名是 `HTTP_USER_AGENT`、`REMOTE_ADDR`、`PATH_INFO` 这种形式。
- `request.user`：当前用户，由 `AuthenticationMiddleware` 注入；未登录时是 `AnonymousUser`。
- `request.session`：会话对象，由 `SessionMiddleware` 注入。
- `request.resolver_match`：当前匹配到的 URL 信息，含 `namespace`、`url_name`，自定义标签 `nav_active` 就靠它做导航高亮。

`QueryDict` 有一个坑：用 `request.GET["name"]` 访问不存在的键会抛 `MultiValueDictKeyError`，业务代码统一用 `.get("name", "")` 更安全。`/lab/request/` 视图里所有取值都用了 `.get`，并用 `.lists()` 把参数原样展示出来。

### HttpResponse、JsonResponse、redirect、render

视图必须返回一个 `HttpResponse` 或其子类。本项目常用的四种写法：

- `render(request, "模板路径", context)`：渲染模板并返回，最常用；源码里 `core/views.py` 的 `home`、`lab_form` 都返回它。
- `JsonResponse({...})`：把字典序列化成 JSON，`/health/` 和点赞接口用它；默认 `safe=True`，只接受字典。
- `redirect("core:lab_form")`：返回 302 重定向，参数可以是 URL 名字、视图名或绝对路径；PRG 模式的基础。
- `HttpResponse("纯文本")`：直接返回文本，本项目主要用作概念对照，实际页面都走模板。

`render` 的上下文是普通字典，模板里用 `{{ 变量名 }}` 读取。`redirect` 不带永久参数时是 302，带 `permanent=True` 是 301；表单提交成功后跳转用 302，避免浏览器缓存重定向结果。

状态码是响应的另一部分：200 成功、301/302 重定向、403 无权限、404 不存在、500 服务器错误。`config/urls.py` 末尾把 `handler400`、`handler403`、`handler404`、`handler500` 指向 `core/views.py` 里的四个函数，但它们只在 `DEBUG = False` 时生效；开发模式页面出错会看到 Django 的详细调试页。

### 函数视图与装饰器

函数视图就是一个接收 `request`、返回响应的 Python 函数，例如 `/health/` 的实现只有几行。需要横切逻辑（登录检查、请求方法限制、缓存）时，用装饰器包一层：

```python
@login_required
@require_POST
def comment_create(request, slug):
    ...
```

装饰器从下往上包裹：先加 `require_POST`，再加 `login_required`，所以未登录用户发 GET 时会先被登录检查拦下并重定向到登录页，而不是收到 405。顺序换了行为就变了，这是理解装饰器的关键。

本项目的装饰器例子：`blog/views.py` 的 `comment_create`、`post_like` 用 `@login_required` 加 `@require_POST`；`accounts/views.py` 的 `staff_only` 用 `@login_required` 加显式抛出的 `PermissionDenied` 实现 403；`core/views.py` 的 `lab_cache_page` 用 `@cache_page(15)` 做整页缓存。

### CSRF 为什么会让 POST 返回 403

CSRF（跨站请求伪造）的攻击场景是：你登录了本站，浏览器里有登录 Cookie；这时访问了一个恶意网站，它偷偷向本站提交表单，浏览器会自动带上 Cookie，服务器就分不清这是不是你本人的操作。

Django 的防御是 `CsrfViewMiddleware`：GET/HEAD/OPTIONS/TRACE 这类安全方法放行；POST/PUT/DELETE 必须同时满足两个条件——请求里带一个只有本站页面才知道的 token，且它与 Cookie 里的 token 匹配。模板里的 `{% csrf_token %}` 会生成隐藏输入框，Django 同时下发 `csrftoken` Cookie。AJAX 提交时要把 token 放进 `X-CSRFToken` 请求头。

所以 POST 返回 403 的常见原因有：

- 模板 `<form>` 里忘写 `{% csrf_token %}`，这是最常见的一种。
- 前端用 JavaScript 提交，却没带 `X-CSRFToken` 请求头。
- 用测试客户端模拟 POST 但没开 `enforce_csrf_checks`，测试里反而是默认豁免的。
- 清空了 Cookie 或换了站点域名，导致 token 对不上。
- 生产环境开了 `CSRF_COOKIE_SECURE` 却用 HTTP 访问，Cookie 根本不会发送。

本项目 `templates/lab/request.html` 的表单、`templates/base.html` 的退出表单、评论表单都加了 `{% csrf_token %}`。第 06 章还会从表单角度再讲一次，这里先建立「POST 必须有 token」的条件反射。

## 源码位置与逐段解析

- `config/urls.py`：项目总路由，7 个挂载点加错误页处理器。
- `core/urls.py`：学习中心、文档中心、实验室共 18 条路由，命名空间是 `core`。
- `blog/urls.py`：9 条博客路由，命名空间是 `blog`，文章用 `<str:slug>`。
- `accounts/urls.py`：注册登录、个人中心、权限、密码修改与找回。
- `core/views.py`：`health` 返回 JSON，`lab_request` 演示请求对象。
- `blog/models.py`：`get_absolute_url` 用 `reverse` 生成文章详情地址。
- `accounts/views.py`：`staff_only` 演示 `@login_required` 与 403 的配合。

`config/urls.py` 的挂载结构一目了然，注意每个应用都只出现一次：

```python
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("blog/", include("blog.urls")),
    path("api/", include("api.urls")),
    path("i18n/", include("django.conf.urls.i18n")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

逐点说明：`core` 用空前缀挂载，所以 `core/urls.py` 里的 `path("", ...)` 就是首页、`path("docs/", ...)` 就是 `/docs/`；`include` 既可以是模块路径，也可以是 `(模块路径, app_name)` 元组；`static()` 只负责开发模式下媒体文件访问，生产环境要交给 Nginx。

`core/urls.py` 同时声明了命名空间和 18 条具体路由：

```python
app_name = "core"
urlpatterns = [
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
    path("docs/<slug:doc_slug>/", views.docs_detail, name="docs_detail"),
    path("lab/request/", views.lab_request, name="lab_request"),
    path("lab/orm/", views.lab_orm, name="lab_orm"),
]
```

逐点说明：`name` 是反向解析的钥匙，全局唯一性由 `app_name` 保证；`docs/<slug:doc_slug>/` 的转换器名 `doc_slug` 必须和视图签名 `def docs_detail(request, doc_slug)` 完全一致；实验室路由都写在 `path("lab/...")` 下，所以入口自然形成 `/lab/` 前缀下的分组。

`blog/urls.py` 展示了「同一个模型、不同动作」的路由命名习惯：

```python
app_name = "blog"
urlpatterns = [
    path("", PostListView.as_view(), name="post_list"),
    path("post/<str:slug>/", PostDetailView.as_view(), name="post_detail"),
    path("post/<str:slug>/edit/", PostUpdateView.as_view(), name="post_edit"),
    path("post/<str:slug>/comment/", comment_create, name="comment_create"),
]
```

逐点说明：所有路径都以斜杠结尾，和浏览器访问习惯一致；同一段 `<str:slug>` 在详情、编辑、评论、点赞里重复出现，反向解析时都传 `slug` 参数；`as_view()` 把类视图包装成可调用的函数，这是第 07 章的主题。

`/health/` 是最小的视图，适合观察响应如何构造：

```python
def health(request):
    return JsonResponse({
        "status": "ok",
        "service": settings.SITE_NAME,
        "django": django.get_version(),
        "debug": settings.DEBUG,
        "time": timezone.now().isoformat(),
    })
```

逐点说明：函数只接收 `request`，说明它不依赖路径参数；`JsonResponse` 自动设置 `Content-Type: application/json`，浏览器直接显示 JSON；把 `DEBUG` 放进响应只是教学演示，真实生产接口不要泄露调试状态。

`/lab/request/` 的视图把请求对象拆开给人看，是本章的实验核心：

```python
context = {
    "method": request.method,
    "path": request.path,
    "full_path": request.get_full_path(),
    "get_items": request.GET.lists(),
    "post_items": request.POST.lists(),
    "cookies": request.COOKIES,
    "meta_rows": {key: request.META.get(key, "（无）") for key in meta_keys},
}
return render(request, "lab/request.html", context)
```

逐点说明：`request.GET.lists()` 会把 `?tag=a&tag=b` 这种重复参数完整体现出来；`request.META.get(..., "（无）")` 给每个键兜底，避免模板里出现空值；`POST` 分支在视图开头解析表单并做简单校验，所以同一个 URL 同时演示 GET 和 POST 两种行为。

`Post.get_absolute_url` 是「模型负责自己的 URL」的范例：

```python
def get_absolute_url(self):
    return reverse("blog:post_detail", kwargs={"slug": self.slug})
```

逐点说明：模板里写 `{{ post.get_absolute_url }}` 或 `href="{% url 'blog:post_detail' post.slug %}"` 都可以；把 URL 规则集中到模型后，路由改名只需要改一处；`reverse` 在视图、模型、测试里都能用，模板里则推荐 `{% url %}`。

`accounts/views.py` 的 `staff_only` 演示了「已登录但无权限」的 403 语义：

```python
@login_required
def staff_only(request):
    if not request.user.is_staff:
        raise PermissionDenied("只有 staff 可以访问这个页面。")
    return render(request, "accounts/staff_only.html")
```

逐点说明：`@login_required` 处理「未登录」，跳转到登录页并带上 `next`；已登录但不是 staff 时显式抛 `PermissionDenied`，Django 会把它转成 403 响应；这里没有用 `@user_passes_test`，因为它在判断失败时总是重定向到登录页，要拿到 403 语义反而需要额外配置或显式抛异常；`PermissionDenied` 从 `django.core.exceptions` 导入。

## 动手练习

1. 打开 `/lab/request/?from=lab&tag=demo&lang=zh`，观察「GET 查询参数」面板列出三组参数；再点击「清空参数」，对比 `request.GET` 为空时的显示。只读 `core/views.py` 的 `lab_request` 对照。
2. 在 `/lab/request/` 的 POST 表单里分别提交：正常值、`name` 留空、`age` 填 `abc`，记录服务端返回的错误文案；然后用浏览器开发者工具查看「请求头与 Cookie」面板，找到 `csrfmiddlewaretoken` 隐藏字段和 `csrftoken` Cookie。
3. 在开发者工具里手动删除表单里的 `csrfmiddlewaretoken` 输入框再提交，预期得到 403 页面，页面会提示 CSRF 校验失败；刷新页面恢复。这个实验能让你永久记住 token 的作用。
4. 在项目根目录执行 `python manage.py shell -c "from django.urls import reverse, resolve; print(reverse('core:lab_orm')); m = resolve('/lab/orm/'); print(m.url_name, m.namespace)"`，预期输出 `/lab/orm/` 和 `lab_orm core`；再执行 `reverse('blog:post_detail', kwargs={'slug': 'hello'})`，预期 `/blog/post/hello/`。
5. 浏览器访问 `/lab/request`（不带末尾斜杠），观察地址栏自动变成 `/lab/request/`，在开发者工具里确认状态码是 301；再访问 `/lab/not-exist/`，观察自定义 404 页面（需要 `DEBUG=False`，开发模式下看到的是调试页，可先跳过）。

## 自测题

1. 从浏览器输入 `/blog/post/hello/` 到看到页面，中间经过哪些主要环节？URLconf 在哪一步生效？
2. `include()` 对路径做了什么？为什么应用内的路由不能再写一遍 `blog/` 前缀？
3. `str`、`int`、`slug`、`uuid` 四种转换器分别匹配什么？本项目文章 slug 为什么必须用 `str`？
4. `app_name` 和 `name` 各起什么作用？`reverse("blog:post_detail", kwargs={"slug": "x"})` 里的命名空间和参数分别对应哪里？为什么类视图的 `success_url` 常用 `reverse_lazy` 而不是 `reverse`？
5. `request.path` 和 `request.get_full_path()` 有什么区别？`request.GET` 和 `request.POST` 的差别是什么？
6. 表单 POST 返回 403 的常见原因有哪些？`{% csrf_token %}` 和 `csrftoken` Cookie 分别在哪一步起作用？
7. `render`、`JsonResponse`、`redirect` 三种返回方式分别适合什么场景？`redirect` 默认的状态码是多少？
8. `@login_required` 和 `@require_POST` 的上下顺序会改变什么行为？以 `comment_create` 为例说明。
