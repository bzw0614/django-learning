# 第 05 章 · ORM 查询与模型关系

> 本章解决：QuerySet 什么时候真正查数据库、怎样写出高效查询、三种模型关系怎么选，以及 N+1 查询如何定位和消除。

## 学习目标

- 解释 QuerySet 的惰性与链式调用，知道哪些操作会触发 SQL。
- 熟练使用 CRUD 方法、双下划线字段查询、`Q`/`F` 表达式和聚合。
- 分清 `ForeignKey`、`ManyToManyField`、`OneToOneField` 的语义与 `on_delete` 策略。
- 理解 `related_name` 与反向查询，会用 `select_related`、`prefetch_related` 消除 N+1。
- 读懂本项目的自定义 QuerySet/Manager，并能用 SQL 日志验证查询行为。

## 核心概念

### QuerySet：惰性、链式、可复用

模型的管理器（如 `Post.objects`）返回的是 QuerySet。QuerySet 最重要的特性是惰性：写 `Post.objects.filter(status="published")` 时不会立刻查数据库，只是把查询条件记录下来，直到需要结果时才执行 SQL。

会触发查询的操作包括：迭代（`for` 循环）、`list()`、`len()`、`count()`、`exists()`、`first()`、`last()`、`get()`、`print()`（在 shell 里打印会立即求值）。只写不执行的操作包括：`filter()`、`exclude()`、`order_by()` 等链式方法。

惰性的价值在于「先拼装、后执行」。博客列表视图先根据搜索词、分类、标签、排序拼出一个 QuerySet，最后交给 `Paginator` 切片，数据库只执行一次带完整条件的查询。如果每个 `filter` 都立刻查库，这种写法就无法成立。

QuerySet 还有缓存：同一个 QuerySet 被求值后，结果会保存在内存里，再次迭代不会重复查库。但 `for` 循环里访问外键对象（如 `post.author`）不受这个缓存保护，那是关联对象的单独查询，正是 N+1 的来源。

链式方法每次都返回新的 QuerySet，所以可以一直往后拼。注意限制：切片之后不能再 `filter()`，因为切片对应 SQL 的 `LIMIT`，Django 不允许在它后面继续加条件；需要先过滤再切片。

### CRUD 常用方法

- `Model.objects.create(**kwargs)`：新建并保存，返回对象。`seed_demo.py` 里的 `SignalLog.objects.create(...)` 就是这种用法。
- `get_or_create(defaults=...)`：先查，不存在才建，返回 `(对象, 是否新建)` 元组。`seed_demo` 创建用户、分类、标签都靠它保证幂等。
- `update_or_create(defaults=...)`：存在就更新，不存在就创建，常用于「有则改之、无则加勉」的配置类数据。
- `filter(**kwargs)`：返回 QuerySet，可以链式继续过滤；没有匹配时是空 QuerySet，不报错。
- `get(**kwargs)`：必须恰好一条，0 条抛 `DoesNotExist`，多条抛 `MultipleObjectsReturned`，业务代码里不如 `filter().first()` 宽容。
- `first()` / `last()`：返回第一条/最后一条或 `None`，不会抛异常。
- `exclude(**kwargs)`：排除匹配项，返回 QuerySet。
- `update(**kwargs)`：批量更新，返回受影响行数，不触发 `save()` 和 `post_save` 信号。
- `delete()`：删除并返回 `(删除数量, 各模型数量字典)`。

`get_object_or_404` 是「取对象或直接 404」的语法糖，博客的详情、评论、点赞都用它：

```python
post = get_object_or_404(Post, slug=slug)
```

它等价于 `Post.objects.get(slug=slug)` 再捕获 `DoesNotExist` 并抛 `Http404`，在视图里能少写一层异常处理。

> 注意：`update()` 和 `delete()` 是 QuerySet 级别的批量操作，不调用模型自己的 `save()`/`delete()`，所以依赖 `save()` 的重写逻辑不会执行。`Post.save()` 自动生成 slug、补发布时间，如果先 `create()` 再 `update()` 修改标题，slug 不会跟着变。

