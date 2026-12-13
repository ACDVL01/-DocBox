"""图片格式转换。

这个模块故意**只用 Param 声明参数、不写任何界面代码**，
用来验证「自动生成表单」这条架构路径：

    侧边栏、参数表单、任务执行全部由注册表驱动，
    新增功能只要在 plugin.py 里声明 Param + 在 core.py 里写算法。

如果这个模块能正常工作，说明后续十几个普通功能都可以零界面代码完成。
"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.convert import core

SUPPORTED_INPUT = core.SUPPORTED_INPUT


@register(
    id="image.convert",
    label="图片格式转换",
    category="图片处理",
    summary=(
        "调用 ImageMagick 在 JPEG / PNG / WebP / BMP / TIFF / GIF / AVIF 之间互转。"
        "透明图转不支持透明的格式时会自动铺底色；动图转静态格式时只取第一帧。"
        "支持 HEIC 作为输入（当前 ImageMagick 对 HEIC 只读，不能作为输出）。"
    ),
    params=(
        Param(
            "target_format",
            "choice",
            "输出格式",
            default="JPEG",
            choices=("JPEG", "PNG", "WebP", "BMP", "TIFF", "GIF", "AVIF"),
        ),
        Param(
            "quality",
            "int",
            "画质",
            default=100,
            minimum=1,
            maximum=100,
            suffix=" %",
            hint="只对 JPEG / WebP / AVIF 生效，PNG / BMP / TIFF 是无损格式会忽略此项",
        ),
        Param(
            "alpha_background",
            "choice",
            "透明区域底色",
            default="白色",
            choices=("白色", "黑色", "灰色"),
            hint="转成 JPEG / BMP 这类不支持透明的格式时，透明区域会填成这个颜色",
        ),
        Param(
            "first_frame_only",
            "bool",
            "动图只取第一帧",
            default=True,
            hint="GIF 转静态格式时勾选。不勾选会输出 out-0、out-1 等多个文件",
        ),
        Param(
            "strip_exif",
            "bool",
            "清除 EXIF 等元数据",
            default=False,
            hint="转换默认保留拍摄信息；只想换格式不想动元数据就保持不勾选",
        ),
    ),
    accept_ext=SUPPORTED_INPUT,
    min_files=1,
)
def convert(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
