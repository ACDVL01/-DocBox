"""清除 EXIF 的核心算法。

调用 ImageMagick 的 -strip，去除 EXIF、GPS 定位、ICC 色彩配置等全部元数据，
只保留像素内容。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters.magick import MagickAdapter
from app.core.logger import get_logger
from app.core.paths import unique_path
from app.core.cancel import CancelToken

log = get_logger("image.strip_exif")


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
) -> list[Path]:
    """逐个文件调用 magick -strip，返回写出的文件列表。"""
    if not files:
        return []

    tool = MagickAdapter()
    tool.require()  # 没装 ImageMagick 时在这里抛带中文说明的异常

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"处理 {src.name}")

        dst = unique_path(out_dir / f"{src.stem}_clean{src.suffix}")
        try:
            tool.run_checked(
                tool.convert_args(src, dst, strip=True),
                token=token,
            )
        except InterruptedError:
            break
        except RuntimeError as exc:
            # 单个文件失败不应该让整批任务中断
            log.error("处理 %s 失败：%s", src, exc)
            progress(index * 100 // total, f"{src.name} 处理失败，已跳过")
            continue

        outputs.append(dst)
        progress(index * 100 // total, f"完成 {src.name}")

    return outputs
