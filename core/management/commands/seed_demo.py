"""python manage.py seed_demo —— 生成一套完整的演示数据。

为什么需要种子数据？
- 博客、API、实验室都需要真实数据才「有东西看」；
- 团队协作时，一份可重复执行的种子脚本能让每个人本地环境一致；
- 它是学习 ORM 批量创建、get_or_create 幂等、事务、管理命令参数的最佳练习。

特性：
- 幂等：重复执行不会产生重复用户 / 文章 / 评论；
- 可重置：--reset 先清空演示文章与反馈再生成；
- 有随机但可控：固定随机种子，每次生成的数据一致。

用法：
    python manage.py seed_demo
    python manage.py seed_demo --reset
"""

import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from blog.models import Category, Comment, Post, Tag
from core.models import Feedback

User = get_user_model()

CATEGORIES = [
    ("Django 基础", "从安装、项目结构到第一个请求，打好基本功。"),
    ("ORM 与数据库", "模型、迁移、QuerySet 与 SQL 性能优化。"),
    ("模板与视图", "模板继承、类视图、表单与页面渲染。"),
    ("测试与质量", "自动化测试、断言与可维护的代码。"),
    ("部署与运维", "缓存、日志、安全检查与上线流程。"),
    ("项目实战", "把零散知识组合成一个能用的产品。"),
]

TAGS = ["python", "django", "orm", "drf", "模板", "测试", "性能", "安全", "部署", "教程", "最佳实践"]

