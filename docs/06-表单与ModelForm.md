# 第 06 章 · 表单与 ModelForm

> 本章解决：表单怎样声明和校验、错误怎样回显、文件怎样上传，以及为什么表单提交成功后必须重定向（PRG）。

## 学习目标

- 区分 `Form` 与 `ModelForm`，知道什么场景该用哪一种。
- 掌握字段、widget、label、help_text 的定制方法。
- 理解 `is_bound`、`is_valid()`、`cleaned_data` 的校验流程，会写 `clean_<field>` 与 `clean()`，并在模板里正确渲染字段错误和非字段错误。
- 处理文件上传的 `enctype`、`request.FILES`、大小与扩展名校验。
- 解释 CSRF 与 PRG 模式在表单提交中的作用。

## 核心概念

### Form 与 ModelForm

Django 表单分两类，选择标准很简单：要保存/编辑模型就优先用 `ModelForm`，否则用普通 `Form`。

`forms.ModelForm` 通过 `Meta.model` 和 `Meta.fields` 从模型自动生成字段、标签、必填性、choices 和校验规则，还能直接用 `instance` 编辑已有对象、用 `save()` 落库。本项目的 `FeedbackForm`、`PostForm`、`CommentForm`、`UserForm`、`ProfileForm` 都是 ModelForm；`RegisterForm` 继承 `UserCreationForm`，而 `UserCreationForm` 本身也是 ModelForm。

普通 `forms.Form` 的字段完全手写，不绑定模型。`core/forms.py` 的 `UploadForm` 就是例子：它只有 `file` 和 `description` 两个字段，上传动作由视图自己用 `FileSystemStorage` 处理，不需要模型。查询表单、登录表单、只用来校验参数的表单，都适合用 `Form`。

ModelForm 省代码，但也带来一个安全点：`Meta.fields` 必须显式列出允许用户提交的字段，不要图省事写 `"__all__"`。`CommentForm` 只暴露 `body`，`post` 和 `author` 由视图赋值，这样用户就无法通过修改 POST 数据来伪造「替别人评论」；`PostForm` 不包含 `author` 和 `slug`，作者由视图设置、slug 由模型自动生成，同理。

### 字段与 widget

表单字段决定「校验规则」，widget 决定「渲染成什么 HTML 控件」。ModelForm 会按模型字段自动映射：`CharField` 变单行输入框，`TextField` 变多行文本域，带 `choices` 的字段变下拉框，`ManyToManyField` 变多选框，`ImageField` 变文件选择框。

需要换控件或加 HTML 属性时，在 `Meta.widgets` 里覆盖：

```python
class Meta:
    model = Feedback
    fields = ["name", "email", "rating", "message"]
    widgets = {
        "message": forms.Textarea(attrs={"rows": 5, "placeholder": "说说你希望项目补充什么内容……"}),
        "rating": forms.RadioSelect,
    }
```

`attrs` 会原样变成 HTML 属性，`rows`、`placeholder`、`type="date"` 都靠它。本项目还有几个例子：`PostForm` 把 `tags` 换成 `CheckboxSelectMultiple`；`UserForm` 把 `birthday` 换成 `<input type="date">`；`UploadForm` 给文件框加 `class="form-control"`。

在 ModelForm 之外额外声明字段时，字段参数可以覆盖默认行为。`accounts/forms.py` 的 `RegisterForm` 直接声明了 `email`（必填、带 help_text）、`nickname`（选填）和 `agreement`（必须勾选，并自定义错误文案），因为 `UserCreationForm` 默认只包含 `username` 和两个密码字段，自定义字段要显式加上。

`label` 是显示名称，`help_text` 是说明文字，`required` 控制是否必填，`error_messages` 定制错误文案。这些信息在模板里通过 `field.label`、`field.help_text`、`field.field.required`、`field.errors` 访问，`partials/form_field.html` 正是这么渲染的。

