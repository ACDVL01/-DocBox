"""清除图片 EXIF 信息。

第一个真实功能模块，验证「外部进程」这条集成路径。
"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.image.strip_exif import core

SUPPORTED = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp")


@register(
    id="image.strip_exif",
    label="清除 EXIF 信息",
    category="图片处理",
    summary=(
        "调用 ImageMagick 的 -strip，去除照片里的 EXIF、GPS 定位、"
        "拍摄设备型号等元数据，只保留画面内容。"
        "发图到社交平台前用这个可以避免泄露拍摄地点和时间。"
    ),
    params=(),
    accept_ext=SUPPORTED,
    min_files=1,
    # 参数很少，用上下排列。用两栏的话右栏大片留白、
    # 左栏文件列表被压窄到 42%，反而更难用。
    layout="stack",
)
def strip_exif(files, out_dir, *, progress, token):
    return core.run(files, out_dir, progress=progress, token=token)
