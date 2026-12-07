# 第 16 章 · DRF 开发 REST API

> 把博客的数据与操作暴露成一套规范的 JSON 接口，让前端、移动端、第三方都能安全地读写。

## 学习目标

- 理解 REST 的资源设计与 URL 规范，知道本项目的 `/api/v1/` 为什么这样排列。
- 掌握 Serializer/ModelSerializer，理解"只读嵌套序列化器"与"可写序列化器"为什么要拆开。
- 会使用 `SlugRelatedField`、`SerializerMethodField`、`validate_<field>` 与跨字段 `validate()`。
- 理解 `ModelViewSet` 与 `DefaultRouter` 如何自动生成增删改查路由，以及 `basename` 的命名规则。
- 掌握 DRF 的认证（Session/Token）、权限（`IsAuthenticatedOrReadOnly` 与自定义 `IsAuthorOrReadOnly`）、分页、节流、过滤搜索排序。
- 会写自定义 `@action`，会读 Browsable API，能用 PowerShell/curl 调通接口。
- 知道上线前要补哪些东西：CORS、接口文档、版本化、限流与错误响应规范。

## 核心概念

### 16.1 REST 与资源设计

REST 的核心思想是：把系统里的东西抽象成"资源"，用 URL 表示资源，用 HTTP 方法表示操作。对本项目来说，博客系统的主要资源是文章（posts）、分类（categories）、标签（tags）、评论（comments）、用户（users）。于是 URL 天然长这样：

```text
GET    /api/v1/posts/            文章列表
POST   /api/v1/posts/            新建文章
GET    /api/v1/posts/{slug}/     文章详情
PATCH  /api/v1/posts/{slug}/     局部更新
DELETE /api/v1/posts/{slug}/     删除
GET    /api/v1/posts/{slug}/comments/  文章下的评论
POST   /api/v1/posts/{slug}/like/      点赞/取消点赞
```

几个约定值得记住：URL 用名词复数、不用动词；层级表达从属关系（评论属于文章）；用 HTTP 方法表达动作语义；版本号放在 URL 前缀（`/api/v1/`），这样将来升级到 v2 时老客户端不受影响。

> 提示：本项目用 URL 前缀表达版本，因此在 `REST_FRAMEWORK` 配置里没有启用 DRF 的 `DEFAULT_VERSIONING_CLASS`。两种方案都可行，关键是团队里只能有一套约定。

### 16.2 安装与配置

DRF 不是 Django 自带的，`requirements.txt` 里锁定了 `djangorestframework==3.18.3`。启用需要两步：

1. 在 `INSTALLED_APPS` 加 `"rest_framework"`。
2. 如果要用 Token 认证，再加 `"rest_framework.authtoken"`，并执行一次 `python manage.py migrate`（它会创建 `authtoken_token` 表）。

本项目的 `api` 应用本身没有任何模型（`api/admin.py` 只有一行注释说明），它只是 blog/accounts 模型之上的"接口层"。这种分层让 REST 接口和页面视图各自演进：页面可以换模板，API 可以换序列化器，互不影响。

`config/settings/base.py` 的 `REST_FRAMEWORK` 是整个 API 的全局配置，建议逐条对照理解：

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    ...
}
```

剩下几项分别负责：`DEFAULT_PERMISSION_CLASSES` 默认权限（登录可写、匿名只读）、`DEFAULT_PAGINATION_CLASS` 分页器、`PAGE_SIZE` 默认每页 10 条、`DEFAULT_THROTTLE_CLASSES` 与 `DEFAULT_THROTTLE_RATES` 限流、`DEFAULT_RENDERER_CLASSES` 同时输出 JSON 与可浏览页面、`DATETIME_FORMAT` 统一时间格式。

### 16.3 Serializer：模型与 JSON 的双向翻译器

Serializer 是 DRF 的核心抽象，它负责两件事：把模型对象"序列化"成 JSON（输出），以及把 JSON "反序列化"并校验后保存成模型（输入）。

`ModelSerializer` 能根据模型自动推断字段类型、必填性、`max_length` 等规则，省去大量重复代码。本项目的 `api/serializers.py` 把序列化器分成三类：

- 只读输出：`AuthorSerializer`、`UserSerializer`、`CategorySerializer`、`TagSerializer`、`PostListSerializer`、`PostDetailSerializer`。
- 可写输入：`PostWriteSerializer`。
- 混合：`CommentSerializer`（`post` 可写、`author` 只读）。

### 16.4 为什么只读嵌套序列化器与可写序列化器要拆开

先看 `PostListSerializer` 的字段：

```python
class PostListSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    like_count = serializers.IntegerField(source="likes.count", read_only=True)
    comment_count = serializers.IntegerField(source="comments.count", read_only=True)