### 校验流程与 cleaned_data

表单实例有两个状态：没有传数据的表单是「未绑定」（`is_bound=False`），传了 `request.POST` 的是「已绑定」（`is_bound=True`）。只有已绑定的表单才可能「有效」，未绑定表单 `is_valid()` 永远返回 `False`。

`form.is_valid()` 会触发 `full_clean()`，大致分三步：

- 逐字段清洗：先把原始值转成 Python 类型（如日期字符串转 `date`），执行字段自带的校验器，再调用 `clean_<字段名>()`。
- 表单级清洗：调用 `clean()`，处理需要多个字段一起判断的规则。
- ModelForm 额外校验：把清洗后的数据填进模型实例，执行模型层面的校验（唯一约束、`blank`、`choices` 等）。

校验通过后，所有清洗后的值放在 `form.cleaned_data` 字典里。注意：只有 `is_valid()` 返回 `True` 时才能放心使用它；返回 `False` 时字典可能只有部分字段，直接取值会踩 `KeyError`，所以本项目的 `clean()` 都用 `.get()`。

字段级校验写成 `clean_<字段名>()`，返回值会覆盖 `cleaned_data` 里的原值。`FeedbackForm.clean_message` 去掉首尾空白，并强制内容至少 10 个字：

```python
def clean_message(self):
    message = self.cleaned_data["message"].strip()
    if len(message) < 10:
        raise forms.ValidationError("反馈内容至少 10 个字，这样才方便我们理解问题。")
    return message
```

表单级校验写成 `clean()`，适合「评分低时必须留邮箱」这类跨字段规则。它的错误挂到哪个字段由 `add_error` 的第一个参数决定，不写字段名就是非字段错误。`FeedbackForm.clean()` 用 `super().clean()` 先拿到清洗结果，再用 `.get()` 安全取值，最后 `self.add_error("email", ...)` 把错误挂到邮箱字段旁边。

> 提示：`clean_<field>` 抛出的 `ValidationError` 会自动挂到对应字段上；`clean()` 里抛 `ValidationError` 则变成非字段错误。想让用户明确看到「是哪个输入框错了」，优先用 `add_error`。

`blog/forms.py` 的 `PostForm.clean()` 是另一个真实例子：状态为「已发布」时正文至少 50 字，草稿只要 20 字；同一套规则在 `api/serializers.py` 的 `PostWriteSerializer.validate()` 里也实现了一遍，保证网页表单和 API 的行为一致。

ModelForm 的 `save(commit=True)` 会直接写库，`save(commit=False)` 只返回未保存的实例，方便在落库前补字段。博客评论就是典型：

```python
comment = form.save(commit=False)
comment.post = post
comment.author = request.user
comment.save()
```

`RegisterForm` 覆盖 `save()` 也是同一目的：先 `super().save(commit=False)` 拿到用户对象，补上邮箱和昵称，再根据 `commit` 决定是否真正保存。注意 `commit=False` 时多对多关系不会保存，需要额外调用 `form.save_m2m()`；本项目 `PostForm` 走默认的 `commit=True`，所以标签能正常保存。

### 错误显示

校验失败时，错误信息分两类：字段错误（`form.field.errors`）和非字段错误（`form.non_field_errors`）。视图不需要手动拼接错误，模板负责展示：

```django
{{ form.non_field_errors }}
{% include "partials/form_field.html" with field=form.name %}
```

`partials/form_field.html` 会输出 `field.errors` 里的每一条，并给外层加 `has-error` class。`/lab/form/` 的页面顶部还会用 `messages.error` 给一条汇总提示，具体错误仍显示在对应字段下方。`templates/accounts/register.html` 对 `agreement` 复选框做了特殊排版，所以单独渲染它的 `field.errors`。

调试表单时，最快的方式是在 shell 里构造数据并打印错误：