### 字段查询与双下划线

`filter(status="published")` 是 `filter(status__exact="published")` 的简写。双下划线用来指定「比较方式」或「跨关系查找」，本项目常见的：

- `__icontains`：忽略大小写的包含，搜索标题、正文、摘要用；`PostQuerySet.search` 用它组合四个字段。
- `__in`：在某个集合里，例如 `filter(pk__in=[1, 2, 3])`。
- `__gte` / `__lte`：大于等于/小于等于，日期范围筛选常用。
- `__isnull`：是否为空，`filter(published_at__isnull=True)` 可找未发布文章。
- `__range`：区间，`filter(created_at__range=(start, end))`。
- `__startswith`、`__endswith`、`__year`、`__month`、`__day`：前缀、后缀、日期部分。
- 跨关系：`filter(author__username="student")`、`filter(category__slug="orm")`、`filter(tags__name__icontains="django")`。

跨关系查询可能产生 JOIN，结果里可能出现重复行（一篇文章匹配多个标签时），需要 `.distinct()` 去重。`PostQuerySet.search` 的最后就调用了 `distinct()`。

> 提示：`icontains` 会生成 `LIKE '%关键词%'`，前导通配符用不上普通索引，数据量大时会慢。学习阶段够用，真实项目要么上全文检索，要么至少做前缀匹配或搜索引擎。

### Q 与 F 表达式

`filter(a=1, b=2)` 是「与」关系。需要「或」「非」时用 `Q` 对象：

```python
from django.db.models import Q
Post.objects.filter(Q(title__icontains="django") | Q(content__icontains="orm"))
```

`Q` 之间可以用 `|`（或）、`&`（与）、`~`（非）组合；`filter(Q(...) | Q(...))` 也支持与普通关键字参数混用。本项目的三个典型位置：`PostQuerySet.search` 的四个 OR 条件、`PostDetailView.get_queryset` 的「已发布或作者本人」、`Category.objects.annotate(...Count(..., filter=Q(...)))` 的条件聚合。

`F` 表达式用来「在数据库层面引用字段值」，而不是先读到 Python 再写回。点赞数和浏览量自增是经典场景：

```python
Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
```

这样写生成的是 `UPDATE ... SET views = views + 1`，并发访问时不会互相覆盖；如果先 `post.views += 1` 再 `save()`，两个请求可能读到同一个旧值，各加一次最后只生效一次。`PostDetailView.get_object` 正是用 `F` 自增浏览量，然后 `refresh_from_db(fields=["views"])` 把新值读回来给模板用。

### 聚合与注解

`aggregate()` 把整个 QuerySet 压缩成一个字典，适合做统计：

```python
Comment.objects.aggregate(total=Count("id"), active=Count("id", filter=Q(active=True)))
```

返回 `{"total": 24, "active": 24}` 这样的结果。`stats` 管理命令用 `Sum`、`Avg`、`Max` 统计浏览量；`lab_orm` 视图用 `Count` 和条件 `filter=` 统计评论。

`annotate()` 是「逐行附加一个计算字段」，返回的仍然是 QuerySet，每一行多一个属性：

```python
Category.objects.annotate(
    post_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
).order_by("-post_count")
```

这里的 `Count("posts")` 能工作，是因为 `Post.category` 定义了 `related_name="posts"`，分类可以反向访问文章集合。`blog/views.py` 的列表页、`stats` 命令、`lab_orm` 都用了这种「反向关系 + 条件聚合」。

`values()` 和 `values_list()` 只取指定字段，返回字典或元组，比取完整对象省内存：

```python
Post.objects.published().values("category__name").annotate(n=Count("id"))
```

`values_list("id", flat=True)` 可以直接得到 id 列表。只需要少量字段做展示或导出时优先用它；需要对象的属性和方法时再取完整对象。