```

列表接口希望输出"作者对象、分类对象、标签数组、点赞数、评论数"这类丰富的展示数据，但创建文章时，客户端不可能提交一个嵌套的 author 对象。这就是为什么要拆：

- 读接口用嵌套只读序列化器，字段丰富、对前端友好。
- 写接口用扁平的可写序列化器，只接受可编辑字段，并且能对输入做校验。

`PostDetailSerializer` 通过继承 `PostListSerializer` 并扩展 `Meta.fields` 加上 `content` 与 `updated_at`，避免了复制粘贴。它的 `Meta` 写成 `class Meta(PostListSerializer.Meta)`，这是 Django/DRF 里复写父类内部类的标准写法。

这种拆分还有一个安全收益：`PostWriteSerializer` 中 `author` 是 `AuthorSerializer(read_only=True)`，`slug` 在 `read_only_fields` 里，客户端无法伪造作者或 URL 别名。真正决定作者的是视图的 `perform_create()`：

```python
def perform_create(self, serializer):
    serializer.save(author=self.request.user)
```

**永远不要相信客户端传来的作者/权限字段**，这是接口安全的第一原则。

### 16.5 SlugRelatedField：用 slug 而不是 id 关联

客户端创建文章时，分类和标签怎么传？传 id 能用，但 id 对人不友好、也不稳定。`SlugRelatedField` 允许用某个唯一字段（这里是 slug）来代表关联对象：

```python
category = serializers.SlugRelatedField(
    slug_field="slug",
    queryset=Category.objects.all(),
    required=False,
    allow_null=True,
)
tags = serializers.SlugRelatedField(
    slug_field="slug",
    queryset=Tag.objects.all(),
    many=True,
    required=False,
)
```

于是创建文章的请求体可以写成 `{"category": "django-基础", "tags": ["django", "教程"]}`。注意必须提供 `queryset`，否则 DRF 无法把 slug 解析成对象，也无法生成可浏览页面里的下拉选项。

### 16.6 字段级校验与跨字段校验

`PostWriteSerializer` 演示了 DRF 校验的两层结构：

```python
def validate_title(self, value):
    if len(value.strip()) < 3:
        raise serializers.ValidationError("标题至少 3 个字。")
    return value.strip()

def validate(self, attrs):
    status_value = attrs.get("status", getattr(self.instance, "status", None))
    content = attrs.get("content", getattr(self.instance, "content", ""))
    if status_value == Post.Status.PUBLISHED and len(content.strip()) < 50:
        raise serializers.ValidationError({"content": "发布状态的文章正文至少 50 个字符。"})
    return attrs
