"""图片分割的核心算法。

调用 ImageMagick 的 -crop，两种模式：

    宫格（@ 后缀）  -crop 3x3@      按行列均分成 9 块，不丢像素
    定尺寸（无 @）   -crop 200x200   按固定尺寸平铺切，最后一行/列可能不足

两个必须注意的点：
1. `+repage` 不能省。-crop 会给每块打上虚拟画布偏移，不加这个参数切出来的
   图在部分查看器里会显示错位或留白。
2. 输出文件名必须带 %d 占位符，否则 ImageMagick 会自己生成 out-0、out-1 之类
   不可控的名字。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import MagickAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.plugins import common

log = get_logger("image.split")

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


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    mode: str = "宫格均分",
    rows: int = 3,
    cols: int = 3,
    tile_width: int = 512,
    tile_height: int = 512,
) -> list[Path]:
    """批量分割图片。返回切出的全部文件。

    被取消时返回已完成的部分。单个文件失败不影响整批。
    """
    if not files:
        return []

    # 参数错误影响所有文件，必须在循环外立即失败，
    # 否则会被 per-file 的 try/except 吞掉，变成每个文件各报一次"处理失败"。
    is_fixed = mode == "固定尺寸切块"
    if is_fixed:
        if tile_width < 1 or tile_height < 1:
            raise ValueError("切块宽高必须大于 0")
    elif rows < 1 or cols < 1:
        raise ValueError("行数和列数必须大于 0")

    tool = MagickAdapter()
    tool.require()

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"分割 {src.name}")

        target_dir = common.fresh_subdir(out_dir, f"{src.stem}_分割")
        before = common.snapshot(target_dir)
        pattern = target_dir / f"{src.stem}_%d{src.suffix}"

        try:
            if is_fixed:
                args = [
                    str(src),
                    "-crop",
                    f"{tile_width}x{tile_height}",
                    "+repage",
                    str(pattern),
                ]
            else:
                args = [str(src), "-crop", f"{cols}x{rows}@", "+repage", str(pattern)]

            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("分割 %s 失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 分割失败，已跳过")
            if not any(target_dir.iterdir()):
                target_dir.rmdir()
            continue

        produced = common.collect_new(target_dir, before)
        outputs.extend(produced)
        progress(index * 100 // total, f"{src.name} → 切成 {len(produced)} 块")

    log.info("分割完成：%d 个源文件共产出 %d 块", total, len(outputs))
    return outputs