```python
from core.forms import FeedbackForm
form = FeedbackForm(data={"name": "小明", "rating": 2, "message": "太短"})
print(form.is_valid(), form.errors)
```

预期 `False`，`errors` 里同时有 `message`（少于 10 字）和 `email`（评分低却未留邮箱）。

### ModelForm 的 instance 与 save

`instance` 参数决定这次表单是「新建」还是「编辑」：不传 `instance` 时 `save()` 创建新对象；传了已有对象时 `save()` 更新它。个人中心的资料编辑同时用了两个 ModelForm：

```python
user_form = UserForm(request.POST, request.FILES, instance=user)
profile_form = ProfileForm(request.POST, instance=profile)
if user_form.is_valid() and profile_form.is_valid():
    user_form.save()
    profile_form.save()
```

这里有几个细节：`UserForm` 含 `avatar` 图片字段，所以 POST 之外还要传 `request.FILES`；两个表单都校验通过才保存，避免只成功一半；`ProfileForm` 没有文件字段，不需要 `request.FILES`。严格来说这两次 `save()` 应该包在 `transaction.atomic()` 里，本项目为了教学保持简单，你可以把它当作练习题改进。

编辑时也可以用 `initial=` 给未绑定表单设初始值，用 `instance` 时 Django 会自动从对象读取初始值，一般不重复写 `initial`。

`ModelForm.save()` 的内部步骤值得知道：先把 `cleaned_data` 赋给 `instance` 的字段，再调用 `instance.save()`，最后保存多对多关系。所以模型 `save()` 里的逻辑（`Post.save()` 自动生成 slug、补 `published_at`）在 ModelForm 保存时同样会执行。

### CSRF

所有 POST 表单都要在 `<form>` 里写 `{% csrf_token %}`。这个标签输出一个隐藏输入框，值是与 `csrftoken` Cookie 配对的 token；`CsrfViewMiddleware` 在视图之前校验，缺失或不匹配就返回 403。

第 02 章从请求角度讲过原理，这里补充表单相关的三个实践点：

- 模板里的 `{% csrf_token %}` 必须放在 `<form>` 内部，放在 `</form>` 后面不会提交。
- 表单用 AJAX 提交时，要自己从 Cookie 或隐藏字段取 token 放进 `X-CSRFToken` 请求头，Django 不会自动帮你加。
- Django 测试客户端的 `Client` 默认不强制 CSRF 校验，所以测试里 POST 不写 token 也能通过；要覆盖这一点用 `Client(enforce_csrf_checks=True)`。

本项目 `templates/base.html` 的退出表单、`templates/blog/detail.html` 的评论表单、`templates/lab/request.html` 和 `templates/lab/form.html` 的表单都写了 `{% csrf_token %}`，可以直接对照。

### 文件上传

文件上传比普通表单多三个关键点：

- 表单必须写 `enctype="multipart/form-data"`，否则浏览器只发送文件名，`request.FILES` 是空的。`templates/blog/post_form.html` 和 `templates/accounts/profile.html` 都写了这个属性。
- 视图接收表单时要传 `request.FILES`：`UploadForm(request.POST, request.FILES)`、`UserForm(request.POST, request.FILES, instance=user)`。
- 服务端必须自己校验文件大小和类型，不能相信前端的 `accept` 属性或扩展名提示。

`core/forms.py` 用白名单校验扩展名，并限制 2MB：

```python
def clean_file(self):
    uploaded = self.cleaned_data["file"]
    if uploaded.size > MAX_UPLOAD_SIZE:
        raise forms.ValidationError(f"文件太大了（{uploaded.size / 1024 / 1024:.2f}MB），最大允许 2MB。")
    suffix = Path(uploaded.name).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        raise forms.ValidationError(f"不支持 {suffix or '无扩展名'} 类型的文件。")
    return uploaded
```