```

`validate_<field>` 处理单字段规则，`validate()` 处理需要多个字段一起判断的规则（这里判断"状态是已发布"与"正文长度"两个字段）。注意 `validate()` 里用 `getattr(self.instance, ...)` 兜底：`PATCH` 局部更新时，请求里可能只有 `status` 没有 `content`，必须回退到数据库里的当前值，否则跨字段校验会误判。

错误会被 DRF 组装成 400 响应，字段级错误的形式是 `{"content": ["发布状态的文章正文至少 50 个字符。"]}`；非字段错误放在 `non_field_errors` 里。前端按字段名取错误即可，不需要自己解析错误字符串。

### 16.7 ModelViewSet：一个类提供六个动作

`viewsets.ModelViewSet` 把六个标准动作打包在一起：

- `list`：`GET /posts/`
- `create`：`POST /posts/`
- `retrieve`：`GET /posts/{slug}/`
- `update`：`PUT /posts/{slug}/`
- `partial_update`：`PATCH /posts/{slug}/`
- `destroy`：`DELETE /posts/{slug}/`

`api/views.py` 的 `PostViewSet` 在此基础上做了四件事：

1. `lookup_field = "slug"`：详情 URL 用 slug 而不是主键，和博客页面保持一致。
2. `get_queryset()`：按身份过滤数据（匿名只看已发布；普通用户看已发布 + 自己的草稿；staff 看全部），并做 `select_related("author", "category")`、`prefetch_related("tags")` 避免 N+1，再处理 `search/category/tag/ordering` 查询参数。
3. `get_serializer_class()`：按 `self.action` 选序列化器——写操作用 `PostWriteSerializer`，列表用 `PostListSerializer`，其余用 `PostDetailSerializer`。
4. 重写 `create()`：保存成功后返回完整的详情数据（比默认返回的写入字段更全），状态码 201。

`ReadOnlyModelViewSet` 更简单：只有 `list` 与 `retrieve`。本项目的分类、标签、用户都用它——这些资源由后台管理，接口只负责读。

### 16.8 Router 与 basename：路由是自动生成的

手写六个 `path()` 太啰嗦，`DefaultRouter` 会根据 ViewSet 自动生成 URL 和路由名：

```python
router = DefaultRouter()
router.register("posts", PostViewSet, basename="post")
urlpatterns = [path("v1/", include(router.urls))]
```

`basename` 决定反向解析的名字：`post-list`、`post-detail`、`post-like`。所以 `reverse("api:post-detail", args=[slug])` 能拿到 `/api/v1/posts/{slug}/`。如果 ViewSet 有 `queryset` 属性，`basename` 可以省略；本项目因为覆盖了 `get_queryset()`，显式写 basename 更稳妥。

`DefaultRouter` 还会自动提供 API 根页面 `/api/v1/`，列出所有注册的资源，这就是 `templates/base.html` 顶部导航里"API"链接指向的 `api:api-root`。

### 16.9 认证：Session 与 Token

本项目同时启用两种认证，各有适用场景：

- `SessionAuthentication`：浏览器里登录后可以直接访问 API，适合调试和前端同域部署。它的 CSRF 防护与普通页面一致。
- `TokenAuthentication`：给第三方客户端、移动端、脚本用。客户端先 `POST /api/v1/auth/token/` 提交用户名密码，拿到 token，之后每个请求带请求头 `Authorization: Token <token>`。

Token 接口是 DRF 自带的 `obtain_auth_token`，在 `api/urls.py` 里这样挂载：

```python
from rest_framework.authtoken.views import obtain_auth_token
path("v1/auth/token/", obtain_auth_token, name="token"),
```

除了接口获取，也可以用命令行生成：`python manage.py drf_create_token student`（加 `-r` 会重置旧 token）。注意 Token 是长期有效的，泄露就等于泄露账号；生产环境要考虑过期、轮换，或者改用 JWT/OAuth2。

> 注意：`SessionAuthentication` 没登录时返回的是 403 而不是 401，因为浏览器场景下"没登录"不等于"需要 HTTP Basic 认证"。用 Token 时如果 token 无效，则返回 401。写客户端时不要用 401 判断所有未授权场景，具体看响应体和认证方式。

### 16.10 权限：请求级与对象级

DRF 的权限分两层，这是新手最容易混淆的地方：

- `has_permission(self, request, view)`：请求进来越野之前判断，拿不到具体对象。适合"匿名只能读，登录才能写"这类规则。
- `has_object_permission(self, request, view, obj)`：`get_object()` 之后再判断，能拿到对象。适合"只有作者能改自己的文章"。

本项目的 `api/permissions.py` 中 `IsAuthorOrReadOnly` 只实现了 `has_object_permission`：

```python
def has_object_permission(self, request, view, obj):
    if request.method in permissions.SAFE_METHODS:
        return True
    owner = getattr(obj, "author", None)
    ...
    return owner == request.user or request.user.is_staff