# (标题, 分类, [标签], 摘要, [正文段落...])
ARTICLES = [
    (
        "Django 项目从零到跑通：环境、目录与第一个请求",
        "Django 基础",
        ["django", "教程"],
        "用 conda 建环境、创建项目、理解 manage.py 与 settings，发出第一个能返回 JSON 的请求。",
        [
            "刚接触 Django 时最容易犯的错误，是一上来就抄代码，却不知道 urlpatterns、settings、wsgi 这些文件各自负责什么。建议先只做三件事：创建项目、创建应用、写一个最简单的视图并让它能被浏览器访问。",
            "本项目使用分层配置：config/settings/base.py 放所有环境共享的配置，dev.py 负责本地开发，prod.py 负责上线。好处是本地体验与生产安全设置互不干扰，也不需要在部署时手改源码。",
            "第一个视图可以先用函数视图返回 JsonResponse，确认请求链路通畅。等你理解了 request -> URLconf -> view -> response 这条线，再去看模板、模型、表单，会顺畅很多。",
            "管理命令是 Django 工程化的重要部分。本项目的 seed_demo 就是一个自定义命令，用 python manage.py seed_demo 就能生成一整套演示数据。",
        ],
    ),
    (
        "URLconf 设计：命名空间、反向解析与可维护的路由表",
        "模板与视图",
        ["django", "最佳实践"],
        "为什么每个应用都要有 urls.py？app_name 与 include 如何配合？reverse 和 {% url %} 该用哪个？",
        [
            "URL 是应用的公共接口。把路由集中写在项目根 urls.py 里，项目一大就会变成几百行的泥潭。Django 推荐每个应用维护自己的 urls.py，再用 include() 挂到根路由上。",
            "app_name 会建立命名空间，让不同应用可以使用同名的 URL 名称。模板里用 {% url 'blog:post_detail' post.slug %}，视图中用 reverse('blog:post_list')，都不要硬编码路径。",
            "路径转换器（path converter）决定 URL 参数的类型：<int:pk> 只匹配整数，<str:slug> 匹配除斜杠外的任意字符。本项目文章 slug 允许中文，所以必须用 str 而不是 slug 转换器。",
            "最后别忘了给常用 URL 起名并保持一致。名字是模板与视图之间的契约，改名时全项目一起搜索替换，比到处出现的 /blog/post/xxx/ 安全得多。",
        ],
    ),
    (
        "模板继承与自定义标签：让页面结构不再复制粘贴",
        "模板与视图",
        ["模板", "django"],
        "base.html → 应用模板 → 页面模板的三层结构，配合 block、include、自定义 simple_tag。",
        [
            "Django 模板的核心设计是继承。base.html 负责导航、消息提示、页脚这些全局结构，子模板只覆盖 content 块。新增页面时几乎不需要重复写 HTML。",
            "简单复用用 include：表单字段、分页组件都是典型例子。传入 with field=form.title 就能在片段里使用 field 变量。",
            "当模板需要一点小逻辑（例如根据当前 URL 高亮导航、拼装分页链接）时，不要写进视图，也不要用模板里无法调试的复杂表达式，而是写成自定义 simple_tag 或 filter。",
            "本项目的 core/templatetags/core_tags.py 提供了 nav_active、query_string、reading_time、markdown 四个例子，分别覆盖标签与过滤器两类扩展方式。",
        ],
    ),
    (
        "ORM 入门：QuerySet 的惰性与链式调用",
        "ORM 与数据库",
        ["orm", "django"],
        "QuerySet 什么时候真的执行 SQL？filter 与 get 有什么区别？为什么链式调用不会产生多次查询？",
        [
            "QuerySet 是惰性的：定义 Post.objects.filter(...) 时不会立刻查数据库，只有迭代、切片、count()、exists()、list() 等操作才会触发 SQL。这让你可以安全地拼装复杂查询。",
            "链式调用返回的是新的 QuerySet，每次 filter 都在已有的 WHERE 条件上追加。理解这一点，你就能写出可读性很好的查询构造代码。",
            "get() 要求恰好一条结果，否则抛 DoesNotExist 或 MultipleObjectsReturned；first() 返回第一条或 None；filter() 永远返回 QuerySet。业务代码里优先用 filter + first，避免异常控制流。",
            "想知道 ORM 到底生成了什么 SQL？可以在 .env 里打开 DJANGO_LOG_SQL=1，或者直接打印 str(queryset.query)。本项目的 /lab/orm/ 页面就是这样做的。",
        ],
    ),
    (
        "select_related 与 prefetch_related：消灭 N+1 查询",
        "ORM 与数据库",
        ["orm", "性能"],
        "列表页循环访问外键还是一次查询？两种预加载的底层 SQL 有什么不同？",
        [
            "N+1 查询是 Django 新手最常见的性能问题：列表里 20 篇文章，每篇访问 author 都触发一次查询，总共 21 条 SQL。在本地数据少时感觉不到，上线后就是灾难。",
            "select_related 用于 ForeignKey / OneToOne，它生成 JOIN，把关联表字段一起取回。prefetch_related 用于 ManyToMany 或反向外键，它分两次查询然后在 Python 里拼装。",
            "判断该用哪个：关联是「单个对象」用 select_related；关联是「集合」用 prefetch_related。两者可以同时使用，也可以嵌套预加载。",
            "验证方式：打开 SQL 日志，对比加预加载前后的查询条数。项目的博客列表页、详情页都做了预加载，你可以把 select_related 注释掉再刷新页面观察控制台。",
        ],
    ),
    (
        "ModelForm 实战：校验、错误回显与 PRG 模式",
        "Django 基础",
        ["django", "教程"],
        "从模型自动生成表单、单字段/跨字段校验、错误展示，到表单成功后为什么必须重定向。",
        [
            "ModelForm 能把模型的字段、类型、限制自动映射成表单控件，配合 instance 参数还能直接完成编辑。它是 Django 后台效率高的秘密之一。",
            "校验分两层：clean_<field> 处理单字段规则，clean() 处理需要多个字段一起判断的规则。错误通过 add_error 挂到具体字段上，模板里逐个渲染即可。",
            "表单成功后一定要重定向（Post/Redirect/Get）。如果直接渲染成功页，用户刷新浏览器会重复提交；重定向后展示一次性消息，是 Web 表单的标准交互。",
            "文件上传额外注意三点：表单要 multipart、视图中用 request.FILES 接收、服务端要校验大小与类型。博客封面就是 ImageField 的例子。",
        ],
    ),
    (
        "类视图 ListView / DetailView 的正确打开方式",
        "模板与视图",
        ["django", "模板"],
        "什么时候该用 CBV？get_queryset 与 get_context_data 该怎么写？为什么不要把所有逻辑塞进 CBV？",
        [
            "类视图的价值在于把「列表分页、详情取对象、表单保存」这些重复流程封装起来，你只需要覆盖少量钩子方法。博客应用的列表页只覆盖了 get_queryset 和 get_context_data。",
            "常见钩子：get_queryset 决定取哪些对象，get_context_data 追加模板变量，form_valid 处理表单成功后的动作，test_func 做对象级权限判断，get_object 可以在返回对象前做副作用（例如浏览量 +1）。",
            "但 CBV 不是银弹。逻辑简单、只有一两个分支时，函数视图更直观。本项目的评论、点赞就用了函数视图加装饰器。",
            "阅读 CBV 源码的技巧：从 as_view() 开始，跟着 dispatch() 找到 http_method_names 对应的 get/post，再进入各个 Mixin 的方法。这条链路在 /lab/cbv/ 页面有可视化演示。",
        ],
    ),
    (
        "自定义用户模型：为什么必须在第一次 migrate 前确定",
        "Django 基础",
        ["django", "安全", "最佳实践"],
        "AbstractUser 与 AbstractBaseUser 怎么选？Profile 一对一扩展与直接加字段的取舍。",
        [
            "Django 内置的 auth.User 字段固定，真实项目几乎一定会加字段。AUTH_USER_MODEL 一旦迁移过再更换，需要手动改表、迁移数据，非常折磨，所以新建项目就应该用自定义用户模型。",
            "最省事的方式是继承 AbstractUser：保留用户名、密码、权限体系，再添加昵称、头像等字段。如果需要邮箱登录等完全不同机制，才考虑 AbstractBaseUser。",
            "字段放哪：高频、核心的字段（昵称、头像）放 User；低频、可选的扩展信息（城市、公司、GitHub）放 OneToOneField 的 Profile。表太宽会影响查询效率，拆分也更符合领域划分。",
            "最后记得用 get_user_model() 或在 FK 里写 settings.AUTH_USER_MODEL，不要直接 import User 模型。",
        ],
    ),
    (
        "缓存三层：低层 API、片段缓存与整页缓存",
        "部署与运维",
        ["性能", "django"],
        "什么时候缓存整个页面，什么时候只缓存一个片段？LocMemCache 为什么不适合多进程生产？",
        [
            "缓存的收益来自重复计算与重复查询的减少，但代价是数据一致性与调试复杂度。先测量再缓存，不要凭感觉给所有页面加 @cache_page。",
            "低层 API（cache.get/set）最灵活，适合计数、配置、第三方接口结果；模板片段缓存适合「页头导航、侧边栏热门列表」这类重复且变化慢的区域；整页缓存适合公开的、登录无关的页面。",
            "缓存键的设计很重要：带用户信息、查询参数的页面不能共用同一个缓存键，否则会出现「看到别人的数据」。Django 的 cache_page 默认按完整 URL 区分，已经考虑了一部分。",
            "LocMemCache 存在单个进程内存里，开发够用；多进程部署时各进程缓存不同步，应换 Redis/Memcached。项目的 prod.py 演示了 Redis 配置。",
        ],
    ),
    (
        "写给新手的 Django 测试：TestCase 与测试客户端",
        "测试与质量",
        ["测试", "django"],
        "从模型测试到视图测试、登录用户测试、API 测试，完整跑通 python manage.py test。",
        [
            "测试不是额外工作，而是你对代码行为的可执行描述。Django 提供 TestCase（每个用例独立事务、自动回滚）、Client（模拟浏览器请求）和专门的测试数据库。",
            "最小的测试从模型开始：创建对象、断言字段、断言 __str__、断言唯一约束。模型稳定后，再测视图的状态码、模板、上下文和权限。",
            "带登录的视图用 self.client.force_login(user) 或 login()；测试 403 时记得区分「未登录跳转」与「已登录但无权限」。API 测试则常用 APIClient 或 client.post(..., content_type='application/json')。",
            "本项目共有 110+ 个测试，覆盖首页、实验室、认证、博客 CRUD、评论点赞、DRF 接口。读它们的写法比读文档更快——测试本身就是最好的使用示例。",
        ],
    ),
    (
        "DRF 入门：序列化器、ViewSet 与 Router",
        "项目实战",
        ["drf", "django"],
        "从 ModelSerializer 到 ModelViewSet，20 行代码得到一个带分页、权限、可浏览页面的 REST API。",
        [
            "DRF 的核心抽象是序列化器：它负责模型与 JSON 的互相转换，同时承担校验。读接口用嵌套的只读序列化器，写接口用可写序列化器，是常见的拆分方式。",
            "ModelViewSet 一次提供 list/create/retrieve/update/partial_update/destroy 六个动作，Router 自动生成对应的 URL。权限用 permission_classes 声明，分页在 settings 里全局配置。",
            "认证方式：浏览器里可以直接用 Session 登录后台后访问 API；第三方客户端用 Token，请求头 Authorization: Token xxx。本项目在 /api/v1/auth/token/ 提供令牌。",
            "DRF 自带 Browsable API：用浏览器打开 /api/v1/posts/ 就能看到可交互的接口页面，这是调试和给前端看接口的利器。",
        ],
    ),
    (
        "上线前的安全检查清单：从 DEBUG=False 开始",
        "部署与运维",
        ["部署", "安全", "最佳实践"],
        "check --deploy、SECRET_KEY、ALLOWED_HOSTS、HTTPS、静态文件、日志与备份。",
        [
            "上线第一步是把 DEBUG 关掉、把 SECRET_KEY 换成随机值、把 ALLOWED_HOSTS 配置成真实域名。这三件事任何一件漏掉，都可能造成信息泄露。",
            "执行 python manage.py check --deploy，Django 会按安全检查清单逐项提示。生产配置还应该开启 HTTPS 跳转、HSTS、安全 Cookie、CSRF 保护与 X-Frame-Options。",
            "静态文件用 collectstatic 收集，交给 Nginx 或 WhiteNoise；上传文件放对象存储或独立目录；数据库不要用 SQLite，至少用 PostgreSQL/MySQL 并做好备份。",
            "最后是运维保障：日志分级与轮转、错误监控、数据库备份演练、依赖版本锁定。上线不是结束，而是一个新的开始。",
        ],
    ),
    (
        "草稿：给博客加全文搜索的几种方案",
        "项目实战",
        ["性能", "django"],
        "草稿示例：数据库 LIKE、PostgreSQL 全文索引、Elasticsearch 与 Meilisearch 的取舍。",
        [
            "这是一篇草稿，用于演示「草稿只有作者可见」的功能。未发布的文章不会出现在博客列表和 API 中，但作者可以在详情页预览。",
            "全文搜索方案从轻到重：icontains 简单但慢；PostgreSQL 的 SearchVector 不需要额外服务；Elasticsearch/Meilisearch 功能强但运维成本高。选型取决于数据量与搜索质量要求。",
        ],
    ),
    (
        "草稿：信号与中间件的边界在哪里",
        "测试与质量",
        ["django", "最佳实践"],
        "草稿示例：简单介绍两种机制，强调业务逻辑不要藏在信号里。",
        [
            "信号适合通知型副作用，中间件适合横切关注点（请求日志、耗时统计、访问控制）。两者都不适合承载核心业务逻辑。",
            "当你发现信号里出现了复杂的条件分支、事务和多步数据库操作，就应该把它改成一个显式的服务函数，由调用方直接调用。可读性比解耦更重要。",
        ],
    ),
]

