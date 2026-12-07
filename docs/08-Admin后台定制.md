# 第 08 章 · Admin 后台定制

> Admin 是 Django 白送的一套内容管理界面：十几行配置就能得到带搜索、筛选、批量操作的 CRUD 后台；本章把本项目三个 admin.py 用到的配置逐条拆开。

## 学习目标

- 说清 Admin 的加载过程：`django.contrib.admin`、`admin.py` 自动发现、`admin.site` 注册表。
- 熟练使用 `list_display`、`list_filter`、`search_fields`、`list_editable`、`date_hierarchy`、`list_select_related` 等列表页配置。
- 会用 `@admin.display` 自定义列、用 `@admin.action` 写批量操作，并知道它们的边界。
- 能用 `BaseUserAdmin` 扩展自定义 User，用 `StackedInline` 内联一对一的 `Profile`。
- 解释 `is_staff`、`is_superuser` 与模型权限的区别，并知道品牌化、二级定制与上线加固的方向。

## 核心概念

### Admin 是怎么“长出来”的

Admin 不是项目自己写的应用，而是 Django 内置的 `django.contrib.admin`。它做了三件事：

- 提供一套管理界面：模型列表（changelist）、编辑表单、删除确认、登录页、操作历史。
- 在应用启动时自动发现并导入每个 app 的 `admin.py`，把 `@admin.register` 装饰的模型登记到全局的 `admin.site` 注册表里。
- 检查当前用户的权限，决定他能看到哪些模型、能做哪些操作。

所以项目里不需要任何“启动后台”的代码：`config/urls.py` 的 `path("admin/", admin.site.urls)` 把后台挂到 `/admin/`，`config/settings/base.py` 的 `INSTALLED_APPS` 里放上 `django.contrib.admin`，后台就存在了。真正决定“后台长什么样”的，是 `core/admin.py`、`blog/admin.py`、`accounts/admin.py` 这三个文件。

### 注册模型：两种写法

最简单的注册只需要一行：

```python
from django.contrib import admin
from .models import Feedback

admin.site.register(Feedback)
```

但要定制，就得写 `ModelAdmin` 子类。项目统一用装饰器写法：

```python
@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("name", "rating_stars", "short_message", "is_handled", "created_at")
```

两种写法等价，装饰器只是把 `admin.site.register(Feedback, FeedbackAdmin)` 写在一起，可读性更好。一个模型只能在一个 AdminSite 上注册一次；如果重复注册，Django 会抛 `AlreadyRegistered`。

本项目共注册了九个模型：`core` 的 `Feedback`、`SignalLog`、`VisitLog`，`blog` 的 `Category`、`Tag`、`Post`、`Comment`，`accounts` 的 `User`、`Profile`。登录 `/admin/` 后可以看到它们按应用分组。

### 列表页：一眼看到最重要的信息

`list_display` 决定列表页显示哪些列。`blog/admin.py` 的 `PostAdmin` 把标题、分类、作者、状态、浏览量、点赞数、评论数、创建时间都放上去：

```python
list_display = (
    "title", "category", "author", "status",
    "views", "like_count", "comment_count", "created_at",
)
```

其中 `like_count`、`comment_count` 不是数据库字段，而是方法。要让它显示成友好的列名，用 `@admin.display`：

```python
@admin.display(description="点赞数")
def like_count(self, obj):
    return obj.likes.count()
```

`@admin.display` 还可以指定 `ordering`，让这一列支持点击排序。`core/admin.py` 的 `rating_stars` 就用了 `ordering="rating"`，页面上显示五星符号，但排序仍按数字字段：

```python
@admin.display(description="满意度", ordering="rating")
def rating_stars(self, obj):
    return format_html("{} {}", "★" * obj.rating, "☆" * (5 - obj.rating))
```

