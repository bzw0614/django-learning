"""自定义中间件：理解 Django 请求/响应生命周期（详见 docs/10）。

中间件链的调用顺序：
    request  ->  M1.before  ->  M2.before  ->  view
    response <-  M1.after   <-  M2.after   <-  view

本项目注册了两个中间件（config/settings/base.py 的 MIDDLEWARE）：
1. RequestTimingMiddleware：给每个响应加 X-Response-Time-Ms 响应头，并初始化日志列表；
2. LabVisitMiddleware：只在访问 /lab/ 时写 VisitLog，演示「响应返回之后」的逻辑。
"""

import time

from .models import VisitLog


class RequestTimingMiddleware:
    """统计请求耗时，写入响应头，顺便初始化演示用的 request.demo_mw_log。"""

    def __init__(self, get_response):
        # 每个进程启动时调用一次，用来保存下一个中间件/视图的引用
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        request.demo_mw_log = ["① RequestTimingMiddleware：请求进入，开始计时"]

        response = self.get_response(request)  # 交给下一层中间件或视图

        elapsed_ms = (time.perf_counter() - start) * 1000
        response["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
        response["X-Demo-Middleware"] = "RequestTimingMiddleware"
        return response


class LabVisitMiddleware:
    """只在 /lab/ 路径下记录访问日志，演示 process_response 阶段的副作用。

    耗时由本中间件自己计时，而不是去读 RequestTimingMiddleware 写的响应头：
    RequestTimingMiddleware 在列表里更靠前，响应阶段更晚执行，
    此时它的响应头还没写进去，读到的会是 None（中间件顺序的经典陷阱）。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        log = getattr(request, "demo_mw_log", None)
        if log is not None and request.path.startswith("/lab/"):
            log.append("② LabVisitMiddleware：请求阶段只做标记，不查数据库")

        response = self.get_response(request)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        if request.path.startswith("/lab/"):
            try:
                VisitLog.objects.create(
                    path=request.path[:255],
                    method=request.method,
                    status_code=response.status_code,
                    duration_ms=duration_ms,
                )
                if log is not None:
                    log.append("③ LabVisitMiddleware：响应返回后写入 VisitLog 表")
            except Exception as exc:  # 数据库未迁移时不阻断页面渲染
                if log is not None:
                    log.append(f"③ 写入 VisitLog 失败：{type(exc).__name__}: {exc}")

        return response
