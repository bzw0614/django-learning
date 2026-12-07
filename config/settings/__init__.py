"""分层配置包。

- base.py：所有环境共享的配置（应用、中间件、模板、数据库、DRF、日志……）
- dev.py：本地开发（DEBUG=True、控制台邮件、调试工具）
- prod.py：生产部署（DEBUG=False、安全加固、环境变量读取密钥）

入口：
- `python manage.py ...`           -> config.settings.dev
- `config/wsgi.py` / `asgi.py`     -> config.settings.prod（可用环境变量覆盖）

注意：本文件只放说明，不要在这里 import 任何 settings，避免导入顺序混乱。
"""
