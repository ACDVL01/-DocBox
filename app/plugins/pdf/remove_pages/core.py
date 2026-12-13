"""PDF 删除页面的核心算法。

调用 pdfcpu pages remove。注意这个命令的 -p 是必填的，
且语义是「要删掉的页」，不是「要保留的页」。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import PdfcpuAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("pdf.remove_pages")


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    pages: str = "",
) -> list[Path]:
    """批量删除指定页。返回实际写出的文件列表。

    pages 必填，页码从 1 开始，例如 "2,4-6" 表示删第 2、4、5、6 页。
    """
    if not files:
        return []

    tool = PdfcpuAdapter()
    tool.require()
    selection = PdfcpuAdapter.normalize_selection(pages, required=True)

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"处理 {src.name}")

        # 先查页数，避免用户把整份文档删空
        try:
            count = tool.page_count(src)
        except Exception as exc:
            log.error("读取 %s 页数失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 读取失败，已跳过")
            continue

        dst = unique_path(out_dir / f"{src.stem}_removed.pdf")
        args = ["pages", "remove", "--pages", selection, str(src), str(dst)]

        try:
            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("删除 %s 的页面失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 处理失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        # 删完再查一次页数，确认没有把文档删成空壳
        try:
            remaining = tool.page_count(dst)
        except Exception:
            remaining = -1

        if remaining == 0:
            dst.unlink(missing_ok=True)
            progress(
                index * 100 // total,
                f"{src.name} 共 {count} 页，删除后没有剩余页面，已跳过",
            )
            continue

        outputs.append(dst)
        if remaining > 0:
            progress(
                index * 100 // total,
                f"{src.name} {count} 页 → {remaining} 页（删了 {count - remaining} 页）",
            )
        else:
            progress(index * 100 // total, f"{src.name} 处理完成")

    log.info("删页完成：%d/%d 个文件成功", len(outputs), total)
    return outputs
