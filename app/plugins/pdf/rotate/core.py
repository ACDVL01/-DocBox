"""PDF 旋转的核心算法。

调用 pdfcpu rotate。语法是 `pdfcpu rotate [-p 页码] 输入 角度 输出`，
角度必须是 90 的倍数，表示顺时针旋转。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import PdfcpuAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("pdf.rotate")

# 界面上的方向 → pdfcpu 的角度（顺时针）
DEGREES = {
    "顺时针 90°": 90,
    "顺时针 180°": 180,
    "顺时针 270°（逆时针 90°）": 270,
}


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    direction: str = "顺时针 90°",
    pages: str = "",
) -> list[Path]:
    """批量旋转。返回实际写出的文件列表。

    pages 留空表示全部页。页码从 1 开始，支持 even / odd / 1-5 / !3 等表达式。
    """
    if not files:
        return []

    degrees = DEGREES.get(direction)
    if degrees is None:
        raise ValueError(f"不支持的旋转方向 {direction!r}，可选 {sorted(DEGREES)}")

    tool = PdfcpuAdapter()
    tool.require()
    # 留空 = 全部页，此时不传 -pages
    selection = PdfcpuAdapter.normalize_selection(pages, required=False)

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"旋转 {src.name}")

        dst = unique_path(out_dir / f"{src.stem}_rotated.pdf")
        args = ["rotate"]
        if selection:
            args += ["--pages", selection]
        args += [str(src), str(degrees), str(dst)]

        try:
            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("旋转 %s 失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 旋转失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        outputs.append(dst)
        scope = f"第 {selection} 页" if selection else "全部页"
        progress(index * 100 // total, f"{src.name} {scope} 旋转 {degrees}° 完成")

    log.info("旋转完成：%d/%d 个文件成功", len(outputs), total)
    return outputs
