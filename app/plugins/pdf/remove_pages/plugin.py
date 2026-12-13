"""PDF 删除页面。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.remove_pages import core


@register(
    id="pdf.remove_pages",
    label="PDF 删除页面",
    category="PDF 处理",
    summary=(
        "调用 pdfcpu pages remove 删除指定页面。"
        "注意填的是「要删掉的页」而不是「要保留的页」。"
        "处理前后都会查页数，删除后没有剩余页面时会跳过并提示，不会产出空文件。"
    ),
    params=(
        Param(
            "pages",
            "str",
            "要删除的页",
            default="",
            hint=(
                "必填。页码从 1 开始。例：2 表示删第 2 页；2,4-6 表示删第 2、4、5、6 页；"
                "odd 表示删所有奇数页；1- 表示删第 1 页到末页"
            ),
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
    # 参数很少，用上下排列。用两栏的话右栏大片留白、
    # 左栏文件列表被压窄到 42%，反而更难用。
    layout="stack",
)
def remove_pages(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