切片 `[:3]` 对应 SQL 的 `LIMIT 3`，`exists()` 只查「有没有」而不取数据，比 `count() > 0` 更轻。`lab_orm` 的第 9 组演示专门对比了这两个操作。

### 三种模型关系

`ForeignKey` 是「多对一」：多个对象指向一个对象。`Post.author` 指向用户，一篇文章一个作者，一个作者多篇文章；`Comment.post` 指向文章；`Comment.parent` 指向自己（自关联，用于盖楼回复）。数据库里外键字段存的是被关联对象的主键，模型上访问 `post.author` 时 Django 会再查一次（或用 `select_related` 预加载）。

`ForeignKey` 必须指定 `on_delete`，它决定被关联对象删除时怎么办：

- `CASCADE`：级联删除。删文章会删掉它的评论（`Comment.post`），删用户会删掉他的文章和评论。
- `SET_NULL`：置空，需要配合 `null=True`。删分类时文章保留、`category` 变成 `None`（`Post.category`）；删父评论时回复保留、`parent` 变成 `None`（`Comment.parent`）。
- `PROTECT`：阻止删除并抛 `ProtectedError`；本项目没有用，但「分类下还有文章就不许删分类」适合它。
- `SET_DEFAULT` / `DO_NOTHING`：前者重置为默认值，后者交给数据库，通常不推荐。

选哪种取决于业务语义，没有唯一答案。本项目「删文章删评论」用 `CASCADE` 符合直觉；「删分类不删文章」用 `SET_NULL` 保护内容；「删父评论保留回复」也用 `SET_NULL`，避免误删楼层。

`ManyToManyField` 是「多对多」：一篇文章多个标签，一个标签多篇文章（`Post.tags`）；用户点赞文章，用户和文章双向多对多（`Post.likes`）。Django 会自动创建中间表（如 `blog_post_tags`），不需要你写模型。操作是集合式的：`post.tags.add(tag)`、`post.tags.remove(tag)`、`post.tags.set([tag1, tag2])`、`post.tags.clear()`；点赞接口就是 `post.likes.add(request.user)` 或 `remove`。

`OneToOneField` 是「多对一 + 唯一约束」，本质上是外键加 `UNIQUE`。`accounts.Profile.user` 指向用户，一个用户只有一份资料；反向访问是 `user.profile`。因为一对一反向对象可能不存在，直接访问会抛 `RelatedObjectDoesNotExist`，所以 `ProfileView` 用 `Profile.objects.get_or_create(user=user)` 兜底；`accounts/signals.py` 还会在用户创建后自动建 Profile，双保险。

关系字段的 `related_name` 是反向访问的名字。`Post.author` 的 `related_name="posts"`，所以 `user.posts.all()` 拿作者的文章；`Post.category` 是 `related_name="posts"`，所以 `category.posts.all()`；`Post.tags` 是 `related_name="posts"`，所以 `tag.posts.all()`；`Post.likes` 是 `related_name="liked_posts"`，所以 `user.liked_posts.all()`；`Comment.parent` 是 `related_name="replies"`，所以 `comment.replies.all()`。名字起得准，代码读起来就像英文句子。

### select_related 与 prefetch_related，消灭 N+1

N+1 查询是 ORM 最常见的性能问题：列表页有 20 篇文章，先查一次文章列表，模板里每篇访问 `post.author` 又查一次，总共 1 + 20 = 21 条 SQL。数据少时感觉不到，数据一多页面就慢得明显。

`select_related` 用于「单个对象」的关联，即 `ForeignKey` 和 `OneToOneField`。它生成 SQL JOIN，把关联表字段一起取回，所以只需要一次查询：

```python
Post.objects.published().select_related("author", "category")
```

`prefetch_related` 用于「集合」的关联，即 `ManyToManyField` 和反向外键。它先查主表，再用 `WHERE id IN (...)` 查关联表，最后在 Python 里拼装，所以是两次查询：

```python
Post.objects.published().prefetch_related("tags")
```

