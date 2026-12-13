"""图片转 PDF 的核心算法。

用 PyMuPDF。**不用 pdfcpu import 的原因**（实测）：pdfcpu 0.16.4 的 import
虽然文档里写了 dim / formsize / sc 等参数，但实际所有配置都只产出「原图尺寸」
的页面——f:A4、dim:595 842、sc:0.3 rel 全部无效。要控制纸张和边距只能用 PyMuPDF。

两种模式：
    按原图尺寸   每页等于图片像素尺寸（1 像素 = 1 点），不做任何缩放
    固定纸张     新建指定尺寸的页面，图片按边距缩放后放进去

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("image.to_pdf")

# 纸张尺寸（单位：点，1 点 = 1/72 英寸）
PAGE_SIZES = {
    "A4 纵向": (595.0, 842.0),
    "A4 横向": (842.0, 595.0),
    "Letter 纵向": (612.0, 792.0),
    "Letter 横向": (792.0, 612.0),
    "A3 纵向": (842.0, 1191.0),
    "A3 横向": (1191.0, 842.0),
}

SUPPORTED = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
    ".avif",
)


def _fit_rect(page_w: float, page_h: float, margin: float) -> "tuple[float, float, float, float]":
    """算出扣除边距后的内容区矩形（左下角 x0,y0 到右上角 x1,y1）。"""
    x0 = max(0.0, margin)
    y0 = max(0.0, margin)
    x1 = max(x0 + 1.0, page_w - margin)
    y1 = max(y0 + 1.0, page_h - margin)
    return x0, y0, x1, y1


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    page_size: str = "按原图尺寸",
    margin: int = 0,
    fit_mode: str = "等比缩放（不变形）",
    output_name: str = "图片合成",
) -> list[Path]:
    """把多张图片合成一个 PDF。返回写出的单个文件。

    page_size  「按原图尺寸」或 PAGE_SIZES 里的纸张名
    margin     页边距（点），仅固定纸张模式生效
    fit_mode   「等比缩放（不变形）」或「拉伸铺满」
    """
    if not files:
        return []

    try:
        import pymupdf
    except ImportError as exc:
        raise RuntimeError(
            "未安装 PyMuPDF，无法合成 PDF。\n请执行：pip install PyMuPDF"
        ) from exc

    fixed = PAGE_SIZES.get(page_size)
    if page_size != "按原图尺寸" and fixed is None:
        raise ValueError(
            f"不支持的纸张 {page_size!r}，可选 {['按原图尺寸', *PAGE_SIZES]}"
        )

    dst = unique_path(out_dir / f"{output_name.strip() or '图片合成'}.pdf")
    doc = pymupdf.open()
    total = len(files)
    written = 0

    try:
        for index, src in enumerate(files, start=1):
            if token.cancelled:
                break

            progress((index - 1) * 100 // total, f"处理 {src.name}")

            try:
                if fixed is None:
                    # 按原图尺寸：1 像素 = 1 点，不做任何缩放。
                    # 不用 img_doc.convert_to_pdf()——它会读图片的 DPI 元数据
                    # （Pillow 默认存 96 DPI），300×200 的图会变成 225×150，
                    # 与「按原图尺寸」这个选项名的字面意思不符。
                    from PIL import Image as PILImage

                    with PILImage.open(src) as im:
                        px_w, px_h = im.size
                    page = doc.new_page(width=float(px_w), height=float(px_h))
                    page.insert_image(
                        pymupdf.Rect(0, 0, px_w, px_h),
                        filename=str(src),
                        keep_proportion=False,
                    )
                else:
                    page_w, page_h = fixed
                    page = doc.new_page(width=page_w, height=page_h)
                    x0, y0, x1, y1 = _fit_rect(page_w, page_h, float(margin))
                    rect = pymupdf.Rect(x0, y0, x1, y1)
                    page.insert_image(
                        rect,
                        filename=str(src),
                        keep_proportion=(fit_mode != "拉伸铺满"),
                    )
                written += 1
            except Exception as exc:
                log.error("加入 %s 失败：%s", src.name, exc)
                progress(index * 100 // total, f"{src.name} 处理失败，已跳过")
                continue

            progress(index * 100 // total, f"已加入 {src.name}（第 {written} 页）")

        if written == 0:
            doc.close()
            dst.unlink(missing_ok=True)
            raise RuntimeError("所有图片都处理失败，没有产出 PDF")

        if token.cancelled:
            doc.close()
            dst.unlink(missing_ok=True)
            return []

        doc.save(str(dst), garbage=3, deflate=True)
    finally:
        if not doc.is_closed:
            doc.close()

    progress(100, f"合成 {written} 页 → {dst.name}")
    log.info("图片转 PDF 完成：%d 张 → %s（%d 页）", total, dst, written)
    return [dst]
