"""统一日志。

日志写到 <app_root>/logs/toolbox.log，滚动保留 3 份，每份 2MB。
界面上出问题又复现不了时，让用户把这个文件发过来是最快的定位方式。
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.core.paths import app_root

_configured = False


def setup_logging() -> None:
    global _configured
    if _configured:
        return

    log_dir = app_root() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)-7s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_dir / "toolbox.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.setLevel(logging.DEBUG)

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.setLevel(logging.INFO)

    root = logging.getLogger("toolbox")
    root.setLevel(logging.DEBUG)
    root.addHandler(file_handler)
    root.addHandler(console)
    root.propagate = False

    _configured = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"toolbox.{name}")
