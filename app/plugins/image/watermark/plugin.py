"""图片加水印。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.watermark import core


@register(
    id="image.watermark",
    label="图片加水印",
    category="图片处理",
    summary=(
        "调用 ImageMagick 给图片加文字或图片水印。"
        "中文水印会自动选用系统里的中文字体（微软雅黑/等线/黑体），"
        "找不到字体会明确报错而不是输出一张没水印的图。"
        "不透明度通过填充色的 alpha 实现，不会影响原图。"
    ),
    params=(
        Param(
            "kind",
            "choice",
            "水印类型",
            default="文字水印",
            choices=("文字水印", "图片水印"),
        ),
        Param(
            "text",
            "str",
            "水印文字",
            default="",
            hint="仅「文字水印」生效。内容里的 % 会自动转义，可以放心写「100% 完成」",
        ),
        Param(
            "watermark_image",
            "str",
            "水印图片路径",
            default="",
            hint="仅「图片水印」生效。填水印图片的完整路径，建议用带透明的 PNG",
        ),
        Param(
            "position",
            "choice",
            "位置",
            default="右下",
            choices=("左上", "正上", "右上", "正左", "居中", "正右", "左下", "正下", "右下"),
        ),
        Param(
            "font_size",
            "int",
            "字号",
            default=28,
            minimum=4,
            maximum=500,
            suffix=" px",
            hint="仅「文字水印」生效",
        ),
        Param(
            "color",
            "choice",
            "文字颜色",
            default="白色",
            choices=("白色", "黑色", "红色", "灰色", "黄色"),
            hint="仅「文字水印」生效。深色图建议用白色，浅色图用黑色",
        ),
        Param(
            "opacity",
            "int",
            "不透明度",
            default=60,
            minimum=1,
            maximum=100,
            suffix=" %",
            hint="100 表示完全不透明。数值越小水印越淡",
        ),
        Param(
            "offset_x",
            "int",
            "水平偏移",
            default=16,
            minimum=0,
            maximum=5000,
            suffix=" px",
            hint="离边缘的距离",
        ),
        Param(
            "offset_y",
            "int",
            "垂直偏移",
            default=16,
            minimum=0,
            maximum=5000,
            suffix=" px",
        ),
        Param(
            "scale",
            "int",
            "水印图片宽度占比",
            default=25,
            minimum=1,
            maximum=100,
            suffix=" %",
            hint="仅「图片水印」生效。水印宽度相对原图宽度的百分比",
        ),
    ),
    accept_ext=core.SUPPORTED,
    min_files=1,
)
def add_watermark(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
