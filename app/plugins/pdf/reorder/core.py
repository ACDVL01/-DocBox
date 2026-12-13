"""PDF 页面排序的核心算法。

调用 pdfcpu collect。这个命令的语义是「按我给的顺序重建页面」，
页码出现的先后就是输出的先后，所以可以直接用来做重排和倒序。

注意 pdfcpu 不支持倒序区间：它把 "10-1" 解析成「第10页到第1页」的范围，
起止倒置结果是空集，会报 "no page selected"。本模块做了展开处理。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from app.core.adapters import PdfcpuAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("pdf.reorder")

# 匹配 "10-1" 这种起止倒置的区间
_DESCENDING = re.compile(r"^(\d+)-(\d+)$")


def expand_descending(selection: str) -> str:
    """把倒序区间展开成显式降序页码列表。

    pdfcpu 不支持倒序区间：它把 "10-1" 解析成「第10页到第1页」的范围，
    起止倒置结果是空集，会报 "no page selected"。

    所以这里把 10-1 展开成 10,9,8,...,1。升序区间（如 1-5）和
    「到末页」写法（如 10-、l-3-）保持原样交给 pdfcpu 处理。

    跨度超过 5000 页的写法原样返回，交给 pdfcpu 报错。
    """
    parts: list[str] = []
    changed = False

    for token in selection.split(","):
        match = _DESCENDING.match(token)
        if not match:
            parts.append(token)
            continue

        start, end = int(match.group(1)), int(match.group(2))
        if start <= end or start - end > 5000:
            # 升序区间或跨度过大，交给 pdfcpu 自己处理
            parts.append(token)
            continue

        parts.extend(str(page) for page in range(start, end - 1, -1))
        changed = True

    result = ",".join(parts)
    if changed:
        log.info("倒序区间已展开：%s → %s", selection, result)
    return result


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    order: str = "",
) -> list[Path]:
    """按指定顺序重排页面。返回实际写出的文件列表。

    order 必填，页码从 1 开始。例："3,1,2" 表示新顺序是 原第3页、原第1页、原第2页。
    支持倒序区间："10-1" 会被自动展开成 10,9,8,...,1。
    同一个页码可以重复出现，重复就会重复输出那一页。
    """
    if not files:
        return []

    tool = PdfcpuAdapter()
    tool.require()
    selection = PdfcpuAdapter.normalize_selection(order, required=True)
    selection = expand_descending(selection)

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"重排 {src.name}")

        dst = unique_path(out_dir / f"{src.stem}_reordered.pdf")
        args = ["collect", "--pages", selection, str(src), str(dst)]

        try:
            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("重排 %s 失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 重排失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        outputs.append(dst)
        progress(index * 100 // total, f"{src.name} 已按 {selection} 重排")

    log.info("页面重排完成：%d/%d 个文件成功", len(outputs), total)
    return outputs