`format_html` 的作用是“安全地拼 HTML”：参数会被转义，返回值被标记为安全字符串。如果直接返回包含用户输入的字符串，Django 会把它当纯文本转义显示；而 `format_html` 既保留格式又避免 XSS。

> 注意：自定义列里如果每行都查一次数据库（例如 `obj.likes.count()`），列表页就会变成 N+1 查询。数据量小时无所谓，量大时应该重写 `get_queryset()` 用 `annotate` 一次性算好。这是 Admin 性能优化最常用的第一步。

### 筛选、搜索与日期钻取

`list_filter` 在右侧生成筛选面板。`PostAdmin` 的：

```python
list_filter = ("status", "category", "author", "created_at")
```

关系字段（外键）会自动列出所有选项，日期字段会自动生成“今天 / 过去 7 天 / 本月 / 今年”等快捷筛选，不需要自己写代码。

`search_fields` 打开顶部搜索框，`PostAdmin` 搜索标题、摘要、正文；`CommentAdmin` 还能跨关系搜索：

```python
search_fields = ("body", "author__username", "post__title")
```

搜索默认使用 `icontains`（不区分大小写的包含），也支持前缀语法：`^` 表示 startswith，`=` 表示精确匹配，`@` 表示全文搜索（需要数据库支持）。搜索字段越多，SQL 里的 `OR` 越多，数据量大时要注意索引。

`date_hierarchy = "created_at"` 在列表页顶部加一条按年/月/日的导航，审阅内容时非常方便。

### 列表页的交互与性能

`list_editable` 允许直接在列表页修改字段，`PostAdmin` 开放了 `status`，`CommentAdmin` 开放了 `active`。它有两个硬性要求：字段必须出现在 `list_display` 里，且不能同时出现在 `list_display_links` 里（默认第一列是链接列）。

`list_select_related` 让列表页用 JOIN 一次性取回外键，`PostAdmin` 指定了 `("author", "category")`；没有它，100 行列表会额外查 200 次作者和分类。

`list_per_page` 控制每页条数（默认 100），`show_full_result_count` 控制是否显示完整总数（大表时关闭可省一次 count 查询）。这两个配置在本项目里没写，用的是默认值，但值得知道。

### 编辑页布局：fieldsets 与 readonly_fields

`fieldsets` 把编辑页的字段分成几个带标题的区块，`blog/admin.py` 的 `PostAdmin` 把它分成“基本信息 / 展示内容 / 统计”三块：

```python
fieldsets = (
    ("基本信息", {"fields": ("title", "slug", "author", "category", "tags", "status")}),
    ("展示内容", {"fields": ("cover", "excerpt", "content")}),
    ("统计", {"fields": ("views", "created_at", "updated_at", "published_at")}),
)
```

每个区块的字典还支持 `classes`，例如 `{"classes": ["collapse"]}` 会默认折叠；`description` 可以在区块上方加说明。`fieldsets` 一旦写了，所有想显示的字段都必须列进去，漏掉就看不到。

`readonly_fields` 把字段设为只读文本。`PostAdmin` 把 `slug`、`views`、`created_at`、`updated_at`、`published_at` 设为只读：`slug` 是模型自动生成的（`editable=False`），其余是自动时间戳或统计值，不应该让人手改。注意 `readonly_fields` 只影响表单，不会阻止代码层修改。

`filter_horizontal = ("tags",)` 把多对多字段换成左右穿梭框，比默认的多选列表好用。默认的 `ModelMultipleChoiceField` 在选项多时会很难操作；选项特别多时，更现代的做法是 `autocomplete_fields = ("tags",)`，但它要求被引用模型的 Admin 配置了 `search_fields`。

`prepopulated_fields` 是后台的小甜点：`CategoryAdmin` 和 `TagAdmin` 用它让 slug 随名称自动填充。注意本项目的 `Post.slug` 是 `editable=False`，由模型的 `save()` 自动生成唯一值，所以 `PostAdmin` 没有配置 `prepopulated_fields`——这是有意区分：进入后台的 slug 只读，防止已有链接被改坏。

