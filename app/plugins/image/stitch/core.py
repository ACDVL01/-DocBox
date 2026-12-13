"""图片拼图的核心算法。

调用 ImageMagick 的 montage。三种模式：

    网格    -tile 列x行        自动缩放到单格尺寸并对齐
    横向    -tile Nx1          统一高度后从左到右
    纵向    -tile 1xN          统一宽度后从上到下

为什么统一用 montage 而不是 +append / -append：
实测 +append 不做缩放，高度取最大值，尺寸不一的图拼出来边缘参差不齐；
montage 配合 -geometry 能把所有图缩放到统一尺寸再排布，结果整齐。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import MagickAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("image.stitch")

SUPPORTED = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
    ".avif",
)

BACKGROUND = {"白色": "#ffffff", "黑色": "#000000", "透明": "transparent", "灰色": "#808080"}


def build_geometry(mode: str, cell_width: int, cell_height: int, gap: int) -> str:
    """拼 montage 的 -geometry 参数。

    语法是「宽x高+水平偏移+垂直偏移」，宽或高可以省略一个（写成 x 或直接留空）。

    网格模式用 "宽x高+间距+间距"，会同时约束宽高。
    横向只约束高度：写成 "x高+间距+0"，宽省略才能保持比例。
    纵向只约束宽度：写成 "宽x+0+间距"，注意高度位置的 x 不能省，
    否则 "300+0+4" 会被 ImageMagick 判为非法参数。
    """
    gap = max(0, gap)
    if mode == "横向拼接":
        return f"x{cell_height}+{gap}+0"
    if mode == "纵向拼接":
        return f"{cell_width}x+0+{gap}"
    return f"{cell_width}x{cell_height}+{gap}+{gap}"

def build_tile(mode: str, count: int, cols: int) -> str:
    """拼 montage 的 -tile 参数。

    montage 是「先填满一行再换行」，所以：
        横向 = 全部列数 x 1 行
        纵向 = 1 列 x 全部行数
        网格 = 用户给的列数 x 自动算行数
    文档明确警告不要用 999x1 这种超大数字（会生成超长画布、极慢），
    所以这里用实际图片数。
    """
    if count < 1:
        raise ValueError("至少需要 1 张图片")
    if mode == "横向拼接":
        return f"{count}x1"
    if mode == "纵向拼接":
        return f"1x{count}"
    columns = max(1, min(cols, count))
    return f"{columns}x0"


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    mode: str = "网格拼图",
    cols: int = 2,
    cell_width: int = 400,
    cell_height: int = 400,
    gap: int = 4,
    background: str = "白色",
    output_format: str = "PNG",
) -> list[Path]:
    """把多张图拼成一张。返回写出的单个文件。

    拼图是「所有输入合成一个输出」，所以整个任务只产出一个文件。
    """
    if not files:
        return []

    if len(files) < 2:
        raise ValueError("拼图至少需要 2 张图片")

    tool = MagickAdapter()
    tool.require()

    ext = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp"}.get(output_format, ".png")
    color = BACKGROUND.get(background, "#ffffff")

    progress(10, f"准备拼合 {len(files)} 张图片…")

    tile = build_tile(mode, len(files), cols)
    geometry = build_geometry(mode, cell_width, cell_height, max(0, gap))
    dst = unique_path(out_dir / f"拼图_{len(files)}张{ext}")

    args: list[str] = ["montage"]
    args += [str(p) for p in files]
    args += ["-tile", tile, "-geometry", geometry, "-background", color]
    if ext == ".jpg":
        # JPEG 不支持透明，底色必须是实色
        args += ["-quality", "92"]
    args.append(str(dst))

    progress(30, f"排布 {tile}，单格 {geometry}")

    try:
        tool.run_checked(args, token=token)
    except InterruptedError:
        return []
    except Exception as exc:
        log.error("拼图失败：%s", exc)
        dst.unlink(missing_ok=True)
        raise

    progress(100, f"拼图完成 → {dst.name}")
    log.info("拼图完成：%d 张 → %s（%s）", len(files), dst, tile)
    return [dst]
