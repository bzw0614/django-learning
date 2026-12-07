"""极简 .env 加载器（不依赖 python-dotenv）。

为什么自己写？
- 学习项目希望零额外依赖，同时展示「配置与代码分离」的工程实践；
- 真实项目常用 `django-environ` / `python-dotenv`，原理与下面完全一致：
  在 Django settings 被导入之前，把 .env 文件里的键值写进 os.environ。

使用方式：
    from config.env import env_bool, env_int, env_list, env_str, load_env_file
    load_env_file()          # 通常在 settings/base.py 顶部调用
    DEBUG = env_bool("DJANGO_DEBUG", default=False)

规则：
- 已存在的真实环境变量优先级更高（os.environ.setdefault），方便 CI/服务器覆盖；
- 支持 `# 注释`、空行、`KEY=VALUE`，值两侧的成对引号会被去掉。
"""

from __future__ import annotations

import os
from pathlib import Path

# config/env.py -> config -> 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


def load_env_file(path: str | Path | None = None) -> None:
    """把 .env 文件读进 os.environ（不覆盖已存在的同名变量）。"""
    env_path = Path(path) if path else DEFAULT_ENV_FILE
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)


def env_str(name: str, default: str = "") -> str:
    """读取字符串配置，缺省时返回 default。"""
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    """读取布尔配置：1/true/yes/on 视为 True。"""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int = 0) -> int:
    """读取整数配置，非法值回退到 default。"""
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: list[str] | None = None) -> list[str]:
    """读取逗号分隔的列表配置，例如 DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost"""
    value = os.environ.get(name)
    if not value:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]
