"""后台任务执行。

图片和 PDF 处理动辄几秒到几分钟，必须放子线程，否则界面卡死。
这是「能不能打磨精细」的分水岭。

用法：
    runner = TaskRunner()
    task = Task(op.func, files, out_dir, params)
    task.signals.progress.connect(...)
    runner.submit(task)
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from app.core.cancel import CancelToken
from app.core.logger import get_logger

log = get_logger("worker")

# 向后兼容：其他模块历史上从 worker 导入 CancelToken
__all__ = ["CancelToken", "Task", "TaskResult", "TaskRunner", "TaskSignals"]


@dataclass
class TaskResult:
    """任务完成后的结果汇总。"""

    outputs: list[Path] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    elapsed: float = 0.0


class TaskSignals(QObject):
    """QRunnable 不是 QObject，信号必须挂在单独的 QObject 上。"""

    started = Signal()
    progress = Signal(int, str)  # 百分比, 说明
    finished = Signal(object)  # TaskResult
    failed = Signal(str)


class Task(QRunnable):
    """一次批处理任务。"""

    def __init__(
        self,
        func: Callable,
        files: list[Path],
        out_dir: Path,
        params: dict[str, Any],
    ) -> None:
        super().__init__()
        self.func = func
        self.files = files
        self.out_dir = out_dir
        self.params = params
        self.signals = TaskSignals()
        self.token = CancelToken()

    def cancel(self) -> None:
        self.token.cancel()

    def _report(self, percent: int, message: str = "") -> None:
        self.signals.progress.emit(max(0, min(100, int(percent))), message)

    def run(self) -> None:
        started_at = time.perf_counter()
        self.signals.started.emit()
        log.info("任务开始：%s，%d 个文件", self.func.__module__, len(self.files))
        try:
            outputs = self.func(
                self.files,
                self.out_dir,
                progress=self._report,
                token=self.token,
                **self.params,
            )
            elapsed = time.perf_counter() - started_at
            if self.token.cancelled:
                log.info("任务被用户取消，耗时 %.2fs", elapsed)
                self.signals.failed.emit("已取消")
                return
            result = TaskResult(outputs=list(outputs or []), elapsed=elapsed)
            log.info("任务完成：产出 %d 个文件，耗时 %.2fs", len(result.outputs), elapsed)
            self.signals.finished.emit(result)
        except Exception as exc:
            log.exception("任务失败")
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class TaskRunner:
    """线程池封装。默认线程数 = CPU 核数 - 1，给界面留一个核。"""

    def __init__(self, max_threads: int | None = None) -> None:
        self.pool = QThreadPool()
        if max_threads is None:
            max_threads = max(1, (os.cpu_count() or 4) - 1)
        self.pool.setMaxThreadCount(max_threads)
        self._tasks: list[Task] = []
        log.info("任务线程池启动，线程数 %d", max_threads)

    def submit(self, task: Task) -> None:
        self._tasks.append(task)
        task.signals.finished.connect(lambda _r, t=task: self._release(t))
        task.signals.failed.connect(lambda _m, t=task: self._release(t))
        self.pool.start(task)

    def _release(self, task: Task) -> None:
        if task in self._tasks:
            self._tasks.remove(task)

    @property
    def busy(self) -> bool:
        return bool(self._tasks)

    def cancel_all(self) -> None:
        for task in list(self._tasks):
            task.cancel()

    def wait(self, msecs: int = 5000) -> bool:
        return self.pool.waitForDone(msecs)
