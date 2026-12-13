"""ImageMagick 适配器。

ImageMagick（18k star）是图片侧的「pdfcpu」：一个 exe 覆盖
压缩 / 格式转换 / EXIF 清除 / 分割 / 拼图 / 水印 全部需求。

便携版下载：https://imagemagick.org/script/download.php
选 ImageMagick-7.x.x-portable-Q16-x64.zip（约 21.6MB），解压后
把整个目录里的文件平铺到本项目 bin/ 下，保证 magick.exe 在 bin/ 根目录。
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

from app.core.adapters.base import ToolAdapter


class MagickAdapter(ToolAdapter):
    name = "ImageMagick"
    exe_names = ("magick.exe", "magick")
    version_args = ("-version",)
    install_hint = (
        "下载地址 https://imagemagick.org/script/download.php\n"
        "选择 portable-Q16-x64 便携版，解压后把文件平铺到 bin/ 目录"
    )

    # ---------- 常用操作参数拼装 ----------
    def convert_args(
        self,
        src: Path,
        dst: Path,
        *,
        strip: bool = False,
        quality: int | None = None,
        resize: str | None = None,
        extra: Sequence[str] = (),
    ) -> list[str]:
        """单图转换 / 压缩 / 清除元数据。

        resize 形如 "1200x"（限宽）、"x800"（限高）、"50%"、"800x600!"（强制）。
        """
        args: list[str] = [str(src)]
        if resize:
            args += ["-resize", resize]
        if quality is not None:
            args += ["-quality", str(quality)]
        if strip:
            # -strip 会一并去掉 EXIF、GPS、ICC 色彩配置
            args.append("-strip")
        args += list(extra)
        args.append(str(dst))
        return args

    def crop_grid_args(
        self, src: Path, dst_pattern: Path, cols: int, rows: int
    ) -> list[str]:
        """把图片切成 cols×rows 宫格。

        -crop 3x3@ 里的 @ 表示「切成 N×M 块」而不是「截取 N×M 区域」，
        输出文件名必须带 %d 占位符，ImageMagick 会自动编号。
        """
        return [str(src), "-crop", f"{cols}x{rows}@", "+repage", str(dst_pattern)]

    def montage_args(
        self,
        sources: Sequence[Path],
        dst: Path,
        *,
        tile: str = "2x2",
        geometry: str = "400x400+4+4",
        background: str = "#ffffff",
    ) -> list[str]:
        """把多张图拼成网格。

        tile    网格排布，如 "3x2"；"999x1" 表示单行（不要用太大的数，会很慢）
        geometry  单格尺寸与间距，如 "400x400+4+4"
        """
        args: list[str] = ["montage"]
        args += [str(p) for p in sources]
        args += ["-tile", tile, "-geometry", geometry, "-background", background]
        args.append(str(dst))
        return args

    def watermark_text_args(
        self,
        src: Path,
        dst: Path,
        text: str,
        *,
        gravity: str = "southeast",
        pointsize: int = 28,
        fill: str = "#ffffff",
        offset: str = "+10+10",
        font: str | None = None,
    ) -> list[str]:
        """文字水印。gravity 取九宫格方位：northwest / north / northeast /
        west / center / east / southwest / south / southeast。
        """
        args: list[str] = [str(src)]
        if font:
            args += ["-font", font]
        args += ["-pointsize", str(pointsize), "-fill", fill]
        args += ["-gravity", gravity, "-annotate", offset, text]
        args.append(str(dst))
        return args

    def parse_progress(self, line: str) -> int | None:
        """配合 -monitor 使用，输出形如 "  25% ..." """
        stripped = line.strip()
        if stripped.endswith("%") or "% " in stripped:
            head = stripped.split("%", 1)[0].strip()
            if head.isdigit():
                return int(head)
        return None