大小由 `uploaded.size` 给出，扩展名用 `pathlib.Path` 取后缀并转小写，白名单放在模块常量 `ALLOWED_UPLOAD_EXTENSIONS` 里。白名单比黑名单安全，但也要知道它只防「扩展名不符」，不防伪造内容的文件；真实项目通常还要校验 MIME、扫描病毒、把上传目录放在无法执行脚本的位置。

`ImageField` 比普通文件字段多一层校验：它要求 Pillow 验证文件确实是图片，`UserForm.avatar` 和 `PostForm.cover` 都靠它。上传后的文件存放在 `MEDIA_ROOT` 下，数据库只存相对路径，模板里用 `{{ user.avatar.url }}` 得到访问地址。

### PRG 模式

PRG 是 Post/Redirect/Get 的缩写：表单 POST 成功后，不要直接渲染页面，而是重定向到一个 GET 页面。`/lab/form/` 的视图是标准实现：

```python
if request.method == "POST":
    form = FeedbackForm(request.POST)
    if form.is_valid():
        feedback = form.save()
        messages.success(request, f"反馈已保存（id={feedback.pk}）！")
        return redirect("core:lab_form")
    messages.error(request, "表单校验没有通过，请看下方红色提示。")
else:
    form = FeedbackForm()
return render(request, "lab/form.html", {"form": form, "recent": ..., "is_bound": form.is_bound})
```

为什么必须重定向？如果 POST 成功后直接 `render` 成功页，用户按 F5 刷新时浏览器会重新提交同一份 POST 数据，表单可能被重复保存，浏览器还会弹出「确认重新提交」的提示。重定向后地址栏变成 GET 请求，刷新只是重新加载页面，不会重复写库；配合 `messages` 框架，提示只显示一次。

注意校验失败时不能重定向，必须带着 `form`（含错误信息）和用户输入重新渲染，否则错误会丢失。这是 PRG 的边界：成功重定向，失败原地渲染。

> 提示：AJAX 表单（如博客点赞）不适用 PRG，它直接返回 `JsonResponse`，由前端局部更新界面；`post_like` 视图就同时兼容 AJAX 和普通表单提交两种方式。

## 源码位置与逐段解析

- `core/forms.py`：`FeedbackForm`（ModelForm）和 `UploadForm`（Form）。
- `accounts/forms.py`：`RegisterForm`、`UserForm`、`ProfileForm`。
- `blog/forms.py`：`PostForm`、`CommentForm`。
- `core/views.py`：`lab_form` 的 PRG 流程，`lab_upload` 的文件存储。
- `accounts/views.py`：`ProfileView.post` 同时处理两个表单。
- `templates/lab/form.html`：表单渲染、错误展示、PRG 说明。
- `templates/partials/form_field.html`：字段通用渲染片段。
- `templates/blog/post_form.html`：带文件上传的真实表单。

`FeedbackForm` 是 ModelForm 的完整示范，字段、widget、两层校验都在里面：

```python
class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["name", "email", "rating", "message"]
        widgets = {
            "message": forms.Textarea(attrs={"rows": 5, "placeholder": "说说你希望项目补充什么内容……"}),
            "rating": forms.RadioSelect,
        }

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("反馈内容至少 10 个字，这样才方便我们理解问题。")
        return message

    def clean(self):
        cleaned_data = super().clean()
        rating = cleaned_data.get("rating")
        email = cleaned_data.get("email")
        if rating and rating <= 2 and not email:
            self.add_error("email", "评分较低时请留下邮箱，方便我们回访。")
        return cleaned_data
```

逐点说明：`fields` 只列了用户能填的四个字段，`is_handled` 和 `created_at` 由后台/自动处理；`widgets` 里 `RadioSelect` 是类，不是实例，Django 会自己实例化；`clean_message` 返回处理后的值，后续保存用的是它；`clean()` 先调用父类，否则会丢掉模型层面的校验结果；`rating and rating <= 2` 先判空再比较，避免 `None <= 2` 报错；`add_error` 之后仍然返回 `cleaned_data`，这是约定写法。

