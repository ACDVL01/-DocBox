"""PDF 加页码的核心算法。

用 PyMuPDF 的 insert_text 在页面边缘叠加页码。

**字体必须用 china-ss**：实测 helv（Helvetica）画中文只有 525 个像素变化，
而 china-ss 有 2811 个——helv 会静默丢掉中文字形，只留下数字。
好在 china-ss 是 PyMuPDF 内置字体，不需要外部字体文件，
所以这里不像图片水印那样有字体缺失的风险。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("pdf.page_numbers")

# 中文字形只有 china-ss 能正常渲染，helv 会静默丢字
FONT_NAME = "china-ss"

# 位置 → (水平锚点, 垂直位置)
#   水平：left / center / right
#   垂直：bottom / top
POSITIONS = {
    "底部居中": ("center", "bottom"),
    "底部靠右": ("right", "bottom"),
    "底部靠左": ("left", "bottom"),
    "顶部居中": ("center", "top"),
    "顶部靠右": ("right", "top"),
    "顶部靠左": ("left", "top"),
}

COLORS = {
    "黑色": (0.0, 0.0, 0.0),
    "灰色": (0.45, 0.45, 0.45),
    "红色": (0.86, 0.19, 0.19),
}

# 格式模板。{n} 是当前页码，{total} 是参与编号的总页数。
FORMATS = {
    "仅页码": "{n}",
    "第 N 页": "第 {n} 页",
    "N / 总页数": "{n} / {total}",
    "- N -": "- {n} -",
    "Page N": "Page {n}",
}


def format_text(template: str, number: int, total: int) -> str:
    """按模板生成页码文字。模板里只有 {n} 和 {total} 两个占位符。"""
    if template not in FORMATS:
        raise ValueError(f"不支持的页码格式 {template!r}，可选 {sorted(FORMATS)}")
    return FORMATS[template].format(n=number, total=total)


def compute_point(
    rect_width: float,
    rect_height: float,
    text_width: float,
    font_size: float,
    anchor: str,
    vertical: str,
    margin: float,
) -> tuple[float, float]:
    """算出插入文字的基线起点。

    insert_text 的 y 是**基线**而不是顶边，所以：
      顶部对齐要自己加上字号，否则字会跑到页面外；
      底部对齐要留出下伸部（descender）高度，否则 g/y/p 和中文笔画会被裁掉一半
      —— 边距设成 0 时尤其明显，基线正好压在页面底边上。

    底部最小留白取字号的 0.3 倍，这是常见字体的下伸部比例。
    """
    if anchor == "left":
        x = margin
    elif anchor == "right":
        x = rect_width - margin - text_width
    else:
        x = (rect_width - text_width) / 2.0

    if vertical == "top":
        y = margin + font_size
    else:
        descender = font_size * 0.3
        y = rect_height - max(margin, descender)

    return max(0.0, x), max(font_size, y)


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    position: str = "底部居中",
    page_format: str = "第 N 页",
    start_number: int = 1,
    skip_first: int = 0,
    font_size: int = 11,
    color: str = "黑色",
    margin: int = 28,
) -> list[Path]:
    """给 PDF 每页加页码。返回写出的文件列表。

    start_number  第一页的页码编号，默认 1
    skip_first    前 N 页不加页码（封面、目录常见），默认 0
    """
    if not files:
        return []

    try:
        import pymupdf
    except ImportError as exc:
        raise RuntimeError(
            "未安装 PyMuPDF，无法加页码。\n请执行：pip install PyMuPDF"
        ) from exc

    if position not in POSITIONS:
        raise ValueError(f"不支持的位置 {position!r}，可选 {sorted(POSITIONS)}")
    if page_format not in FORMATS:
        raise ValueError(f"不支持的页码格式 {page_format!r}，可选 {sorted(FORMATS)}")

    anchor, vertical = POSITIONS[position]
    rgb = COLORS.get(color, COLORS["黑色"])
    size = max(4, min(200, font_size))
    edge = max(0, margin)

    outputs: list[Path] = []
    total_files = len(files)

    for file_index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        base = (file_index - 1) * 100 // total_files
        span = 100 // total_files
        progress(base, f"打开 {src.name}")

        try:
            doc = pymupdf.open(src)
        except Exception as exc:
            log.error("打开 %s 失败：%s", src.name, exc)
            progress(file_index * 100 // total_files, f"{src.name} 打开失败，已跳过")
            continue

        try:
            if doc.is_encrypted:
                progress(file_index * 100 // total_files, f"{src.name} 已加密，已跳过")
                continue

            page_count = doc.page_count
            numbered = max(0, page_count - max(0, skip_first))
            if numbered == 0:
                progress(
                    file_index * 100 // total_files,
                    f"{src.name} 共 {page_count} 页，跳过前 {skip_first} 页后没有可编号的页",
                )
                continue

            added = 0
            for page_index in range(page_count):
                if token.cancelled:
                    break
                if page_index < skip_first:
                    continue

                number = page_index - skip_first + start_number
                text = format_text(page_format, number, numbered)

                page = doc.load_page(page_index)
                rect = page.rect
                text_width = pymupdf.get_text_length(text, fontname=FONT_NAME, fontsize=size)
                x, y = compute_point(
                    rect.width, rect.height, text_width, size, anchor, vertical, float(edge)
                )
                page.insert_text(
                    (x, y), text, fontname=FONT_NAME, fontsize=size, color=rgb
                )
                added += 1

                percent = base + span * (page_index + 1) // max(1, page_count)
                progress(percent, f"{src.name} 第 {page_index + 1} 页 → {text}")

            if added == 0:
                continue

            dst = unique_path(out_dir / f"{src.stem}_页码.pdf")
            doc.save(str(dst), garbage=3, deflate=True)
            outputs.append(dst)
            progress(
                file_index * 100 // total_files,
                f"{src.name} 已加 {added} 个页码 → {dst.name}",
            )
        finally:
            doc.close()

    log.info("加页码完成：%d/%d 个文件成功", len(outputs), total_files)
    return outputs
