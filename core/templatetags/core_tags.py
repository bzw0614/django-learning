"""自定义模板标签与过滤器（详见 docs/03-模板系统.md）。

使用方法：在模板顶部 {% load core_tags %}。

包含：
- {% nav_active 'blog' %}     导航高亮
- {% query_string page=2 %}   保留其他查询参数、只替换指定参数
- {{ text|reading_time }}     阅读时长过滤器
- {{ html|markdown }}         把 Markdown 渲染成 HTML（文档中心使用）
"""

from django import template
from django.utils.safestring import mark_safe

from core.markdown_utils import render_markdown

register = template.Library()


@register.simple_tag(takes_context=True)
def nav_active(context, key: str) -> str:
    """根据当前 URL 命名空间/视图名，返回 "active" 用于导航高亮。

    takes_context=True 让标签可以拿到 request（由 context processor 注入）。
    """
    request = context.get("request")
    resolver_match = getattr(request, "resolver_match", None)
    if resolver_match is None:
        return ""

    namespace = resolver_match.namespace or ""
    url_name = resolver_match.url_name or ""

    if key == "home" and request.path == "/":
        return "active"
    if key == "lab" and namespace == "core" and url_name.startswith("lab"):
        return "active"
    if key in {"blog", "api", "accounts", "docs"}:
        return "active" if namespace == key else ""
    return ""


@register.simple_tag(takes_context=True)
def query_string(context, **kwargs) -> str:
    """在保留当前查询参数的基础上，替换/删除指定参数。

    例：分页时只改 page，不丢 search、category 等条件：
        <a href="?{% query_string page=2 %}">
    """
    request = context.get("request")
    params = request.GET.copy() if request is not None else {}
    for key, value in kwargs.items():
        if value is None or value == "":
            params.pop(key, None)
        else:
            params[key] = value
    return params.urlencode() if hasattr(params, "urlencode") else ""


@register.filter
def reading_time(text: str) -> int:
    """按中文阅读速度约 400 字/分钟估算阅读时长（最少 1 分钟）。"""
    if not text:
        return 1
    return max(1, round(len(text) / 400))


@register.filter
def markdown(text: str) -> str:
    """Markdown -> 安全 HTML（已转义）。"""
    html_content, _toc = render_markdown(text or "")
    return mark_safe(html_content)
