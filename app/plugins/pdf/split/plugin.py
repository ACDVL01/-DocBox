"""PDF 拆分。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.split import core


@register(
    id="pdf.split",
    label="PDF 拆分",
    category="PDF 处理",
    summary=(
        "调用 pdfcpu split 把一个 PDF 拆成多个文件。"
        "支持每 N 页一份（设 1 即每页一个文件）、按书签拆分、"
        "在指定页码之前断开三种方式。"
        "每个源文件的拆分结果会放进独立的子目录，避免同名冲突。"
    ),
    params=(
        Param(
            "mode",
            "choice",
            "拆分方式",
            default="每 N 页一份",
            choices=("每 N 页一份", "按书签拆分", "在指定页之前断开"),
            hint="按书签拆分要求 PDF 自带目录（书签），否则会失败",
        ),
        Param(
            "span",
            "int",
            "每份页数",
            default=1,
            minimum=1,
            maximum=9999,
            suffix=" 页",
            hint="仅「每 N 页一份」生效。填 1 就是每页拆成一个文件",
        ),
        Param(
            "break_pages",
            "str",
            "断开位置",
            default="",
            hint="仅「在指定页之前断开」生效。填 5,10 表示在第 5、10 页之前各断一次",
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
)
def split_pdf(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