```

`SAFE_METHODS` 是 `("GET", "HEAD", "OPTIONS")`，即读操作永远放行。写操作则要求"当前用户是对象作者或 staff"。`PostViewSet` 的 `permission_classes` 同时挂了 `IsAuthenticatedOrReadOnly` 与 `IsAuthorOrReadOnly`：前者保证匿名用户不能 POST，后者保证登录用户不能改别人的对象。

而 `IsStaffOrReadOnly` 实现的是 `has_permission`，用于"整个视图的写操作只有 staff 能做"的场景。什么时候实现哪个方法，取决于你的规则需不需要具体对象。

### 16.11 分页、节流、过滤、搜索、排序

分页由 `api/pagination.py` 的 `StandardPagination` 统一控制：

```python
class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50
```

默认每页 10 条，客户端可以用 `?page=2&page_size=20` 调整，但不能超过 50——`max_page_size` 是防止有人一次请求 10 万条把数据库拖垮。分页响应结构是 `{"count": 12, "next": "...", "previous": null, "results": [...]}`。

节流（throttling）在 `REST_FRAMEWORK` 里全局配置：匿名 `120/min`、登录用户 `600/min`。计数存在缓存里，本项目的缓存在生产环境要换 Redis（见第 17 章），否则多进程下每个 worker 各算各的。`api/tests.py` 的 `setUp()` 里 `cache.clear()` 就是为了避免节流计数在用例之间串味。

过滤、搜索、排序没有引入 `django-filter`，而是手写查询参数 + `Q()` 对象，既保持零额外依赖，又顺便复习 ORM：

```python
if search:
    queryset = queryset.search(search)      # 自定义 QuerySet 方法，内部用 Q 做 OR
if category:
    queryset = queryset.filter(category__slug=category)
if tag:
    queryset = queryset.filter(tags__slug=tag)
if ordering == "popular":
    queryset = queryset.order_by("-views", "-created_at")
else:
    queryset = queryset.order_by("-created_at")
```

真实项目里，如果过滤条件很多、需要声明式文档，可以上 `django-filter`；如果只是几个固定参数，手写更轻。

### 16.12 自定义 action：like 与 comments

`@action` 装饰器能把"非标准 CRUD"的接口挂到 ViewSet 上。本项目的点赞接口：

```python
@action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
def like(self, request, slug=None):
    post = self.get_object()
    if post.likes.filter(pk=request.user.pk).exists():
        post.likes.remove(request.user)
        liked = False
    else:
        post.likes.add(request.user)
        liked = True
    return Response({"liked": liked, "like_count": post.likes.count()})
