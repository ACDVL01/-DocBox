"""PDF 转图片。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.to_images import core


@register(
    id="pdf.to_images",
    label="PDF 转图片",
    category="PDF 处理",
    summary=(
        "用 PyMuPDF 把 PDF 页面渲染成图片。"
        "DPI 决定清晰度和体积：72 是屏幕原始尺寸，150 适合阅读，"
        "300 达到印刷级但体积会大十几倍。"
        "每个 PDF 的输出放进独立子目录。"
    ),
    params=(
        Param(
            "dpi",
            "int",
            "分辨率",
            default=150,
            minimum=18,
            maximum=1200,
            suffix=" DPI",
            hint="72=屏幕原始尺寸，150=适合阅读，300=印刷级（体积会大十几倍）",
        ),
        Param(
            "output_format",
            "choice",
            "输出格式",
            default="PNG",
            choices=("PNG", "JPEG", "WebP"),
            hint="PNG 无损但体积大；JPEG 体积小适合照片；WebP 兼顾两者",
        ),
        Param(
            "pages",
            "str",
            "要转换的页",
            default="",
            hint=(
                "留空表示全部页。页码从 1 开始。例：1-5 表示前 5 页；"
                "7- 表示第 7 页到末页；even / odd 表示偶数页 / 奇数页"
            ),
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
)
def pdf_to_images(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
