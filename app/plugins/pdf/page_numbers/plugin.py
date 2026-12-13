"""PDF 加页码。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.pdf.page_numbers import core


@register(
    id="pdf.page_numbers",
    label="PDF 加页码",
    category="PDF 处理",
    summary=(
        "用 PyMuPDF 在每页边缘叠加页码。"
        "支持「第 N 页」「N / 总页数」等格式，可设起始页码和跳过封面页。"
        "中文字形使用 PyMuPDF 内置的 china-ss 字体，不需要外部字体文件。"
    ),
    params=(
        Param(
            "position",
            "choice",
            "位置",
            default="底部居中",
            choices=("底部居中", "底部靠右", "底部靠左", "顶部居中", "顶部靠右", "顶部靠左"),
        ),
        Param(
            "page_format",
            "choice",
            "页码格式",
            default="第 N 页",
            choices=("仅页码", "第 N 页", "N / 总页数", "- N -", "Page N"),
        ),
        Param(
            "start_number",
            "int",
            "起始页码",
            default=1,
            minimum=0,
            maximum=99999,
            hint="第一页显示的编号。设成 0 可以做「封面不计页」的效果",
        ),
        Param(
            "skip_first",
            "int",
            "跳过前 N 页",
            default=0,
            minimum=0,
            maximum=9999,
            suffix=" 页",
            hint="封面、目录页通常不加页码。设 1 就是首页不加",
        ),
        Param(
            "font_size",
            "int",
            "字号",
            default=11,
            minimum=4,
            maximum=200,
            suffix=" pt",
        ),
        Param(
            "color",
            "choice",
            "颜色",
            default="黑色",
            choices=("黑色", "灰色", "红色"),
            hint="浅色文档用黑色；深色背景的扫描件可以试试红色",
        ),
        Param(
            "margin",
            "int",
            "距边缘",
            default=28,
            minimum=0,
            maximum=500,
            suffix=" pt",
            hint="页码离页面边缘的距离。28 pt 约 1 厘米",
        ),
    ),
    accept_ext=(".pdf",),
    min_files=1,
)
def add_page_numbers(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
