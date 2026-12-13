"""图片分割。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.split import core


@register(
    id="image.split",
    label="图片分割",
    category="图片处理",
    summary=(
        "调用 ImageMagick 的 -crop 把一张图切成多块。"
        "「宫格均分」按行列数平均分，不丢像素；"
        "「固定尺寸切块」按像素尺寸平铺切，适合切长图。"
        "每个源文件的切块放进独立子目录。"
    ),
    params=(
        Param(
            "mode",
            "choice",
            "分割方式",
            default="宫格均分",
            choices=("宫格均分", "固定尺寸切块"),
        ),
        Param(
            "rows",
            "int",
            "行数",
            default=3,
            minimum=1,
            maximum=50,
            hint="3 行 3 列就是九宫格",
            visible_when=lambda v: v["mode"] == "宫格均分",
        ),
        Param(
            "cols",
            "int",
            "列数",
            default=3,
            minimum=1,
            maximum=50,
            visible_when=lambda v: v["mode"] == "宫格均分",
        ),
        Param(
            "tile_width",
            "int",
            "切块宽度",
            default=512,
            minimum=1,
            maximum=20000,
            suffix=" px",
            hint="最后一列可能不足这个宽度",
            visible_when=lambda v: v["mode"] == "固定尺寸切块",
        ),
        Param(
            "tile_height",
            "int",
            "切块高度",
            default=512,
            minimum=1,
            maximum=20000,
            suffix=" px",
            hint="最后一行可能不足这个高度",
            visible_when=lambda v: v["mode"] == "固定尺寸切块",
        ),
    ),
    accept_ext=core.SUPPORTED,
    min_files=1,
)
def split_image(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
