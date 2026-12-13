"""图片加水印的核心算法。

调用 ImageMagick 的 -annotate（文字）或 -composite（图片水印）。

两个实测踩出来的坑，缺一个水印就会「加了个寂寞」：

1. **必须显式指定中文字体**。当前 ImageMagick 构建没有注册任何字体
   （`magick -list font` 为空）。不传 -font 时命令会成功返回，
   但中文一个字都画不上去——实测变化像素数为 0，是静默失败。

2. **% 必须转义成 %%**。-annotate 把 %w %h %n 当成格式占位符，
   实测「%w」会直接渲染成图片宽度，水印写「100%w」会变成「100400」。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters import MagickAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path
from app.plugins.image import common as image_common

log = get_logger("image.watermark")

SUPPORTED = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".avif",
)

# 九宫格方位，界面文案 → ImageMagick -gravity 值
GRAVITY = {
    "左上": "northwest",
    "正上": "north",
    "右上": "northeast",
    "正左": "west",
    "居中": "center",
    "正右": "east",
    "左下": "southwest",
    "正下": "south",
    "右下": "southeast",
}

COLOR = {
    "白色": (255, 255, 255),
    "黑色": (0, 0, 0),
    "红色": (224, 49, 49),
    "灰色": (134, 142, 150),
    "黄色": (252, 196, 25),
}


def fill_with_opacity(color_name: str, opacity: int) -> str:
    """生成带透明度的填充色，形如 rgba(255,255,255,0.60)。

    文字不透明度必须靠填充色本身的 alpha 来做。不能用
    `-channel A -evaluate multiply` 后处理——那会把**整张图**的 alpha 通道
    一起乘掉，导致原图也变半透明。
    """
    r, g, b = COLOR.get(color_name, (255, 255, 255))
    alpha = max(0.0, min(1.0, opacity / 100.0))
    return f"rgba({r},{g},{b},{alpha:.2f})"


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    kind: str = "文字水印",
    text: str = "",
    watermark_image: str = "",
    position: str = "右下",
    font_size: int = 28,
    color: str = "白色",
    opacity: int = 60,
    offset_x: int = 16,
    offset_y: int = 16,
    scale: int = 25,
) -> list[Path]:
    """批量加水印。返回实际写出的文件列表。

    kind          「文字水印」或「图片水印」
    text          文字内容（文字水印用）
    watermark_image 水印图片路径（图片水印用）
    position      九宫格方位
    opacity       不透明度 1~100
    scale         图片水印相对原图的宽度百分比
    """
    if not files:
        return []

    gravity = GRAVITY.get(position, "southeast")
    fill = fill_with_opacity(color, opacity)
    offset = f"+{max(0, offset_x)}+{max(0, offset_y)}"

    # 文字水印：字体缺失时必须直接报错，不能静默输出一张没水印的图
    font: Path | None = None
    if kind == "文字水印":
        if not text.strip():
            raise ValueError("文字水印的内容不能为空")
        font = image_common.require_cjk_font()
    else:
        if not watermark_image.strip():
            raise ValueError("图片水印需要选择一张水印图片")
        mark = Path(watermark_image)
        if not mark.is_file():
            raise ValueError(f"水印图片不存在：{mark}")

    # 参数全部校验通过后再检查外部工具：否则缺工具时会先抛 ToolNotFound，
    # 把真正的参数错误盖掉（干净环境跑单测也会因此误报）。
    tool = MagickAdapter()
    tool.require()

    outputs: list[Path] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        progress((index - 1) * 100 // total, f"加水印 {src.name}")
        dst = unique_path(out_dir / f"{src.stem}_watermarked{src.suffix}")

        try:
            if kind == "文字水印":
                assert font is not None
                args = [
                    str(src),
                    "-font", image_common.font_arg(font),
                    "-pointsize", str(max(1, font_size)),
                    "-fill", fill,
                    "-gravity", gravity,
                    "-annotate", offset,
                    # 转义必须在最后一步做，且只做一次
                    image_common.escape_annotate_text(text),
                    str(dst),
                ]
            else:
                mark = Path(watermark_image)
                args = [
                    str(src),
                    "(", str(mark), "-resize", f"{max(1, scale)}%",
                    "-channel", "A", "-evaluate", "multiply", f"{opacity / 100:.2f}",
                    "+channel", ")",
                    "-gravity", gravity,
                    "-geometry", offset,
                    "-composite",
                    str(dst),
                ]

            tool.run_checked(args, token=token)
        except InterruptedError:
            break
        except Exception as exc:
            log.error("给 %s 加水印失败：%s", src.name, exc)
            progress(index * 100 // total, f"{src.name} 处理失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        outputs.append(dst)
        progress(index * 100 // total, f"完成 {src.name}")

    log.info("水印完成：%d/%d 个文件成功", len(outputs), total)
    return outputs