判断规则：关联结果是「一个对象」用 `select_related`，是「一组对象」用 `prefetch_related`。两者可以同时使用，本项目列表页就是：

```python
Post.objects.published().select_related("author", "category").prefetch_related("tags")
```

验证方式：在 `.env` 里设置 `DJANGO_LOG_SQL=1` 重启，打开 `/blog/` 看终端打印了几条 SQL；把 `select_related` 去掉再刷新，对比查询条数。`/lab/orm/` 页面更直接，它把 `select_related` 和 `prefetch_related` 生成的 SQL 与结果并排展示。

> 注意：预加载只对「之后通过 ORM 访问关联」有效。如果模板里循环访问 `post.author` 而 QuerySet 没有 `select_related`，每次访问都会查库，`prefetch_related` 对单值外键没有帮助。

### 事务与数据一致性

多条写操作要么全成功、要么全失败时，用 `transaction.atomic` 包起来：

```python
from django.db import transaction

with transaction.atomic():
    Post.objects.filter(pk=1).update(views=F("views") + 1)
```

块内任何一步抛异常，整个块回滚；块正常结束才提交。`seed_demo.py` 直接把 `@transaction.atomic` 加在 `handle` 方法上，所以生成演示数据时中途失败不会留下「一半用户、一半文章」的脏数据。

`lab_orm` 第 10 组把 `F` 表达式和事务写进示例代码展示，但刻意没有执行真实修改，因为它是教学页面，不应因为一次访问就改动数据。

### 原生 SQL

绝大多数查询用 ORM 就够，复杂报表或数据库特有语法可以退化到原生 SQL。`Post.objects.raw()` 能执行 SQL 并把每一行映射回模型对象：

```python
Post.objects.raw("SELECT * FROM blog_post ORDER BY views DESC LIMIT 3")
```

`lab_orm` 的第 11 组就用了它，返回的对象仍然可以访问 `post.title`、`post.views`。使用原生 SQL 时注意两点：SQL 里的 `%s` 占位符要通过 `params` 传入，不要用字符串拼接，否则有 SQL 注入风险；`raw()` 返回的是 `RawQuerySet`，部分 QuerySet 方法（如 `filter`）不可用，需要先在 SQL 里写全条件。

### 自定义 QuerySet 与 Manager

当一个查询条件在多个视图里重复出现时，把它封装进自定义 QuerySet。`blog/models.py` 定义了两个方法：

- `published()`：只取已发布文章，对应 `filter(status=Status.PUBLISHED)`。
- `search(keyword)`：在标题、摘要、正文、标签名里做 OR 模糊搜索，空关键词时原样返回，最后 `distinct()` 去重。

管理器有两种注册方式。`objects = PostQuerySet.as_manager()` 把 QuerySet 的方法直接挂到管理器上，所以 `Post.objects.published()` 可用。`published = PublishedManager()` 注册了第二个管理器，`PublishedManager` 继承 `Manager.from_queryset(PostQuerySet)` 并重写 `get_queryset()`，让它永远只返回已发布文章，所以 `Post.published.all()` 也可用。

这个设计有两个好处：语义化，视图里写 `Post.objects.published()` 比记一串 `filter(status=...)` 清楚；可链式，自定义方法返回的还是 QuerySet，后面照常接 `select_related`、`order_by`、`count`。`search` 也是同理，列表页的搜索只调一行。

> 提示：管理器定义顺序有影响，`Meta.default_manager_name` 不指定时，第一个注册的管理器就是默认管理器。本项目 `objects` 写在 `published` 前面，所以后台、关联查询默认用 `objects`（包含草稿），不会悄悄丢掉草稿。

## 源码位置与逐段解析

