"""blog 表单：ModelForm 在真实业务中的样子。

- PostForm：编辑文章，tags 用 CheckboxSelectMultiple 提升可用性；
- CommentForm：只暴露 body 字段，post/author 由视图赋值（防止用户伪造）。
"""

from django import forms

from .models import Comment, Post


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ("title", "category", "tags", "cover", "excerpt", "content", "status")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "给文章起一个清楚的标题"}),
            "excerpt": forms.Textarea(
                attrs={"rows": 2, "placeholder": "选填，列表页展示的摘要；留空则截取正文"}
            ),
            "content": forms.Textarea(
                attrs={
                    "rows": 18,
                    "placeholder": "正文……（本项目用换行分段；你也可以把这里换成 Markdown 输入）",
                }
            ),
            "tags": forms.CheckboxSelectMultiple,
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 3:
            raise forms.ValidationError("标题至少 3 个字。")
        return title

    def clean_content(self):
        content = self.cleaned_data["content"].strip()
        if len(content) < 20:
            raise forms.ValidationError("正文至少 20 个字，先把想法写清楚再保存。")
        return content

    def clean(self):
        """跨字段校验：发布比草稿有更严格的要求。

        与 api/serializers.py 的 PostWriteSerializer.validate() 保持一致：
        草稿正文 ≥ 20 字即可，正式发布要求 ≥ 50 字。
        """
        cleaned_data = super().clean()
        content = cleaned_data.get("content", "")
        status_value = cleaned_data.get("status")
        if (
            status_value == Post.Status.PUBLISHED
            and content
            and len(content.strip()) < 50
        ):
            self.add_error(
                "content",
                "发布状态的文章正文至少 50 个字；可以先存为草稿继续补充。",
            )
        return cleaned_data


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("body",)
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 4, "placeholder": "友善地表达你的观点……"}
            )
        }
        labels = {"body": "评论内容"}

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if len(body) < 2:
            raise forms.ValidationError("评论太短了。")
        if len(body) > 500:
            raise forms.ValidationError("评论最多 500 个字符。")
        return body
