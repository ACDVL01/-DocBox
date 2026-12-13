"""PDF 转图片的核心算法。

用 PyMuPDF 渲染页面。pdfcpu 没有渲染能力，这一块必须靠 PyMuPDF。

两个要点：
1. DPI 决定清晰度和体积。72 是屏幕原始尺寸，150 适合阅读，
   300 是印刷级但体积会大 16 倍以上（像素数是平方关系）。
2. 输出是多文件，放独立子目录再收拢，和 PDF 拆分同一套做法。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.plugins.pdf import common

log = get_logger("pdf.to_images")

FORMAT_EXT = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp"}
# 渲染成 JPEG/WebP 时的质量
FORMAT_QUALITY = {"PNG": None, "JPEG": 92, "WebP": 90}


def _save_webp(pix, dst: Path, quality: int) -> None:
    """把 PyMuPDF 的 Pixmap 存成 WebP。

    PyMuPDF 的 Pixmap.save 不支持 webp（实测报 "Image format webp not in
    ('png','pnm','pgm','ppm','pbm','pam','jpeg')"），所以转成 PIL 图片再存。
    """
    from PIL import Image

    mode = "RGBA" if pix.alpha else "RGB"
    channels = 4 if pix.alpha else 3
    image = Image.frombytes(mode, (pix.width, pix.height), pix.samples[: pix.width * pix.height * channels])
    image.save(str(dst), "WEBP", quality=quality)


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    dpi: int = 150,
    output_format: str = "PNG",
    pages: str = "",
) -> list[Path]:
    """把 PDF 页面渲染成图片。返回写出的全部文件。

    pages 留空表示全部页。支持 1-5 / 7- / -3 / even / odd 等写法。
    """
    if not files:
        return []

    try:
        import pymupdf
    except ImportError as exc:
        raise RuntimeError(
            "未安装 PyMuPDF，无法渲染 PDF。\n"
            "请执行：pip install PyMuPDF"
        ) from exc

    ext = FORMAT_EXT.get(output_format, ".png")
    quality = FORMAT_QUALITY.get(output_format)
    dpi = max(18, min(1200, dpi))

    outputs: list[Path] = []
    total = len(files)

    for file_index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        base = (file_index - 1) * 100 // total
        span = 100 // total
        progress(base, f"打开 {src.name}")

        try:
            doc = pymupdf.open(src)
        except Exception as exc:
            log.error("打开 %s 失败：%s", src.name, exc)
            progress(file_index * 100 // total, f"{src.name} 打开失败，已跳过")
            continue

        try:
            if doc.is_encrypted:
                log.error("%s 已加密，无法读取", src.name)
                progress(file_index * 100 // total, f"{src.name} 已加密，已跳过")
                continue

            page_count = doc.page_count
            try:
                selected = common.parse_page_range(pages, page_count)
            except ValueError as exc:
                # 页码写错影响所有文件，立即失败而不是逐个跳过
                raise ValueError(f"{src.name}：{exc}") from exc

            if not selected:
                progress(file_index * 100 // total, f"{src.name} 没有选中任何页")
                continue

            target_dir = common.fresh_subdir(out_dir, f"{src.stem}_图片")
            before = common.snapshot(target_dir)

            for i, page_index in enumerate(selected, start=1):
                if token.cancelled:
                    break
                try:
                    page = doc.load_page(page_index)
                    pix = page.get_pixmap(dpi=dpi)
                    dst = target_dir / f"{src.stem}_p{page_index + 1:03d}{ext}"
                    if ext == ".webp":
                        # PyMuPDF 的 Pixmap.save 不支持 webp
                        # （只支持 png/pnm/pgm/ppm/pbm/pam/jpeg），这一路交给 Pillow
                        _save_webp(pix, dst, quality or 90)
                    elif quality is not None:
                        # 参数名是 jpg_quality，不是 quality（写错会抛 TypeError）
                        pix.save(str(dst), jpg_quality=quality)
                    else:
                        pix.save(str(dst))
                except Exception as exc:
                    log.error("渲染 %s 第 %d 页失败：%s", src.name, page_index + 1, exc)
                    continue

                percent = base + span * i // max(1, len(selected))
                progress(percent, f"{src.name} 第 {page_index + 1} 页 ({i}/{len(selected)})")

            outputs.extend(common.collect_new(target_dir, before))
        finally:
            doc.close()

    log.info("PDF 转图片完成：%d 个源文件共产出 %d 张", total, len(outputs))
    return outputs
