"""把 docs/ 目录下的 Markdown 渲染成网页。

为什么不用第三方库？
- 学习项目保持零额外依赖；
- 这个极小实现足够覆盖课程文档用到的语法：标题、段落、列表、引用、
  代码块、行内代码、粗体/斜体、链接、分隔线。

安全提示：
- **先** 对原始文本做 HTML 转义，再拼接标签，避免文档里的尖括号被当成 HTML；
- 文档是本地可信内容，但「先转义再渲染」是处理任何富文本的好习惯
  （用户提交的富文本绝不可以这样直接拼 HTML，应使用专门的清洗库）。
"""

from __future__ import annotations

import html
import re

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE_RE = re.compile(r"^```(\w*)\s*$")
UL_RE = re.compile(r"^[-*]\s+(.*)$")
OL_RE = re.compile(r"^\d+[.)]\s+(.*)$")
QUOTE_RE = re.compile(r"^>\s?(.*)$")
HR_RE = re.compile(r"^(\*{3,}|-{3,}|_{3,})$")
# 行内链接：[文本](地址)
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
SAFE_URL_PREFIXES = ("http://", "https://", "/", "#", "mailto:")


def _slugify_heading(text: str, used: set[str]) -> str:
    slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", text).strip("-").lower() or "section"
    base, index = slug, 2
    while slug in used:
        slug = f"{base}-{index}"
        index += 1
    used.add(slug)
    return slug


def _inline(text: str) -> str:
    """行内语法：先转义，再替换；链接地址做白名单校验。

    quote=True 会把双引号转义成 &quot;，避免文档里的 URL 或普通文本
    破坏我们后续拼接的 HTML 属性（防御性编程，当前文档来源可信）。
    """
    text = html.escape(text, quote=True)

    def link_repl(match: re.Match) -> str:
        label, url = match.group(1), match.group(2)
        if url.startswith(SAFE_URL_PREFIXES):
            return f'<a href="{url}">{label}</a>'
        return label

    text = LINK_RE.sub(link_repl, text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def render_markdown(text: str) -> tuple[str, list[dict]]:
    """返回 (HTML 字符串, 目录列表[{level,id,title}])。"""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    toc: list[dict] = []
    used_slugs: set[str] = set()
    index = 0

    def is_block_start(line: str) -> bool:
        return bool(
            FENCE_RE.match(line.strip())
            or HEADING_RE.match(line)
            or UL_RE.match(line)
            or OL_RE.match(line)
            or QUOTE_RE.match(line)
            or HR_RE.match(line.strip())
        )

    while index < len(lines):
        line = lines[index]

        if not line.strip():
            index += 1
            continue

        # ---- 代码块 ----
        fence = FENCE_RE.match(line.strip())
        if fence:
            lang = fence.group(1)
            index += 1
            buffer: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                buffer.append(lines[index])
                index += 1
            index += 1  # 跳过结束的 ```
            code = html.escape("\n".join(buffer))
            css = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{css}>{code}</code></pre>")
            continue

        # ---- 标题 ----
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            anchor = _slugify_heading(title, used_slugs)
            toc.append({"level": level, "id": anchor, "title": title})
            out.append(f'<h{level} id="{anchor}">{_inline(title)}</h{level}>')
            index += 1
            continue

        # ---- 分隔线 ----
        if HR_RE.match(line.strip()):
            out.append("<hr>")
            index += 1
            continue

        # ---- 无序列表 ----
        if UL_RE.match(line):
            items = []
            while index < len(lines) and UL_RE.match(lines[index]):
                items.append(UL_RE.match(lines[index]).group(1))
                index += 1
            out.append("<ul>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ul>")
            continue

        # ---- 有序列表 ----
        if OL_RE.match(line):
            items = []
            while index < len(lines) and OL_RE.match(lines[index]):
                items.append(OL_RE.match(lines[index]).group(1))
                index += 1
            out.append("<ol>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ol>")
            continue

        # ---- 引用块 ----
        if QUOTE_RE.match(line):
            items = []
            while index < len(lines) and QUOTE_RE.match(lines[index]):
                items.append(QUOTE_RE.match(lines[index]).group(1))
                index += 1
            out.append("<blockquote><p>" + "<br>".join(_inline(i) for i in items) + "</p></blockquote>")
            continue

        # ---- 普通段落（合并连续行，Django 模板里用 <br> 换行）----
        paragraph = [line]
        index += 1
        while index < len(lines) and lines[index].strip() and not is_block_start(lines[index]):
            paragraph.append(lines[index])
            index += 1
        out.append("<p>" + "<br>".join(_inline(p) for p in paragraph) + "</p>")

    return "\n".join(out), toc
