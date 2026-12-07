from django.contrib import admin

# api 应用没有自己的模型：它只对 blog/accounts 的模型提供 REST 接口，
# 所以这里不需要注册任何 Admin。
