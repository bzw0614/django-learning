# Django 学习实验室

一个**可以边读教程、边跑代码、边看效果**的综合 Django 学习项目。
内置 21 章中文教程、13 个可交互实验室、一个完整博客、一套 DRF 接口和 120+ 自动化测试，
所有示例都能直接运行、修改、观察效果。

- Python 3.13 / Django 5.1.15 / Django REST framework 3.18
- 数据库：MySQL 8.0（远程 RDS，连接信息在 `.env`），也可一键切回 SQLite / PostgreSQL
- 前端零构建工具、无 CDN 依赖；切回 SQLite 模式下完全离线可用
- Windows / macOS / Linux 均可运行（本项目在 Windows + conda 环境下开发验证）

---

## 目录

- [快速开始](#快速开始)
- [演示账号](#演示账号)
- [这个项目里有什么](#这个项目里有什么)
- [学习路线（21 章）](#学习路线21-章)
- [项目结构](#项目结构)
- [实验室（13 个可交互示例）](#实验室13-个可交互示例)
- [REST API](#rest-api)
- [常用命令](#常用命令)
- [配置与环境变量](#配置与环境变量)
- [数据库切换](#数据库切换)
- [测试](#测试)
- [上线前检查](#上线前检查)
- [常见问题](#常见问题)

---

## 快速开始

### 1. 准备环境

项目使用 conda 环境 `python-learn`（Python 3.13）：

```bash
conda activate python-learn
python --version        # Python 3.13.x
python -c "import django; print(django.get_version())"   # 5.1.15
```

如果环境不存在：

```bash
conda create -n python-learn python=3.13 -y
conda activate python-learn
pip install -r requirements.txt
```

> Windows 提示：如果终端里中文显示乱码，先执行 `chcp 65001`。

### 2. 初始化项目

```bash
# 1) 检查配置
python manage.py check

# 2) 建表（连接 .env 中配置的 MySQL 库 django_learning）
python manage.py migrate

# 3) 生成演示数据（用户、文章、评论、点赞、反馈……）
python manage.py seed_demo
```

> 说明：本项目当前使用远程 MySQL（`.env` 已配置好），该库已建好、迁移与演示数据也已完成，重复执行以上命令是幂等的。
> 如果你的环境访问不了这个 MySQL，把 `.env` 里的 `DB_*` 变量全部注释掉即可回退 SQLite（见[数据库切换](#数据库切换)）。

### 3. 启动

```bash
python manage.py runserver
```

打开浏览器访问：

- 学习中心：<http://127.0.0.1:8000/>
- 文档中心：<http://127.0.0.1:8000/docs/>
- 实验室：<http://127.0.0.1:8000/lab/>
- 博客：<http://127.0.0.1:8000/blog/>
- API：<http://127.0.0.1:8000/api/v1/>
- 管理后台：<http://127.0.0.1:8000/admin/>

### 4. 跑一遍测试（可选但强烈建议）

```bash
python manage.py test
```

---

## 演示账号

`seed_demo` 会创建三个账号（**仅用于本地学习，请勿用于生产**）：

| 账号 | 密码 | 身份 | 能做什么 |
| --- | --- | --- | --- |
| `admin` | `admin123456` | 超级管理员 | 后台、所有文章/评论/用户管理 |
| `teacher` | `learn123456` | 普通用户 + 「内容编辑」分组 | 发文章、管理自己的内容，进不了 admin |
| `student` | `learn123456` | 普通用户 | 发文章、评论、点赞，体验权限差异 |

密码重置邮件会打印在 `runserver` 的控制台里（开发环境使用 console 邮件后端）。

---

## 这个项目里有什么

| 模块 | 说明 |
| --- | --- |
| `core` | 学习中心首页、文档中心（浏览器内渲染 Markdown）、13 个实验室、自定义模板标签/中间件/信号、3 个管理命令 |
| `accounts` | 自定义用户模型、Profile 一对一、注册/登录/退出、资料编辑、密码修改与找回、权限演示 |
| `blog` | 分类/标签/文章/评论（含自关联回复结构）、自定义 QuerySet 与 Manager、CBV 增删改查、分页搜索筛选、评论、AJAX 点赞、Admin 定制、RSS、Sitemap |
| `api` | DRF：序列化器、ModelViewSet、Router、Token/Session 认证、对象级权限、分页、节流、自定义 action |
| `config` | 分层 settings（base/dev/prod）、`.env` 加载器、根路由、WSGI/ASGI 入口 |
| `docs` | 21 章中文课程（浏览器 `/docs/` 可读，也可直接在编辑器里看） |
| `templates` | base 模板、组件片段、错误页、各应用页面 |
| `static` | 自包含 CSS + 原生 JS（无构建、无 CDN） |

---

## 学习路线（21 章）

| 章 | 主题 | 对应实验 |
| --- | --- | --- |
| 00 | 学习路线与项目地图 | - |
| 01 | 环境搭建与项目结构 | - |
| 02 | URL 与视图 | `/lab/request/` |
| 03 | 模板系统 | `/lab/template/` |
| 04 | 模型与数据库迁移 | - |
| 05 | ORM 查询与模型关系 | `/lab/orm/` |
| 06 | 表单与 ModelForm | `/lab/form/` |
| 07 | 类视图 | `/lab/cbv/` |
| 08 | Admin 后台定制 | `/admin/` |
| 09 | 用户认证与权限 | `/accounts/profile/` |
| 10 | 中间件与信号 | `/lab/middleware/`、`/lab/signals/` |
| 11 | 静态文件与媒体上传 | `/lab/upload/` |
| 12 | 缓存与会话 | `/lab/cache/`、`/lab/session/` |
| 13 | 分页、搜索与过滤 | `/lab/pagination/` |
| 14 | 消息框架与国际化 | `/lab/messages/`、`/lab/i18n/` |
| 15 | 自动化测试 | `python manage.py test` |
| 16 | DRF 开发 REST API | `/api/v1/` |
| 17 | 安全与部署 | `python manage.py check --deploy` |
| 18 | 工程化与性能优化 | `/lab/signals/`、`export_posts` 命令 |
| 19 | 综合实战：把博客做成产品 | 整个 `blog` 应用 |
| 20 | 下一步学习路线 | - |

文档文件在 `docs/` 目录，命名与上表一一对应。**推荐顺序**：01 → 04 → 05 → 06 → 09 → 16 先打通主线，再回头补 02/03/07/08/10-14。

---

## 项目结构

```text
django-learning/
├── manage.py                  # 命令行入口，默认使用 config.settings.dev
├── requirements.txt
├── .env.example               # 环境变量示例（复制为 .env）
├── .env                       # 本地配置（已被 .gitignore 忽略）
├── config/
│   ├── env.py                 # 极简 .env 加载器（零依赖）
│   ├── settings/
│   │   ├── base.py            # 所有环境共享配置
│   │   ├── dev.py             # 本地开发
│   │   └── prod.py            # 生产部署
│   ├── urls.py                # 根路由 + 错误页 + media 托管
│   ├── wsgi.py / asgi.py
├── core/                      # 学习中心、实验室、文档渲染、中间件、信号、管理命令
│   ├── markdown_utils.py      # 极简 Markdown 渲染器（给文档中心用）
│   ├── curriculum.py          # 章节/实验数据（单一数据源）
│   ├── templatetags/core_tags.py
│   └── management/commands/   # seed_demo / stats / export_posts
├── accounts/                  # 自定义 User、Profile、认证与权限
├── blog/                      # 博客：模型、CBV、Admin、RSS、Sitemap
├── api/                       # DRF：serializers / viewsets / permissions / pagination
├── templates/                 # base.html、partials、各应用页面、错误页
├── static/                    # css/style.css、js/main.js、img/logo.svg
├── media/                     # 用户上传（运行时生成，git 忽略）
├── docs/                      # 21 章中文教程（Markdown）
└── locale/                    # 国际化翻译目录占位
```

---

## 实验室（13 个可交互示例）

| 实验 | 地址 | 看点 |
| --- | --- | --- |
| 请求与响应 | `/lab/request/` | GET/POST、请求头、Cookie、JsonResponse、CSRF |
| 模板进阶 | `/lab/template/` | 继承、过滤器、循环、自定义标签、verbatim |
| ORM 查询 | `/lab/orm/` | 11 组查询的代码 + 真实 SQL + 查询结果对照 |
| 表单校验 | `/lab/form/` | ModelForm 校验、错误回显、PRG 模式 |
| 类视图 | `/lab/cbv/` | dispatch → get → get_context_data 调用顺序与 MRO |
| 中间件 | `/lab/middleware/` | 请求耗时响应头、`/lab/` 访问日志落库 |
| 信号 | `/lab/signals/` | post_save、user_logged_in、自定义 lab_ping |
| 文件上传 | `/lab/upload/` | 大小/扩展名校验、MEDIA_ROOT 存储与访问（需登录） |
| 缓存 | `/lab/cache/` | 低层缓存、`{% cache %}` 片段缓存、`@cache_page` |
| 会话 | `/lab/session/` | session 读写/清空、session_key、Cookie 写入删除 |
| 分页 | `/lab/pagination/` | Paginator + 保留查询参数的分页组件 |
| 消息框架 | `/lab/messages/` | 五种级别、一次性提示、PRG |
| 国际化 | `/lab/i18n/` | 语言切换、内置翻译、日期本地化 |

---

## REST API

接口前缀 `/api/v1/`，浏览器直接打开可看到 DRF 的可交互页面。

| 方法 | 地址 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/posts/` | 文章列表（分页、`search`、`category`、`tag`、`ordering`） |
| POST | `/api/v1/posts/` | 新建文章（需登录/Token） |
| GET | `/api/v1/posts/{slug}/` | 文章详情 |
| PATCH / DELETE | `/api/v1/posts/{slug}/` | 修改/删除（作者或 staff） |
| POST | `/api/v1/posts/{slug}/like/` | 点赞/取消点赞 |
| GET | `/api/v1/posts/{slug}/comments/` | 该文章评论 |
| GET | `/api/v1/comments/?post=<id>` | 评论列表（他人草稿的评论不可见） |
| GET | `/api/v1/categories/`、`/api/v1/tags/` | 分类、标签 |
| GET | `/api/v1/users/`、`/api/v1/users/me/` | 用户列表（需 staff）、当前用户（需登录） |
| POST | `/api/v1/auth/token/` | 用用户名密码换取 Token |

获取并携带 Token：

```bash
# 1) 换取 token
curl -X POST http://127.0.0.1:8000/api/v1/auth/token/ \
     -d "username=student&password=learn123456"

# 2) 携带 token 调用写接口
curl -X POST http://127.0.0.1:8000/api/v1/posts/ \
     -H "Authorization: Token <你的token>" \
     -H "Content-Type: application/json" \
     -d '{"title":"我的第一篇 API 文章","content":"这是一篇通过 REST API 创建的文章。正文长度需要超过五十个字符才能成功发布，因此这里多写几句话来满足校验规则；同时这段示例也顺便演示了序列化器的字段校验行为。","status":"published"}'
```

PowerShell 等价写法：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/posts/
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/auth/token/ `
    -Body @{ username = "student"; password = "learn123456" }
```

---

## 常用命令

```bash
python manage.py check                     # 系统检查
python manage.py check --deploy            # 上线安全检查（dev 配置下会提示若干警告）
python manage.py makemigrations            # 生成迁移文件
python manage.py migrate                   # 执行迁移
python manage.py showmigrations            # 查看迁移状态
python manage.py seed_demo                 # 生成演示数据（幂等）
python manage.py seed_demo --reset         # 重置演示数据
python manage.py stats                     # 数据统计概览
python manage.py export_posts --limit 10   # 导出文章 CSV 到 exports/
python manage.py test                      # 跑全部测试
python manage.py test blog                 # 只跑某个应用
python manage.py test blog.tests.PostCrudTests.test_owner_can_edit   # 只跑某个用例
python manage.py createsuperuser           # 创建管理员（seed_demo 已内置 admin）
python manage.py shell                     # 交互式 ORM 控制台
python manage.py collectstatic             # 收集静态文件（部署用）
```

---

## 配置与环境变量

所有配置集中在 `.env`（从 `.env.example` 复制），`config/settings/base.py` 读取：

```ini
DJANGO_DEBUG=1
DJANGO_SECRET_KEY=django-insecure-local-dev-key
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_LOG_LEVEL=INFO
# 打开后控制台打印每条 SQL（学习 ORM 必备）
# DJANGO_LOG_SQL=1
```

- 开发：`python manage.py runserver`（`config.settings.dev`）
- 生产：设置 `DJANGO_SETTINGS_MODULE=config.settings.prod`，或直接用 `config/wsgi.py`
- 优先级：真实环境变量 > `.env` > 代码默认值

---

## 数据库切换

本项目当前使用 **MySQL 8.0（远程 RDS）**，连接信息只放在 `.env`（已被 git 忽略，不会提交）：

```ini
DB_ENGINE=mysql
DB_NAME=django_learning
DB_USER=dms_user_4ever
DB_PASSWORD=******          # 真实密码只在 .env 中
DB_HOST=personal-db-4ever.mysql.rds.aliyuncs.com
DB_PORT=23123
DB_CONN_MAX_AGE=60          # 复用连接，减少远程握手开销
```

几个要点：

- 字符集必须是 `utf8mb4`，否则中文/emoji 会出问题。本项目建库语句：
  `CREATE DATABASE django_learning DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;`
- `.env` 的 `DB_*` 由 `config/settings/base.py` 读取并拼成 `DATABASES`，不需要改代码；
  改完 `.env` 要重启 `runserver` 才生效。
- 远程库单次连接有 0.1~0.3s 延迟，`DB_CONN_MAX_AGE=60` 会让每个进程复用连接。
- 想切回 SQLite：把 `.env` 里所有 `DB_*` 变量注释掉，再 `python manage.py migrate`，会使用项目根目录的
  `db.sqlite3`（SQLite 零依赖、完全离线）。注意两种数据库的数据不会自动同步，演示数据用
  `python manage.py seed_demo --reset` 重新生成即可。
- 想切 PostgreSQL：`DB_ENGINE=postgres` + `pip install "psycopg[binary]"`。
- 旧脚手架时代留下的 `db.sqlite3` 已不再使用，可自行删除；切换 MySQL 前的旧数据备份在
  `backups/django_learning_before_switch.sql`（`backups/` 已被 git 忽略）。

> 生产环境请用独立的数据库实例和最小权限账号，不要把 RDS 的高权限账号带进生产配置；
> 详见 `docs/17-安全与部署.md` 与 `config/settings/prod.py`。

---

## 测试

```bash
python manage.py test                 # 122 个测试
python manage.py test --verbosity 2   # 显示每个用例
```

测试分布：

- `core/tests.py`：公开页面、13 个实验室、表单、中间件、信号、Markdown、管理命令
- `accounts/tests.py`：注册、登录/退出、资料编辑、密码修改/找回、权限 403
- `blog/tests.py`：模型与 QuerySet、列表/详情、CRUD 权限、评论、点赞、Feed、Sitemap
- `api/tests.py`：匿名/登录/Token 认证、对象级权限、分页、过滤、自定义 action

测试使用独立的测试数据库：在本项目中会创建 `test_django_learning`（MySQL），跑完自动销毁，
不会污染 `django_learning` 里的演示数据；SQLite 模式下则使用内存库。远程 MySQL 上的测试会比
本地 SQLite 慢一些，属正常现象。账号需要 `CREATE/DROP` 权限才能在 MySQL 上建测试库。

---

## 上线前检查

```bash
python manage.py check --deploy
python manage.py collectstatic
```

上线前至少确认：`DEBUG=False`、`DJANGO_SECRET_KEY` 为随机值、`DJANGO_ALLOWED_HOSTS` 为真实域名、
HTTPS/HSTS/安全 Cookie 已开启、静态与媒体文件交给 Nginx/WhiteNoise、数据库已备份。
完整清单见 `docs/17-安全与部署.md` 与 `config/settings/prod.py`。

---

## 常见问题

**Q：`conda run` 执行命令时报 CUDA / PermissionError 警告？**
这是 conda 自身在 Windows 上的插件告警，不影响 Django。推荐直接 `conda activate python-learn` 后用 `python manage.py ...`。

**Q：访问某页面 403 / CSRF 校验失败？**
表单缺少 `{% csrf_token %}`，或用了 `@require_POST` 的视图却用 GET 打开。检查 `templates/` 里对应表单。

**Q：`/docs/` 打开某章提示“文档还没有生成”？**
对应 `docs/XX-*.md` 文件尚未写入。检查文件是否存在。

**Q：端口被占用？**
`python manage.py runserver 8001` 换一个端口。

**Q：修改代码后页面没变化？**
`runserver` 默认自动重载；如果没生效，重启命令或检查是否用了 `--noreload`。

**Q：想看到 ORM 生成的 SQL？**
在 `.env` 设置 `DJANGO_LOG_SQL=1` 并重启；或直接访问 `/lab/orm/`。

**Q：启动时报 `Can't connect to MySQL server` / 连接超时？**
先确认网络能访问 RDS 主机与端口（`Test-NetConnection 主机 -Port 23123`），再检查 `.env` 的
`DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`DB_NAME` 是否正确，最后确认账号对目标库有权限。
不想连 MySQL 时，注释掉 `.env` 里全部 `DB_*` 变量即可回退 SQLite。

**Q：`mysqlclient` 安装失败？**
本项目 conda 环境（`python-learn`）已预装 `mysqlclient`。换机器时如遇编译失败，可改用
`pip install PyMySQL`，并在 `config/__init__.py` 中加入
`import pymysql; pymysql.install_as_MySQLdb()`。

---

## 参考

- Django 官方文档：<https://docs.djangoproject.com/zh-hans/5.1/>
- DRF 官方文档：<https://www.django-rest-framework.org/>
- 项目内 21 章教程：`docs/` 目录或浏览器 `/docs/`
