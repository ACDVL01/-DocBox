"""PDF 拆分的核心算法。

调用 pdfcpu split，三种模式：
    span     每 N 页一份（N=1 即每页一个文件）
    bookmark 按书签拆分（源文件必须含目录）
    page     在指定页码之前断开

pdfcpu 的 split 是「写入目录」语义，会生成 xxx_1.pdf、xxx_2.pdf……
所以输出要放进独立子目录，跑完再把新增文件收拢回来。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import PdfcpuAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.plugins.pdf import common

log = get_logger("pdf.split")


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    mode: str = "每 N 页一份",
    span: int = 1,
    break_pages: str = "",
) -> list[Path]:
    """批量拆分。返回拆分出的全部文件。

    被取消时返回已完成的部分。单个文件失败不影响整批。
    """
    if not files:
        return []

    tool = PdfcpuAdapter()
    tool.require()

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"拆分 {src.name}")

        # 每个源文件一个独立子目录，避免同名输出互相覆盖
        target_dir = common.fresh_subdir(out_dir, f"{src.stem}_拆分")
        before = common.snapshot(target_dir)

        try:
            if mode == "按书签拆分":
                args = tool.split_by_bookmark_args(src, target_dir)
            elif mode == "在指定页之前断开":
                pages = _parse_break_pages(break_pages)
                if not pages:
                    raise ValueError("断开位置不能为空，例如 5,10 表示在第 5、10 页之前各断一次")
                args = tool.split_at_pages_args(src, target_dir, pages)
            else:
                args = tool.split_args(src, target_dir, max(1, span))

            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("拆分 %s 失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 拆分失败，已跳过")
            # 失败时清掉可能残留的空目录
            if not any(target_dir.iterdir()):
                target_dir.rmdir()
            continue

        produced = common.collect_new(target_dir, before)
        outputs.extend(produced)
        progress(
            index * 100 // total,
            f"{src.name} → 拆成 {len(produced)} 个文件",
        )

    log.info("拆分完成：%d 个源文件共产出 %d 个文件", total, len(outputs))
    return outputs


def _parse_break_pages(text: str) -> list[int]:
    """把 "5,10" 解析成 [5, 10]。只接受正整数，页码从 1 开始。"""
    cleaned = "".join(text.split())
    if not cleaned:
        return []
    pages: list[int] = []
    for part in cleaned.split(","):
        if not part.isdigit():
            raise ValueError(f"断开位置 {part!r} 不是正整数页码")
        page = int(part)
        if page < 2:
            # 第 1 页之前断开没有意义（那等于不拆）
            continue
        pages.append(page)
    return sorted(set(pages))
