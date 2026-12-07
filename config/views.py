import json

from django.http import JsonResponse

def get_users(request):
    name = request.GET.get("username","游客")
    try:
        age = int(request.GET.get("age",0))
    except ValueError as e:
        return JsonResponse({
            "code":400,
            "message":"年龄必须是整数"
        })
    if age < 18:
        return JsonResponse({
            "code":400,
            "message":"未满18岁"
        })
    return JsonResponse({
        "code": 200,
        "username": name,
        "age": age
    })

def register(request):
    if request.method != "POST":
        return JsonResponse({
            "code": 405,
            "message": "请求方法不允许"
        }, status=405)

    data = json.loads(request.body)

    username = data.get("username")
    password = data.get("password")
    age = data.get("age")

    return JsonResponse({
        "code": 200,
        "message": "注册成功",
        "data": {
            "username": username,
            "age": age
        }
    })