```

生成的 URL 是 `POST /api/v1/posts/{slug}/like/`，反向解析名是 `api:post-like`。`detail=True` 表示作用于单个对象（URL 带 slug），`False` 表示作用于集合（如 `users/me/`）。`methods` 限定只接受 POST；`permission_classes` 覆盖默认权限，要求必须登录。

`comments` action 则演示了在自定义接口里复用分页器：`self.paginate_queryset(queryset)` 拿到当前页，再 `self.get_paginated_response(data)` 组装带 `count/next/previous` 的响应。这样自定义 action 的分页格式和标准列表接口保持一致。

> 注意：评论接口做了两层可见性保护。`CommentSerializer.validate_post()` 只允许评论已发布文章或自己的草稿；`CommentViewSet.get_queryset()` 会把他人草稿下的评论过滤掉，避免通过 `post_title` 泄露未发布内容。`users/me/` 是 `detail=False` 的典型例子：URL 是 `/api/v1/users/me/`，返回当前登录用户的信息，比让客户端自己拼接用户 id 更安全；而 `users/` 列表含邮箱字段，因此 `UserViewSet` 要求 staff 权限。

### 16.13 Browsable API：浏览器里的接口调试器

用浏览器直接打开 `/api/v1/posts/`，你会看到一个可交互的 HTML 页面：可以切换 GET/POST/PUT/DELETE、填写表单、查看返回的 JSON、看到每个字段的说明。这是 DRF 的 `BrowsableAPIRenderer` 提供的"Browsable API"，非常适合：

- 调试接口，不用装 Postman。
- 给前端同学看接口结构（字段名、类型、示例）。
- 在页面上直接登录（Session 认证）后测试需要登录的写接口。

生产环境是否保留它取决于团队：它能暴露接口结构，但也会给攻击者提供地图。很多团队在生产只保留 JSONRenderer，把 Browsable API 留到测试环境。

### 16.14 用 PowerShell 或 curl 调用接口

Windows PowerShell 里 `curl` 是 `Invoke-WebRequest` 的别名，行为与 Linux curl 不同；想用真正的 curl 要写 `curl.exe`。先启动开发服务器 `python manage.py runserver`，然后：

```powershell
# 匿名读列表（分页、搜索、排序）
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/posts/?page_size=2&ordering=popular" -Method Get

# 获取 Token
$body = '{"username": "student", "password": "learn123456"}'
$token = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/token/" -Method Post -ContentType "application/json" -Body $body
$token.token