COMMENTS = [
    "写得很清楚，尤其是 PRG 那一段，之前一直踩重复提交的坑。",
    "照着示例跑通了，SQL 日志确实能看清 ORM 生成的语句。",
    "这里是不是还可以补充一下 select_related 的嵌套写法？",
    "已收藏，准备按这个路线把项目重写一遍。",
    "测试部分很实用，force_login 比手动构造 session 方便多了。",
    "建议把生产配置单独拿出来讲，这是我最容易忽略的地方。",
]


class Command(BaseCommand):
    help = "生成博客/用户/反馈等演示数据（幂等，可重复执行）"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="先删除演示文章与反馈，再重新生成",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)  # 固定随机种子，保证每次生成的数据一致
        now = timezone.now()

        if options["reset"]:
            deleted_posts, _ = Post.objects.filter(title__in=[a[0] for a in ARTICLES]).delete()
            Feedback.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"已清理演示数据（{deleted_posts} 个对象）。"))

        self.stdout.write("1/6 创建用户与权限分组 ...")
        users = self._create_users()
        self._create_groups(users)

        self.stdout.write("2/6 创建分类与标签 ...")
        categories = self._create_categories()
        tags = self._create_tags()

        self.stdout.write("3/6 创建文章 ...")
        posts = self._create_posts(users, categories, tags, now)

        self.stdout.write("4/6 创建评论与点赞 ...")
        self._create_comments_and_likes(posts, users, now)

        self.stdout.write("5/6 创建学习反馈 ...")
        self._create_feedbacks()

        self.stdout.write("6/6 完成！")
        self._print_summary()

    # ------------------------------------------------------------------
    # 创建用户
    # ------------------------------------------------------------------
    def _create_users(self):
        accounts = [
            ("admin", "admin123456", "实验室管理员", True, True),
            ("teacher", "learn123456", "助教老师", False, False),
            ("student", "learn123456", "小小学徒", False, False),
        ]
        result = {}
        for username, password, nickname, is_staff, is_superuser in accounts:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "nickname": nickname,
                    "email": f"{username}@example.com",
                    "is_staff": is_staff,
                    "is_superuser": is_superuser,
                    "bio": f"我是 {nickname}，正在系统学习 Django。",
                },
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f"  + 用户 {username}（密码 {password}）")
            else:
                # 已存在时也确保 staff 标记与演示数据一致
                User.objects.filter(pk=user.pk).update(
                    nickname=nickname, is_staff=is_staff, is_superuser=is_superuser
                )
            result[username] = User.objects.get(pk=user.pk)
        return result

    def _create_groups(self, users):
        """创建一个「内容编辑」分组并分配文章相关权限。"""
        group, created = Group.objects.get_or_create(name="内容编辑")
        codenames = ["add_post", "change_post", "delete_post", "view_post", "add_comment", "change_comment"]
        permissions = Permission.objects.filter(
            content_type__app_label="blog", codename__in=codenames
        )
        group.permissions.set(permissions)
        if created:
            self.stdout.write(f"  + 权限分组「内容编辑」（{permissions.count()} 项权限）")
        # 助教属于该分组（但没有 staff，因此进不了 admin）
        if "teacher" in users:
            users["teacher"].groups.add(group)
        # 用户资料：第一次创建用户时信号已自动建 Profile，这里补充演示内容
        teacher = users.get("teacher")
        if teacher and hasattr(teacher, "profile"):
            teacher.profile.location = "杭州"
            teacher.profile.company = "Django 学习实验室"
            teacher.profile.github = "django-teacher"
            teacher.profile.motto = "把复杂的问题讲简单。"
            teacher.profile.save()

    # ------------------------------------------------------------------
    # 分类与标签
    # ------------------------------------------------------------------
    def _create_categories(self):
        categories = {}
        for name, description in CATEGORIES:
            category, created = Category.objects.get_or_create(
                name=name, defaults={"description": description}
            )
            if created:
                self.stdout.write(f"  + 分类 {name}")
            categories[name] = category
        return categories

    def _create_tags(self):
        tags = {}
        for name in TAGS:
            tag, _created = Tag.objects.get_or_create(name=name)
            tags[name] = tag
        self.stdout.write(f"  + 标签 {len(tags)} 个")
        return tags

    # ------------------------------------------------------------------
    # 文章
    # ------------------------------------------------------------------
    def _create_posts(self, users, categories, tags, now):
        authors = [users["teacher"], users["student"]]
        posts = []
        for index, (title, category_name, tag_names, excerpt, paragraphs) in enumerate(ARTICLES):
            is_draft = title.startswith("草稿")
            post, created = Post.objects.get_or_create(
                title=title,
                defaults={
                    "author": authors[index % len(authors)],
                    "category": categories[category_name],
                    "excerpt": excerpt,
                    "content": "\n\n".join(paragraphs),
                    "status": Post.Status.DRAFT if is_draft else Post.Status.PUBLISHED,
                },
            )
            if created:
                post.tags.set([tags[name] for name in tag_names if name in tags])
                # created_at 是 auto_now_add，无法在 create 时指定，用 update 打散发布时间
                published_at = None if is_draft else now - timedelta(days=index * 2, hours=index)
                Post.objects.filter(pk=post.pk).update(
                    created_at=published_at or now,
                    published_at=published_at,
                    views=random.randint(30, 900),
                )
                post.refresh_from_db()
                self.stdout.write(f"  + 文章《{post.title}》")
            posts.append(post)
        return posts

    # ------------------------------------------------------------------
    # 评论与点赞
    # ------------------------------------------------------------------
    def _create_comments_and_likes(self, posts, users, now):
        commenters = [users["student"], users["teacher"]]
        comment_index = 0
        for post in posts:
            if post.comments.exists():
                continue
            if post.status == Post.Status.DRAFT:
                continue
            for sequence in range(2):
                author = commenters[(post.pk + sequence) % len(commenters)]
                comment = Comment.objects.create(
                    post=post,
                    author=author,
                    body=COMMENTS[comment_index % len(COMMENTS)],
                )
                Comment.objects.filter(pk=comment.pk).update(
                    created_at=post.created_at + timedelta(hours=sequence + 1)
                )
                comment_index += 1
            # 点赞：用固定规则挑选用户，保证可重复
            likers = [user for user in users.values() if user.pk % 2 == post.pk % 2]
            if likers:
                post.likes.add(*likers)
        self.stdout.write("  + 评论与点赞完成")

    # ------------------------------------------------------------------
    # 反馈
    # ------------------------------------------------------------------
    def _create_feedbacks(self):
        samples = [
            ("小明", "xiaoming@example.com", 5, "项目结构很清楚，希望能再补充一些部署实战的内容。"),
            ("Amy", "amy@example.com", 4, "ORM 实验室页面对理解 SQL 很有帮助！"),
            ("路人甲", "", 2, "希望对新手更友好一点，有些概念第一次看不懂。"),
        ]
        for name, email, rating, message in samples:
            Feedback.objects.get_or_create(
                name=name,
                defaults={"email": email, "rating": rating, "message": message},
            )
        self.stdout.write(f"  + 反馈 {len(samples)} 条")

    # ------------------------------------------------------------------
    def _print_summary(self):
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=" * 62))
        self.stdout.write(self.style.SUCCESS("  演示数据生成完成！"))
        self.stdout.write(self.style.SUCCESS("=" * 62))
        rows = [
            ("用户", User.objects.count()),
            ("分类", Category.objects.count()),
            ("标签", Tag.objects.count()),
            ("文章", Post.objects.count()),
            ("已发布", Post.objects.published().count()),
            ("评论", Comment.objects.count()),
            ("反馈", Feedback.objects.count()),
        ]
        for label, value in rows:
            self.stdout.write(f"  {label:<6}{value:>5}")
        self.stdout.write("")
        self.stdout.write("  登录账号：")
        self.stdout.write("    管理员   admin    / admin123456")
        self.stdout.write("    助教     teacher  / learn123456")
        self.stdout.write("    普通用户 student  / learn123456")
        self.stdout.write("")
        self.stdout.write("  下一步：python manage.py runserver")
