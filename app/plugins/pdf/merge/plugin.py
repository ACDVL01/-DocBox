"""PDF 合并。

验证 PDF 侧的外部进程集成路径。合并顺序 = 左侧文件列表的顺序，
可以用「上移 / 下移」按钮调整。
"""
from __future__ import annotations

from app.core.registry import register
from app.plugins.pdf.merge import core


@register(
    id="pdf.merge",
    label="PDF 合并",
    category="PDF 处理",
    summary=(
        "调用 pdfcpu merge，把多个 PDF 按左侧文件列表的顺序合并成一个文件。"
        "合并顺序由列表顺序决定，用「上移 / 下移」按钮调整。"
    ),
    params=(),
    accept_ext=(".pdf",),
    min_files=2,
    # 参数很少，用上下排列。用两栏的话右栏大片留白、
    # 左栏文件列表被压窄到 42%，反而更难用。
    layout="stack",
)
def merge_pdf(files, out_dir, *, progress, token):
    return core.run(files, out_dir, progress=progress, token=token)