# 带 Token 创建文章
$headers = @{ Authorization = "Token $($token.token)" }
$post = '{"title": "从 API 创建的文章", "content": "这是一篇通过 REST API 创建的文章。正文长度需要超过五十个字符才能成功发布，因此这里多写几句话来满足校验规则；同时这段示例也顺便演示了序列化器的字段校验行为，方便你复制后直接测试。", "status": "published"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/posts/" -Method Post -Headers $headers -ContentType "application/json" -Body $post
```

```bash
# 等价的 curl.exe 写法
curl.exe "http://127.0.0.1:8000/api/v1/posts/?page_size=2"
curl.exe -X POST "http://127.0.0.1:8000/api/v1/auth/token/" -H "Content-Type: application/json" -d "{\"username\":\"student\",\"password\":\"learn123456\"}"
curl.exe -X POST "http://127.0.0.1:8000/api/v1/posts/" -H "Authorization: Token <token>" -H "Content-Type: application/json" -d "{\"title\":\"API 文章\",\"content\":\"这是一篇通过 curl 创建的草稿文章，正文超过二十个字即可保存为草稿。\",\"status\":\"draft\"}"
```

常见状态码要能一眼看懂：200 查询成功、201 创建成功、204 删除成功、400 参数校验失败、401 认证失败（Token 无效）、403 已认证但无权限或未登录、404 对象不存在、429 触发限流。

### 16.15 生产环境还要补什么

本项目是一个教学用的 API 雏形，真正上线前至少还要考虑这些：

- CORS：前后端分离时浏览器跨域需要 `django-cors-headers`，并且要精确配置允许的来源。
- 接口文档：DRF 自带的 Browsable API 不是正式文档，推荐 `drf-spectacular`（OpenAPI 3）或 `drf-yasg`，生成可导入 Postman/Swagger 的文档。
- 版本化：URL 前缀（本项目）或 DRF 的 `Accept` 头版本化，二选一；升级接口时保留旧版本一段时间。
- 限流与配额：`DEFAULT_THROTTLE_RATES` 是兜底，登录接口、发帖、评论这类"写操作"应该有更严格的独立限流。
- 错误响应规范：统一错误结构（如 `{"code": ..., "message": ..., "errors": ...}`），前端才能稳定处理。
- 性能：序列化器里用 `source="likes.count"` 这种写法，列表每行都会查一次数据库，数据量一大就是 N+1（第 18 章会动手优化）。

## 源码位置与逐段解析

- `api/serializers.py`：八类序列化器的完整定义，重点看 `PostListSerializer`/`PostDetailSerializer` 的继承、`PostWriteSerializer` 的校验、`SlugRelatedField` 的用法、`CommentSerializer` 的只读作者与 `validate_post()`。
- `api/views.py`：`PostViewSet` 的查询集过滤与排序、`get_serializer_class` 的分派、`create` 的重写、`like`/`comments` 两个 action；三个 `ReadOnlyModelViewSet` 与 `users/me/`。
- `api/urls.py`：`DefaultRouter` 注册五个资源、`basename` 命名、`/v1/auth/token/` 与 `/v1/` 的挂载方式，以及文件头部完整的 URL 清单。
- `api/permissions.py`：`IsAuthorOrReadOnly` 的 `has_object_permission` 与 `IsStaffOrReadOnly` 的 `has_permission`，对比两种权限方法的使用场景。
- `api/pagination.py`：`StandardPagination` 的三个参数（`page_size`、`page_size_query_param`、`max_page_size`）。
- `api/tests.py`：认证、权限、分页、过滤、action 的真实断言，是接口行为的"合同"。
- `config/settings/base.py`：`REST_FRAMEWORK` 全局配置，认证类、权限类、分页类、节流类、渲染器、时间格式都在这里。
- `templates/base.html`：导航里的 API 链接指向 `api:api-root`，说明 Browsable API 是站点的一部分。

## 动手练习

1. 用 `Invoke-RestMethod` 或 `curl.exe` 调通文章列表、Token 获取、带 Token 创建草稿三个请求，并记录每个响应状态码。
2. 在 Browsable API 里用 Session 登录后，尝试修改别人的文章，观察 403 响应体，再改成自己的文章对比成功响应。
3. 给 `PostWriteSerializer` 加一条校验：标题里不能包含"测试"两个字，然后用 API 创建一篇标题带"测试"的文章验证 400。
4. 给 `PostViewSet` 加一个 `@action(detail=False)` 的 `latest` 接口，返回最近 5 篇文章的列表，并在 `api/urls.py` 确认路由名是 `api:post-latest`。
5. 把 `StandardPagination.page_size` 改成 5，观察列表接口的 `next` 链接与 `page_size` 参数是否仍然生效。
6. 用 `self.client.credentials(HTTP_AUTHORIZATION="Token 错误值")` 写一个测试，确认返回 401，而不是 403。

## 自测题

1. 为什么 URL 里用名词复数而不是动词？`/api/v1/posts/` 与 `/api/v1/getPosts/` 的本质区别是什么？
2. 为什么读接口用嵌套的只读序列化器，而写接口用扁平的可写序列化器？用一个具体字段说明两者不能混用。
3. `SlugRelatedField` 的 `queryset` 参数为什么是必须的？
4. `validate_title` 与 `validate` 分别处理什么校验？为什么 `validate` 里要读 `self.instance`？
5. `ModelViewSet` 提供哪六个动作？`lookup_field = "slug"` 会改变哪些 URL？
6. Router 的 `basename` 决定什么？`api:post-like` 这样的路由名是怎么拼出来的？
7. SessionAuthentication 与 TokenAuthentication 分别适合什么客户端？各自未认证时返回什么状态码？
8. `has_permission` 与 `has_object_permission` 分别在什么时机被调用？分别适合写什么规则？
9. `max_page_size` 解决什么问题？去掉它会发生什么？
10. 为什么 `@action` 的 `detail=True` 与 `detail=False` 生成的 URL 不一样？`users/me/` 属于哪种？
11. 上线前除了写代码，接口还需要补哪几类工程化工作？
