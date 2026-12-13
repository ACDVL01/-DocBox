"""PDF 合并的核心算法。

调用 pdfcpu merge。注意 pdfcpu 的语法是 `merge 输出 输入...`，
输出文件写在最前面，和直觉相反。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters.pdfcpu import PdfcpuAdapter
from app.core.logger import get_logger
from app.core.paths import unique_path
from app.core.cancel import CancelToken

log = get_logger("pdf.merge")


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
) -> list[Path]:
    """按文件列表顺序合并所有 PDF，返回写出的单个文件。

    pdfcpu 是一次性合并全部文件，没有逐文件进度，
    所以进度只在开始和结束各上报一次；取消通过终止子进程实现。
    """
    if len(files) < 2:
        raise ValueError("PDF 合并至少需要 2 个文件")

    tool = PdfcpuAdapter()
    tool.require()

    progress(5, "准备合并…")

    dst = unique_path(out_dir / "合并结果.pdf")
    progress(15, f"正在合并 {len(files)} 个 PDF…")

    tool.run_checked(tool.merge_args(dst, files), token=token)

    progress(100, "合并完成")
    log.info("合并 %d 个文件 → %s", len(files), dst)
    return [dst]