`UploadForm` 演示普通 Form 和自定义文件校验：

```python
class UploadForm(forms.Form):
    file = forms.FileField(label="选择文件", help_text="支持图片、文本、Markdown、PDF、ZIP，最大 2MB")
    description = forms.CharField(label="文件说明", max_length=100, required=False)
```

逐点说明：`FileField` 的必填性由 `required` 控制，默认必填；`description` 是选填的短文本；这里的字段完全不依赖数据库，所以用 `forms.Form` 就够了；真正的存储动作在视图里做，表单只负责校验。

`RegisterForm` 展示了「在 ModelForm 上追加字段并覆盖保存」：

```python
class RegisterForm(UserCreationForm):
    email = forms.EmailField(label="邮箱", required=True)
    nickname = forms.CharField(label="昵称", required=False, max_length=50)
    agreement = forms.BooleanField(label="我已阅读并同意《学习守则》", required=True,
                                   error_messages={"required": "需要先同意学习守则才能注册。"})

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "nickname")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("这个邮箱已经注册过了，试试直接登录。")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.nickname = self.cleaned_data.get("nickname", "")
        if commit:
            user.save()
        return user
```

逐点说明：`UserCreationForm` 自带 `username`、`password1`、`password2` 和两次密码一致性校验；`Meta` 继承 `UserCreationForm.Meta` 再补字段，避免重复写配置；`clean_email` 手动做唯一性校验，因为内置用户模型的 `email` 没有 `unique=True`；`save(commit=False)` 后补字段，`commit` 为真才落库，`CreateView` 会自动处理这一步。

`/lab/form/` 的模板把字段渲染和 PRG 讲在一起：

```django
<form method="post" class="form-card">
  {% csrf_token %}
  {{ form.non_field_errors }}
  {% include "partials/form_field.html" with field=form.name %}
  {% include "partials/form_field.html" with field=form.email %}
  {% include "partials/form_field.html" with field=form.rating %}
  {% include "partials/form_field.html" with field=form.message %}
  <button class="btn btn-primary" type="submit">提交反馈</button>
</form>
```

逐点说明：`{% csrf_token %}` 必须放在 form 内；`form.non_field_errors` 渲染跨字段错误，本例中通常为空；四个字段用同一个片段渲染，label、控件、help_text、错误一次到位；`is_bound` 变量来自视图，用来提示「这是 POST 后的绑定表单还是首次打开的未绑定表单」。

`lab_upload` 视图演示文件从表单到磁盘的完整路径：

```python
storage = FileSystemStorage(
    location=settings.MEDIA_ROOT / "uploads",
    base_url=f"/{settings.MEDIA_URL.strip('/')}/uploads/",
)
if request.method == "POST":
    form = UploadForm(request.POST, request.FILES)
    if form.is_valid():
        uploaded = form.cleaned_data["file"]
        safe_name = f"{timezone.localtime():%Y%m%d%H%M%S}_{uploaded.name}"
        saved_name = storage.save(safe_name, uploaded)
        messages.success(request, f"上传成功：{saved_name}（{uploaded.size / 1024:.1f} KB）")
        return redirect("core:lab_upload")
```

逐点说明：`FileSystemStorage` 指定存储目录和访问前缀，`location` 是磁盘路径，`base_url` 是 URL 前缀；`request.FILES` 必须在表单构造时传入，否则 `cleaned_data["file"]` 拿不到文件；保存时给文件名加时间戳前缀，降低重名概率；成功后重定向，刷新不会重复上传；页面下方读取目录内容并生成访问链接。

`ProfileView.post` 是「一页两表单」的案例：

```python
user_form = UserForm(request.POST, request.FILES, instance=user)
profile_form = ProfileForm(request.POST, instance=profile)
if user_form.is_valid() and profile_form.is_valid():
    user_form.save()
    profile_form.save()
    messages.success(request, "资料已更新。")
    return redirect("accounts:profile")
return self.render_to_response(self.get_context_data(user_form=user_form, profile_form=profile_form))
```

