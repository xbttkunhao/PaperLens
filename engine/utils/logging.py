"""日志配置：文件 + 控制台，支持轮转。

用法：
    from engine.utils.logging import setup_logging
    setup_logging("logs/app.log")

说明：
- 幂等：每个进程只配置一次（已存在文件 handler 则跳过）。
- 后端与前端是独立进程，各自调用 setup_logging 写到不同文件。
- 日志文件路径的父目录会自动创建。
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
_LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_MAX_BYTES = 5 * 1024 * 1024  # 5MB
_BACKUP_COUNT = 3


# 每个进程只配置一次（模块级标志；不检查 root.handlers，避免被
# Streamlit 等框架自带的 RotatingFileHandler 误判为"已配置"）
_configured = False


def setup_logging(
    log_file: str | Path = "logs/app.log",
    level: int = logging.INFO,
) -> None:
    """配置根 logger：写文件（轮转）+ 控制台。

    幂等：每个进程首次调用生效，之后调用为 no-op。
    后端与前端是独立进程，各自调用 setup_logging 写到不同文件。
    """
    global _configured
    if _configured:
        return
    _configured = True

    root = logging.getLogger()
    root.setLevel(level)

    path = Path(log_file)
    path.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(_LOG_FORMAT, _LOG_DATE_FORMAT)

    # 文件 handler（轮转）
    fh = RotatingFileHandler(path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # 控制台 handler
    sh = logging.StreamHandler()
    sh.setLevel(level)
    sh.setFormatter(fmt)
    root.addHandler(sh)
