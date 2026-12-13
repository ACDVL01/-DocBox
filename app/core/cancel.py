"""取消令牌。

单独成文件且不 import PySide6：这样 core.py 用到它时不会把界面库拖进来，
算法可以在无图形环境（CI、命令行、单元测试）里独立运行。
"""
from __future__ import annotations


class CancelToken:
    """取消令牌。core.py 的循环里应定期检查 cancelled。"""

    __slots__ = ("_cancelled",)

    def __init__(self) -> None:
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    @property
    def cancelled(self) -> bool:
        return self._cancelled
