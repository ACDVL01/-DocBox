"""图片压缩。

第一个需要自定义面板的模块：参数之间有联动（预设档位），
且需要实时预览压缩后体积，不适合用自动生成的表单。
"""
from __future__ import annotations

from app.core.registry import register
from app.plugins.image.compress import core
from app.plugins.image.compress.ui import CompressPanel

SUPPORTED = (
    ".jpg",
    ".jpeg",
    ".png",
    ".apng",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
)


@register(
    id="image.compress",
    label="图片压缩",
    category="图片处理",
    summary=(
        "三路整合压缩：JPEG/WebP 走 ImageMagick 的质量与色度子采样，"
        "PNG 先用 pngquant 量化再用 oxipng 无损重压。"
        "支持预设档位、限制边长、按目标体积自动二分查找质量。"
        "拖动滑块可实时预览压缩后体积。"
    ),
    params=(),  # 参数由自定义面板提供
    accept_ext=SUPPORTED,
    min_files=1,
    panel=CompressPanel,
)
def compress(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
