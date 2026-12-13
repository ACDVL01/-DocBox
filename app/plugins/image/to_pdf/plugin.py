"""图片转 PDF。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.to_pdf import core


@register(
    id="image.to_pdf",
    label="图片转 PDF",
    category="图片处理",
    summary=(
        "用 PyMuPDF 把多张图片合成一个 PDF，每张图一页。"
        "可选「按原图尺寸」（每页等于图片尺寸）或固定纸张（A4 / Letter / A3），"
        "固定纸张时还能设页边距和缩放方式。"
        "图片顺序 = 左侧文件列表的顺序，可用「上移 / 下移」调整。"
    ),
    params=(
        Param(
            "page_size",
            "choice",
            "页面尺寸",
            default="按原图尺寸",
            choices=(
                "按原图尺寸",
                "A4 纵向",
                "A4 横向",
                "Letter 纵向",
                "Letter 横向",
                "A3 纵向",
                "A3 横向",
            ),
            hint=(
                "「按原图尺寸」= 1 像素当 1 点，页面刚好等于图片的像素宽高，不做任何缩放。"
                "照片原图通常很大，选这个前建议先用固定纸张"
            ),
        ),
        Param(
            "margin",
            "int",
            "页边距",
            default=0,
            minimum=0,
            maximum=500,
            suffix=" pt",
            hint="仅固定纸张生效。单位是点，1 点 ≈ 0.35 毫米；A4 页面约 595×842 点",
        ),
        Param(
            "fit_mode",
            "choice",
            "缩放方式",
            default="等比缩放（不变形）",
            choices=("等比缩放（不变形）", "拉伸铺满"),
            hint="仅固定纸张生效。拉伸铺满会改变图片比例，慎用",
        ),
        Param(
            "output_name",
            "str",
            "输出文件名",
            default="图片合成",
            hint="不需要写 .pdf 后缀",
        ),
    ),
    accept_ext=core.SUPPORTED,
    min_files=1,
)
def images_to_pdf(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