### 批量操作：actions

`actions` 声明一批可以勾选执行的操作，每个操作是一个签名固定为 `(self, request, queryset)` 的方法，用 `@admin.action(description=...)` 给按钮起名：

```python
actions = ("make_published", "make_draft")

@admin.action(description="批量发布选中的文章")
def make_published(self, request, queryset):
    updated = queryset.update(status=Post.Status.PUBLISHED)
    self.message_user(request, f"已发布 {updated} 篇文章。")
```

`queryset.update()` 只发一条 SQL，效率很高，但它绕过了模型的 `save()`：`Post.save()` 里“首次发布时补 `published_at`”的逻辑不会执行，也不会触发 `post_save` 信号。如果业务依赖发布时间或信号，批量操作里要自己补上字段，或改成循环保存。这是 Admin actions 最容易被忽略的副作用。

`CommentAdmin` 的 `approve` / `reject` 也是同样的模式，只是更新的是 `active` 字段。`self.message_user(request, ...)` 会把结果提示显示在页面上，依赖消息框架。

> 提示：需要“执行前再确认一次”的 action（例如批量删除）可以让方法返回一个渲染确认页的 `TemplateResponse`，用户提交后再真正执行。这是 Admin action 的进阶写法，本项目未使用，但生产项目里很常见。

### 自定义 User：BaseUserAdmin + StackedInline

`accounts/models.py` 用的是自定义用户 `User`，所以不能再沿用 Django 内置的 `UserAdmin` 注册，而要继承它：

```python
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("扩展资料", {"fields": ("nickname", "avatar", "bio", "birthday", "website")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("扩展资料", {"fields": ("nickname", "email")}),
    )
```

`BaseUserAdmin` 已经处理了最复杂的事情：密码哈希、`is_staff` / `is_superuser` 勾选框、权限与分组的多选、新建用户时的“两次输入密码”。我们只需要追加自定义字段，不要自己从 `ModelAdmin` 重写，否则密码会以明文写入数据库。

`ProfileInline` 继承 `StackedInline`，把一对一的 `Profile` 内联到用户编辑页：

```python
class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = "扩展资料"
    fk_name = "user"
```

`can_delete = False` 表示资料只能编辑不能删除；`fk_name` 显式指定关联字段，避免多关系时歧义。注册 `Profile` 的 `ProfileAdmin` 依然保留，这样也能从独立入口管理资料。

### 品牌化：改后台的“门面”

`core/apps.py` 的 `CoreConfig.ready()` 在应用启动后改后台标题：

```python
admin.site.site_header = "Django 学习实验室 · 管理后台"
admin.site.site_title = "Django 学习实验室"
admin.site.index_title = "内容管理"
```

这三个变量分别对应登录页大标题、浏览器标题后缀、后台首页标题。更彻底的定制是继承 `AdminSite`、配置 `default_site`，或覆盖 `templates/admin/base_site.html` 等模板；本项目用三行配置达到了“不像默认 Django”的效果，学习阶段足够了。

### 权限：staff、superuser 与模型权限

后台的权限分三层，很容易混淆：

- 能不能进后台：`AdminSite.has_permission()` 检查 `request.user.is_active and request.user.is_staff`，所以 `is_staff` 是后台的“门票”。
- 能不能看到某个模型：由该模型的 `ModelAdmin.has_*_permission()` 决定，默认实现检查 `user.has_perm("app.codename")`。
- 能不能做某件事：Django 为每个模型自动生成 add / change / delete / view 四类权限；`has_add_permission()`、`has_change_permission()`、`has_delete_permission()`、`has_view_permission()` 分别控制。

