"""pngquant 适配器。

pngquant（5.8k star，GPL-3.0）把 32 位 RGBA PNG 量化成 8 位调色板 PNG，
实测一步就能省 66%~77% 体积，是 PNG 有损压缩的核心。

下载：https://pngquant.org/pngquant-windows.zip
解压后把 pngquant.exe 放到 bin/ 目录。

重要：pngquant 的退出码有特殊语义，不能一律当失败处理
    0   成功
    98  --skip-if-larger 生效：压缩后比原图大，未写出文件
    99  质量低于 --quality 的下限，未写出文件
    其他  真正的错误
"""
from __future__ import annotations

from pathlib import Path

from app.core.adapters.base import ToolAdapter, ToolResult

EXIT_SKIPPED_LARGER = 98
EXIT_QUALITY_TOO_LOW = 99


class PngquantAdapter(ToolAdapter):
    name = "pngquant"
    exe_names = ("pngquant.exe", "pngquant")
    version_args = ("--version",)
    install_hint = (
        "下载地址 https://pngquant.org/pngquant-windows.zip\n"
        "解压后把 pngquant.exe 放到 bin/ 目录"
    )

    def quantize_args(
        self,
        src: Path,
        dst: Path,
        *,
        colors: int = 256,
        quality_min: int = 0,
        quality_max: int = 100,
        speed: int = 4,
        strip: bool = True,
        skip_if_larger: bool = True,
        dither: bool = True,
    ) -> list[str]:
        """量化 PNG。

        colors       最大颜色数，2~256。256 画质最好，64 以下色带明显。
        quality_min  质量下限，达不到就不写文件（退出码 99）
        quality_max  质量上限，pngquant 会用满足它的最少颜色数
        speed        1（暴力搜索，画质最好）~ 11（最快）。默认 3。
        dither       是否启用 Floyd-Steinberg 抖动。平滑渐变图关掉抖动能大幅减小体积。
        """
        args: list[str] = [
            f"--quality={quality_min}-{quality_max}",
            f"--speed={speed}",
            f"--output={dst}",
            "--force",
        ]
        if strip:
            args.append("--strip")
        if not dither:
            args.append("--nofs")
        if skip_if_larger:
            args.append("--skip-if-larger")
        # ncolors 是位置参数，必须放在选项之后、文件名之前
        args.append(str(colors))
        args.append("--")  # 防止文件名以 - 开头被当成选项
        args.append(str(src))
        return args

    def quantize(
        self,
        src: Path,
        dst: Path,
        *,
        colors: int = 256,
        quality_min: int = 0,
        quality_max: int = 100,
        speed: int = 4,
        strip: bool = True,
        skip_if_larger: bool = True,
        dither: bool = True,
        token=None,
    ) -> tuple[bool, ToolResult]:
        """执行量化。返回 (是否写出了文件, 执行结果)。

        退出码 98/99 视为「主动跳过」而非失败，调用方应回退到其他方案。
        """
        result = self.run(
            self.quantize_args(
                src,
                dst,
                colors=colors,
                quality_min=quality_min,
                quality_max=quality_max,
                speed=speed,
                strip=strip,
                skip_if_larger=skip_if_larger,
                dither=dither,
            ),
            token=token,
        )

        if result.returncode == 0:
            return dst.exists(), result
        if result.returncode in (EXIT_SKIPPED_LARGER, EXIT_QUALITY_TOO_LOW):
            # 不是错误：pngquant 认为不值得压缩
            return False, result
        raise RuntimeError(
            f"{self.name} 执行失败（退出码 {result.returncode}）\n{result.tail()}"
        )

    def parse_progress(self, line: str) -> int | None:
        return None  # pngquant 单文件处理无进度输出