- `blog/models.py`：`PostQuerySet`、`PublishedManager`、三种关系与 `on_delete`。
- `blog/views.py`：`PostListView.get_queryset` 的预加载与筛选，`PostDetailView` 的 `F` 自增。
- `core/views.py`：`lab_orm` 的 11 组查询与 SQL 展示。
- `accounts/models.py`：`Profile` 的 `OneToOneField`。
- `accounts/views.py`：`get_or_create` 保证个人资料存在。
- `core/management/commands/seed_demo.py`：`get_or_create`、`transaction.atomic`、批量关联。
- `core/management/commands/stats.py`：`aggregate` 与条件聚合。

`PostQuerySet` 是理解「把常用查询封装起来」的入口：

```python
class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=self.model.Status.PUBLISHED)

    def search(self, keyword: str):
        keyword = (keyword or "").strip()
        if not keyword:
            return self
        return self.filter(
            models.Q(title__icontains=keyword)
            | models.Q(excerpt__icontains=keyword)
            | models.Q(content__icontains=keyword)
            | models.Q(tags__name__icontains=keyword)
        ).distinct()

objects = PostQuerySet.as_manager()
published = PublishedManager()
```

逐点说明：`self.model` 让方法不写死模型类，QuerySet 可以复用；`published()` 返回新的 QuerySet，所以能继续链式调用；`search()` 空关键词直接返回 `self`，避免调用方多写判断；四个 `Q` 用 `|` 组合成 OR，跨 `tags` 的 JOIN 可能产生重复行，所以 `distinct()`；`as_manager()` 和 `Manager.from_queryset()` 是两种注册方式，效果都是让方法可从管理器调用。

关系定义集中在 `Post` 和 `Comment` 里，能一次看清三种关系的取舍：

```python
author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                           related_name="posts", verbose_name="作者")
category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="posts", verbose_name="分类")
tags = models.ManyToManyField(Tag, blank=True, related_name="posts", verbose_name="标签")
likes = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True,
                               related_name="liked_posts", verbose_name="点赞用户")

class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="replies")
```

逐点说明：`author` 用 `CASCADE`，删用户等于删内容；`category` 用 `SET_NULL` 并允许空，删分类不会连坐文章；`tags` 和 `likes` 是多对多，自动生成中间表；`parent` 指向 `"self"` 表示自关联，`SET_NULL` 让父评论删除后回复还在，只是不再挂楼；`related_name` 决定反向名字，避免默认的 `comment_set` 这种不好读的写法。

`PostListView.get_queryset` 把「预加载 + 筛选」串成一条链：

```python
queryset = (
    Post.objects.published()
    .select_related("author", "category")
    .prefetch_related("tags")
)
if search:
    queryset = queryset.search(search)
if category:
    queryset = queryset.filter(category__slug=category)
if tag:
    queryset = queryset.filter(tags__slug=tag)
if ordering == "popular":
    queryset = queryset.order_by("-views", "-created_at")
```

逐点说明：先预加载再筛选不会影响结果，只会让最终 SQL 带上 JOIN；`category__slug` 是跨关系查询，`slug` 是 `Category` 的字段；`tags__slug` 会产生 JOIN，因此列表可能重复，实际由分页前的 QuerySet 处理，如需严格去重可加 `distinct`；排序用 `-` 表示降序，多字段排序按书写顺序生效。

`PostDetailView.get_object` 展示了 `F` 表达式的正确用法：

```python
def get_object(self, queryset=None):
    post = super().get_object(queryset)
    Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
    post.refresh_from_db(fields=["views"])
    return post
```

逐点说明：先让父类完成「取对象 + 404」；自增交给数据库执行，避免并发覆盖；`refresh_from_db(fields=["views"])` 只刷新这一个字段，比重新查整个对象轻；不要改成 `post.views += 1; post.save()`，`save()` 会更新所有字段，还可能触发 `save()` 重写逻辑。

`blog/views.py` 的分类统计是条件聚合的实战：

```python
"categories": Category.objects.annotate(
    post_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED))
).order_by("-post_count"),
```

逐点说明：`Count("posts")` 依赖 `related_name="posts"`；`filter=Q(...)` 只统计已发布文章，草稿不计入；`annotate` 的结果每行多一个 `post_count` 属性，模板里直接用；`order_by("-post_count")` 可以直接按注解字段排序。