`is_superuser` 是“全部权限恒真”，`is_staff` 只是“能登录后台”。普通 staff 用户如果没有被分配任何模型权限，登录后只会看到“你没有权限查看或编辑任何内容”。本项目 `core/admin.py` 故意把 `SignalLog` 做成只读，就是重写了 `has_add_permission()` 和 `has_change_permission()` 返回 False：

```python
def has_add_permission(self, request):
    return False

def has_change_permission(self, request, obj=None):
    return False
```

`VisitLogAdmin` 也关闭了新增。只读日志型模型这样处理，能避免误操作，也减少后台表单的无效路径。

至于演示账号：先运行 `python manage.py seed_demo`，它会创建超级用户 `admin / admin123456`、助教 `teacher / learn123456`（有“内容编辑”分组权限但 `is_staff=False`，进不了后台）、普通用户 `student / learn123456`。用 admin 登录 `/admin/` 才能看到全部模型。

### Admin 二级定制思路

掌握基础配置后，常见进阶方向有：

- 重写 `ModelAdmin.get_queryset()`，用 `annotate` 一次性算出自定义列需要的统计值，消灭列表页 N+1。
- 用 `formfield_for_foreignkey()`、`formfield_for_manytomany()` 限制下拉选项（例如只让作者选择自己参与的分类）。
- 选项很多的关系字段改用 `autocomplete_fields`，配合 `search_fields` 获得远程搜索。
- 用 `get_readonly_fields()` 动态决定只读字段，例如“已发布的文章不允许再改作者”。
- 自定义 `AdminSite` 或多个 AdminSite，把运营后台和内部后台分开。
- 覆盖 `templates/admin/` 下的模板，改的是全局外观；覆盖 `admin/app/model/change_list.html` 只影响单个模型。
- 给 action 加确认页、给 changelist 加自定义按钮（`change_list_template` 配合 `get_urls()`）。

这些都不需要改 Django 源码，核心是“先找对应的钩子，再重写方法”。

### 生产环境的第一优先级

后台是网站里价值最高的入口之一，上线前至少做这几件事：

- 换掉 `/admin/` 这个固定路径：在 `config/urls.py` 里改成不易猜到的前缀（例如从环境变量读取），不要硬编码在公开仓库里。
- 限制来源：在 Nginx / 反向代理层做 IP 白名单、Basic Auth 或接入 SSO；对公网直接暴露 `/admin/` 是高风险行为。
- 强密码 + 最小权限：只有确实需要的人才给 `is_staff`；给权限按分组发放，不要随手勾成 superuser。
- 打开 HTTPS 与安全 Cookie：`config/settings/prod.py` 已经设置 `SESSION_COOKIE_SECURE`、`CSRF_COOKIE_SECURE`、HSTS 等。
- 运行 `python manage.py check --deploy`，按提示补 `SECRET_KEY`、`ALLOWED_HOSTS`、`DEBUG=False` 等。
- 上线后定期看后台操作日志（`/admin/` 的 LogEntry 历史），异常登录要及时发现。

## 源码位置与逐段解析

- `core/admin.py`：`FeedbackAdmin`（评分星级、列表内编辑、两个 action）、`SignalLogAdmin`（只读）、`VisitLogAdmin`（只读访问日志）。
- `blog/admin.py`：`CategoryAdmin`、`TagAdmin`、`PostAdmin`、`CommentAdmin`，本项目 Admin 配置最全的文件。
- `accounts/admin.py`：`ProfileInline` 与继承 `BaseUserAdmin` 的 `UserAdmin`，扩展自定义用户。
- `core/apps.py`：`ready()` 中设置后台品牌标题，同时负责导入信号模块。
- `core/tests.py`：`AdminSmokeTests` 验证匿名访问后台会跳登录页、超级用户登录后后台首页可打开、模型与品牌标题都已注册。
- `config/urls.py`：`path("admin/", admin.site.urls)` 是后台唯一入口。
- `core/models.py`：`Feedback`、`SignalLog`、`VisitLog` 三个被后台管理的模型。

