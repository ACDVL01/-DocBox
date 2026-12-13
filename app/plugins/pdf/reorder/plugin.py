"""PDF 页面排序。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.reorder import core


@register(
    id="pdf.reorder",
    label="PDF 页面排序",
    category="PDF 处理",
    summary=(
        "调用 pdfcpu collect 按指定顺序重建页面。"
        "页码出现的先后就是输出的先后，所以既能重排也能倒序。"
        "同一个页码可以重复出现，重复就会重复输出那一页（可用来复制页面）。"
    ),
    params=(
        Param(
            "order",
            "str",
            "新的页码顺序",
            default="",
            hint=(
                "必填。页码从 1 开始。例：3,1,2 表示新顺序是原第3页、原第1页、原第2页；"
                "倒序直接填 10-1（会自动展开）；复制第 1 页可以填 1,1"
            ),
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
    # 参数很少，用上下排列。用两栏的话右栏大片留白、
    # 左栏文件列表被压窄到 42%，反而更难用。
    layout="stack",
)
def reorder_pages(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
