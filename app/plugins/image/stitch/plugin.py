"""图片拼图合并。"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.stitch import core


@register(
    id="image.stitch",
    label="图片拼图合并",
    category="图片处理",
    summary=(
        "调用 ImageMagick 的 montage 把多张图拼成一张。"
        "网格模式按列数自动换行并缩放到统一单格尺寸；"
        "横向/纵向模式只约束一个方向，保持各图比例不被拉伸。"
        "拼合顺序 = 左侧文件列表的顺序，可用「上移 / 下移」调整。"
    ),
    params=(
        Param(
            "mode",
            "choice",
            "拼合方式",
            default="网格拼图",
            choices=("网格拼图", "横向拼接", "纵向拼接"),
        ),
        Param(
            "cols",
            "int",
            "每行列数",
            default=2,
            minimum=1,
            maximum=50,
            hint="超过图片总数时按实际张数排",
            visible_when=lambda v: v["mode"] == "网格拼图",
        ),
        Param(
            "cell_width",
            "int",
            "单格宽度",
            default=400,
            minimum=16,
            maximum=10000,
            suffix=" px",
            # 网格模式约束宽高，纵向拼接只约束宽度；横向拼接只用高度
            visible_when=lambda v: v["mode"] in ("网格拼图", "纵向拼接"),
        ),
        Param(
            "cell_height",
            "int",
            "单格高度",
            default=400,
            minimum=16,
            maximum=10000,
            suffix=" px",
            visible_when=lambda v: v["mode"] in ("网格拼图", "横向拼接"),
        ),
        Param(
            "gap",
            "int",
            "间距",
            default=4,
            minimum=0,
            maximum=200,
            suffix=" px",
        ),
        Param(
            "background",
            "choice",
            "背景色",
            default="白色",
            choices=("白色", "黑色", "灰色", "透明"),
            hint="透明背景只有输出 PNG 时有效",
        ),
        Param(
            "output_format",
            "choice",
            "输出格式",
            default="PNG",
            choices=("PNG", "JPEG", "WebP"),
        ),
    ),
    accept_ext=core.SUPPORTED,
    min_files=2,
)
def stitch_images(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
