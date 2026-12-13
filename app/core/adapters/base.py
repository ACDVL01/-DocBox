"""外部工具适配基类。

整合路线的核心工作量不在算法，而在把十几个不同工具统一成一套接口。
每个外部 exe 都要单独封装，原因有三：

1. 探测方式不同 —— 放在 bin/ 还是系统 PATH，版本号怎么拿
2. 参数格式不同 —— 有的用 -flag，有的用子命令
3. 进度与错误输出不同 —— 有的写 stderr，有的写 stdout，格式各异

子类只需实现 build_args() 和可选的 parse_progress()。
"""
from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import bin_dir

log = get_logger("adapters")

# Windows 下不要为每个子进程弹控制台窗口
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ToolNotFound(RuntimeError):
    """外部工具未就位。"""


@dataclass
class ToolInfo:
    name: str
    available: bool
    path: str = ""
    version: str = ""
    detail: str = ""


@dataclass
class ToolResult:
    returncode: int
    output: str  # stdout 与 stderr 合并后的完整输出
    args: list[str] = field(default_factory=list)
    elapsed: float = 0.0

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    def tail(self, lines: int = 12) -> str:
        """只取最后几行，用于在界面上展示错误原因。"""
        parts = self.output.splitlines()
        return "\n".join(parts[-lines:]) if parts else "(无输出)"


class ToolAdapter:
    """外部命令行工具的统一封装。"""

    name: str = ""
    exe_names: Sequence[str] = ()
    version_args: Sequence[str] = ("--version",)
    # 合并 stdout/stderr 读单一管道：简单且不会死锁。
    # 代价是拿不到严格的流分离，但这些工具的进度和报错本来都混着写。
    install_hint: str = ""

    def __init__(self, search_dir: Path | None = None, *, use_path: bool = True) -> None:
        self.search_dir = search_dir or bin_dir()
        # 测试里需要确定性地模拟「工具未安装」，此时应关掉 PATH 回退
        self.use_path = use_path

    # ---------- 探测 ----------
    def locate(self) -> Path | None:
        """先找 bin/ 目录，再退回系统 PATH。"""
        for exe in self.exe_names:
            candidate = self.search_dir / exe
            if candidate.is_file():
                return candidate
        if not self.use_path:
            return None
        for exe in self.exe_names:
            found = shutil.which(exe)
            if found:
                return Path(found)
        return None

    def probe(self) -> ToolInfo:
        exe = self.locate()
        if exe is None:
            return ToolInfo(
                name=self.name,
                available=False,
                detail=f"未找到 {self.exe_names[0]}。{self.install_hint}",
            )
        try:
            result = self.run(self.version_args, timeout=15)
            first_line = result.output.strip().splitlines()
            version = first_line[0].strip() if first_line else "(版本未知)"
        except Exception as exc:  # 探测失败不等于不可用，但要如实报告
            return ToolInfo(
                name=self.name,
                available=True,
                path=str(exe),
                version="(探测失败)",
                detail=str(exc),
            )
        return ToolInfo(name=self.name, available=True, path=str(exe), version=version)

    def require(self) -> Path:
        """确保工具可用，否则抛带中文说明的异常。"""
        exe = self.locate()
        if exe is None:
            raise ToolNotFound(
                f"未检测到 {self.name}。\n"
                f"请把 {self.exe_names[0]} 放到：{self.search_dir}\n"
                f"{self.install_hint}"
            )
        return exe

    # ---------- 执行 ----------
    def run(
        self,
        args: Iterable[str],
        *,
        token: CancelToken | None = None,
        on_line: Callable[[str], None] | None = None,
        timeout: float | None = None,
    ) -> ToolResult:
        exe = self.require()
        cmd = [str(exe), *[str(a) for a in args]]
        log.debug("执行：%s", " ".join(f'"{c}"' if " " in c else c for c in cmd))

        started = time.perf_counter()
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            encoding="utf-8",
            errors="replace",
            creationflags=_NO_WINDOW,
        )

        lines: list[str] = []
        cancelled = False
        try:
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                lines.append(line)
                if on_line is not None:
                    on_line(line)
                if token is not None and token.cancelled:
                    cancelled = True
                    proc.terminate()
                    break
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise RuntimeError(f"{self.name} 执行超时（{timeout}s）")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        elapsed = time.perf_counter() - started
        if cancelled:
            raise InterruptedError(f"{self.name} 已取消")

        result = ToolResult(
            returncode=proc.returncode or 0,
            output="\n".join(lines),
            args=cmd,
            elapsed=elapsed,
        )
        log.debug("%s 退出码 %d，耗时 %.2fs", self.name, result.returncode, elapsed)
        return result

    def run_checked(
        self,
        args: Iterable[str],
        *,
        token: CancelToken | None = None,
        on_line: Callable[[str], None] | None = None,
        timeout: float | None = None,
    ) -> ToolResult:
        """执行并在失败时抛异常，异常信息带上工具输出的末尾几行。"""
        result = self.run(args, token=token, on_line=on_line, timeout=timeout)
        if not result.ok:
            raise RuntimeError(
                f"{self.name} 执行失败（退出码 {result.returncode}）\n{result.tail()}"
            )
        return result

    # ---------- 子类扩展点 ----------
    def parse_progress(self, line: str) -> int | None:
        """从一行输出里解析出进度百分比。解析不出返回 None。"""
        return None
