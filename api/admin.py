"""api 应用没有自己的模型。

它只对 blog/accounts 的模型提供 REST 接口，所以这里不需要注册任何 Admin，
也不需要 from django.contrib import admin（避免出现未使用的导入）。
"""