`core/admin.py` 的 `FeedbackAdmin` 配置了 `list_display`、`list_filter`、`search_fields`、`list_editable`、`readonly_fields`、`date_hierarchy`、`ordering` 和两个 action，几乎覆盖了列表页的所有常用选项。它的 `rating_stars` 用 `format_html` 生成星级，`short_message` 截断长文本，两个 action 分别把选中反馈标记为已处理/未处理，并用 `message_user` 反馈影响行数。

`SignalLogAdmin` 与 `VisitLogAdmin` 演示“只读模型”：前者关闭新增和修改，后者只关闭新增。它们的 `readonly_fields` 把所有字段都设为只读，`ordering = ("-created_at",)` 让最新记录排在最前。注意只读不等于不可删除——`has_delete_permission()` 没有重写，默认仍按 delete 权限判断。

`blog/admin.py` 的 `CategoryAdmin` 与 `TagAdmin` 展示了 `prepopulated_fields`：输入名称时 slug 自动生成。`PostAdmin` 是最完整的例子：列表页八列、筛选、跨字段搜索、日期钻取、列表内改状态、`select_related` 防 N+1、tags 穿梭框、五个只读字段、fieldsets 三块、两个批量操作。`CommentAdmin` 则演示了跨关系搜索（`author__username`、`post__title`）、`short_body` 自定义列和审核/隐藏两个 action。

`accounts/admin.py` 的关键点是“不要重造轮子”：`BaseUserAdmin.fieldsets` 已经包含账号信息与权限分组，`BaseUserAdmin.add_fieldsets` 包含新建用户时的用户名和两次密码；我们只在后面追加“扩展资料”区块。`ProfileAdmin` 作为独立入口保留，`list_select_related = ("user",)` 避免列表页每行再查用户。

`core/apps.py` 的 `ready()` 是个容易被忽略的位置：它既能做信号注册，也能做后台品牌化。但它只应在启动时执行轻量操作，不要在这里查数据库或写文件。

## 动手练习

1. 运行 `python manage.py seed_demo`，用 `admin / admin123456` 登录 `/admin/`，依次打开文章、评论、反馈列表，体验搜索、筛选、日期钻取和列表内编辑。
2. 用 `teacher / learn123456` 尝试登录 `/admin/`，观察会发生什么；再在 Django shell 里检查 `teacher.has_perm("blog.add_post")`，理解“有权限”和“能进后台”是两件事。
3. 在 `/admin/blog/post/` 勾选一篇草稿执行“批量发布选中的文章”，然后到文章详情页看发布时间字段，验证 `queryset.update()` 绕过了 `save()` 的结论。
4. 给 `FeedbackAdmin` 增加一个显示“字数”的自定义列，并用 `@admin.display(description="字数")` 命名，观察列表页变化。
5. 想一个只读日志类模型，给它写 `has_add_permission()` 与 `has_change_permission()`，再用普通 staff 账号验证后台按钮是否消失。

## 自测题

1. Admin 的 `admin.py` 是如何被自动加载的？如果没有 `django.contrib.admin` 会怎样？
2. `list_display` 里的方法为什么通常要配 `@admin.display`？`ordering` 参数解决什么问题？
3. `list_editable` 有哪些使用限制？为什么不能把第一列设为可编辑？
4. `readonly_fields` 与 `has_change_permission()` 都能“禁止修改”，两者在效果和用途上有什么区别？
5. 自定义 User 时为什么不直接继承 `ModelAdmin`，而要用 `BaseUserAdmin`？
6. 解释 `is_staff` 与 `is_superuser` 的区别，以及普通 staff 用户为什么可能登录后台后看不到任何模型。
7. 批量操作里使用 `queryset.update()` 有什么性能优势，又可能漏掉哪些模型逻辑？
8. 上线前你会用什么命令检查部署配置？为什么必须修改 `/admin/` 路径并限制访问来源？
