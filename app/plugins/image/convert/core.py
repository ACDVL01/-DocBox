"""图片格式转换核心算法。

全部通过 ImageMagick 完成，核心逻辑很薄，真正的价值在于处理三个坑：

1. **透明通道**：PNG/WebP/GIF 有透明，JPEG/BMP 没有。直接转会让透明区域变成
   不可预测的颜色（通常是黑色），必须显式铺底色。
2. **动图**：GIF 多帧转成静态格式时，ImageMagick 会输出 out-0.jpg、out-1.jpg……
   文件名完全不可控，必须显式只取第一帧。
3. **HEIC 只能读**：当前 ImageMagick 构建对 HEIC 是 r--（只读），
   所以 HEIC 可以作为输入但不能作为输出。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import MagickAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("image.convert")

# 输出格式 → 文件扩展名
EXTENSION = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WebP": ".webp",
    "BMP": ".bmp",
    "TIFF": ".tiff",
    "GIF": ".gif",
    "AVIF": ".avif",
}

# 支持透明通道的格式
ALPHA_CAPABLE = {".png", ".webp", ".gif", ".tiff", ".tif", ".avif"}
# 有损格式，quality 参数只对这些生效
LOSSY = {".jpg", ".jpeg", ".webp", ".avif"}
# 支持多帧动画的格式
ANIMATED = {".gif", ".webp"}
# 界面上的中文底色名 → ImageMagick 颜色值
BACKGROUND = {"白色": "white", "黑色": "black", "灰色": "gray"}

SUPPORTED_INPUT = (
    ".jpg",
    ".jpeg",
    ".png",
    ".apng",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
    ".avif",
    ".heic",  # 只读，作为输入支持
)


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    target_format: str = "JPEG",
    quality: int = 90,
    alpha_background: str = "白色",
    strip_exif: bool = False,
    first_frame_only: bool = True,
) -> list[Path]:
    """批量转换格式。返回实际写出的文件列表。

    单个文件失败不影响整批。被取消时返回已完成的部分。
    """
    if not files:
        return []

    if target_format not in EXTENSION:
        raise ValueError(
            f"不支持的输出格式 {target_format!r}，可选 {sorted(EXTENSION)}"
        )

    ext = EXTENSION[target_format]
    magick = MagickAdapter()
    magick.require()

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"转换 {src.name}")

        # 动图转静态格式：只取第一帧，否则输出文件名不可控
        source_arg = str(src)
        if first_frame_only and ext not in ANIMATED and src.suffix.lower() in ANIMATED:
            source_arg = f"{src}[0]"

        extra: list[str] = []
        if ext not in ALPHA_CAPABLE:
            # 目标格式不支持透明：铺底色后去掉 alpha，避免透明区域变黑
            color = BACKGROUND.get(alpha_background, "white")
            extra += ["-background", color, "-alpha", "remove", "-alpha", "off"]
        if strip_exif:
            extra.append("-strip")

        dst = unique_path(out_dir / f"{src.stem}{ext}")

        args: list[str] = [source_arg]
        if ext in LOSSY:
            args += ["-quality", str(quality)]
        args += extra
        args.append(str(dst))

        try:
            magick.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("转换 %s 失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 转换失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        outputs.append(dst)
        progress(index * 100 // total, f"完成 {src.name} → {dst.name}")

    log.info("格式转换完成：%d/%d 个文件成功", len(outputs), total)
    return outputs