逐点说明：两个表单都要传 `instance`，才会走更新而不是新建；头像字段依赖 `request.FILES`，漏传会导致「没有选择文件」；`and` 短路求值意味着第一个表单无效时第二个不会校验；失败时会重新渲染页面并保留用户输入；两次保存没有包事务，是一个可以改进的点。

## 动手练习

1. 打开 `/lab/form/`，依次提交三种数据：内容少于 10 字、评分 2 星但不填邮箱、完全合法。前两次预期看到字段下方红色错误（分别出现在 message 和 email 上）和顶部汇总提示；第三次预期页面重定向回 `/lab/form/`，顶部绿色提示带反馈 id，右侧「最近 5 条反馈」出现新记录且刷新不会重复。
2. 打开 `/lab/upload/`，先上传一个大于 2MB 的文件，预期提示「文件太大了」；再上传一个 `.exe` 文件，预期提示「不支持 .exe 类型」；最后上传一张小图片，预期提示上传成功并出现下载链接。检查项目根目录 `media/uploads/` 下是否多出带时间戳前缀的文件。
3. 用 student 登录后访问 `/blog/new/`，先只填标题和少于 20 字的正文提交，记录 `title`、`content` 两个字段的错误；再选择「已发布」并把正文写到 20 到 50 字之间，预期 `content` 上再出现一条「发布至少 50 字」的跨字段错误；最后把正文补足 50 字以上或改存草稿，保存后访问 `/blog/mine/` 确认文章存在、`/blog/` 列表里看不到草稿（草稿仅作者可见）。本题只操作页面，不改源码。
4. 访问 `/accounts/profile/`，修改昵称、上传头像、把生日改成某个日期，提交后刷新页面确认数据持久化；观察生日输入框是不是浏览器的日期选择器（`DateInput(attrs={"type": "date"})` 的效果），并在页面源码里找到表单的 `enctype="multipart/form-data"`。
5. 在 shell 里直接测试表单校验：`from core.forms import FeedbackForm`，构造 `FeedbackForm(data={"name": "测试", "rating": 2, "message": "太短"})`，打印 `is_valid()`、`errors`、`cleaned_data`；再把 message 改成 10 字以上、email 留空，观察错误变化。这个练习不需要启动服务器，能快速理解服务端校验与 `cleaned_data`。

## 自测题

1. `Form` 和 `ModelForm` 的本质区别是什么？什么场景适合用普通 `Form`？为什么 `Meta.fields` 不应该随手写 `"__all__"`？
2. `is_bound` 表示什么？未绑定表单为什么 `is_valid()` 永远返回 `False`？GET 首次打开页面时表单处于什么状态？
3. `is_valid()` 内部大致做了哪几步？`cleaned_data` 什么时候才可信？为什么 `clean()` 里要用 `.get()` 而不是直接下标？
4. `clean_<field>` 和 `clean()` 分别处理什么规则？两者的错误分别挂在哪里？`add_error` 的第一个参数有什么作用？
5. `ModelForm` 的 `instance` 参数有什么用？`save(commit=False)` 与 `save()` 有什么区别？多对多字段在 `commit=False` 时怎么保存？
6. 表单错误在模板里怎么显示？`field.errors` 和 `form.non_field_errors` 分别对应什么错误？`partials/form_field.html` 依赖哪些字段属性？
7. 文件上传为什么必须写 `enctype="multipart/form-data"`？视图要传哪个参数才能拿到文件？为什么服务端还要校验大小和类型？
8. PRG 模式解决什么问题？为什么成功要重定向、失败不能重定向？缺失 `{% csrf_token %}` 的 POST 会发生什么，测试客户端默认会校验 CSRF 吗？
