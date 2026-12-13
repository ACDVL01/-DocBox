"""PDF 旋转。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.rotate import core

PAGE_HINT = "留空表示全部页。页码从 1 开始，支持 1-5 / even / odd / !3（排除第 3 页）"


@register(
    id="pdf.rotate",
    label="PDF 旋转",
    category="PDF 处理",
    summary=(
        "调用 pdfcpu rotate 旋转页面。扫描件扫歪了、方向不对时用这个。"
        "只旋转选中页，页码留空则旋转全部页。"
        "旋转是无损操作，不会重新压缩内容。"
    ),
    params=(
        Param(
            "direction",
            "choice",
            "旋转方向",
            default="顺时针 90°",
            choices=("顺时针 90°", "顺时针 180°", "顺时针 270°（逆时针 90°）"),
        ),
        Param(
            "pages",
            "str",
            "要旋转的页",
            default="",
            hint=PAGE_HINT,
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
    # 参数很少，用上下排列。用两栏的话右栏大片留白、
    # 左栏文件列表被压窄到 42%，反而更难用。
    layout="stack",
)
def rotate_pdf(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