`lab_orm` 视图把「代码、SQL、结果」摆在一起，是本章最好的观察工具：

```python
joined = published.select_related("author", "category")
demos.append({
    "title": "2. 外键 JOIN：select_related",
    "code": 'Post.objects.published().select_related("author", "category")',
    "sql": _sql_of(joined),
    "result": _preview(f"{p.title} / 作者={p.author.username} / 分类={p.category}" for p in joined[:5]),
})
```

逐点说明：`_sql_of(queryset)` 用 `str(queryset.query)` 取出编译后的 SQL，只用于教学，生产代码别依赖它；`select_related` 之后访问 `p.author.username` 不再触发查询；`p.category` 可能为空（`SET_NULL`），真实模板里要判空，这里为了演示直接输出。

## 动手练习

1. 打开 `/lab/orm/`，对照 11 组「ORM 代码 / SQL / 结果」；然后在 `.env` 里临时打开 `DJANGO_LOG_SQL=1` 重启，刷新 `/blog/` 观察列表页实际执行了几条 SQL，再把 `PostListView.get_queryset` 里的 `select_related`、`prefetch_related` 注释掉对比条数，练完恢复。
2. 在 `python manage.py shell` 里执行 `from blog.models import Post; print(Post.objects.published().count())`，预期输出 `12`；再执行 `Post.published.all().count()` 和 `Post.objects.filter(status="draft").count()`，确认两个管理器的差别。
3. 做一次 N+1 对比实验：先 `from django.db import connection, reset_queries`，用 `list(Post.objects.all()[:5])` 加循环访问 `post.author` 并打印 `len(connection.queries)`，预期 6 条；再换成 `select_related("author")`，预期 1 条。注意这项实验依赖 `DEBUG=True` 才能记录查询。
4. 在 shell 里创建一条回复评论：取一篇文章和已有评论，执行 `Comment.objects.create(post=post, author=user, parent=parent_comment, body="这是回复")`，然后对比 `post.comments.all()` 与 `parent_comment.replies.all()` 的结果；最后删除父评论（`delete()`），预期回复仍在、`parent` 变成 `None`（`SET_NULL` 的语义）。
5. 在 shell 里验证事务回滚：`from django.db import transaction` 后，用 `try/except` 包住一个 `with transaction.atomic():` 块，在里面 `Category.objects.create(name="回滚测试分类")` 并手动 `raise RuntimeError`；块结束后查询该分类，预期 `exists()` 为 `False`。

## 自测题

1. QuerySet 的惰性是什么意思？哪些操作会触发 SQL？`filter()`、`get()`、`first()` 在「找不到」时的行为分别是什么？为什么列表页可以先拼 QuerySet 再分页？
2. `__icontains`、`__in`、`__gte`、`__isnull`、`__range` 各对应什么查询？跨关系查询 `author__username` 是怎么翻译成 SQL 的？
3. `Q` 对象解决什么问题？`Q(...) | Q(...)` 和普通 `filter(a=1, b=2)` 有什么区别？为什么 `search()` 最后要 `distinct()`？
4. `F` 表达式相比在 Python 里自增有什么优势？为什么 `PostDetailView` 自增浏览量后还要 `refresh_from_db()`？
5. `aggregate()` 和 `annotate()` 的区别是什么？`Count("posts", filter=Q(...))` 里的 `"posts"` 从哪来？
6. `ForeignKey` 的 `on_delete` 有哪些常见选项？本项目的作者、分类、父评论分别用了哪种，为什么？
7. `select_related` 和 `prefetch_related` 分别适合什么关系？N+1 查询是怎么产生的，怎样用 SQL 日志验证已经消除？
8. 自定义 QuerySet 的 `published()` 和 `PublishedManager` 有什么不同？`Post.objects.published()` 和 `Post.published.all()` 结果一样吗？
