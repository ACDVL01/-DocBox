"""oxipng 适配器。

oxipng（4.4k star，MIT）做 PNG 无损重压。实测结论：
    - 单独用只省 11%~25%
    - 接在 pngquant 之后，相对量化输出还能再省约 12%
所以正确用法是 pngquant 量化 → oxipng 重压 两步串行。

下载：https://github.com/oxipng/oxipng/releases
选 oxipng-x.x.x-x86_64-pc-windows-msvc.zip，解压后把 oxipng.exe 放到 bin/。
"""
from __future__ import annotations

from pathlib import Path

from app.core.adapters.base import ToolAdapter


class OxipngAdapter(ToolAdapter):
    name = "oxipng"
    exe_names = ("oxipng.exe", "oxipng")
    version_args = ("--version",)
    install_hint = (
        "下载地址 https://github.com/oxipng/oxipng/releases\n"
        "选 x86_64-pc-windows-msvc 版本，解压后把 oxipng.exe 放到 bin/ 目录"
    )

    def optimize_args(
        self,
        src: Path,
        dst: Path,
        *,
        level: str = "4",
        strip: str = "safe",
        threads: int = 0,
        force: bool = False,
    ) -> list[str]:
        """无损重压 PNG。

        level   优化档位 0~6 或 max。2 很快，4 均衡，6 慢但收益递减。
        strip   safe（默认，保留色彩配置）/ all（全部剥离，会把 APNG 变普通 PNG）
        threads 线程数，0 表示自动
        force   输出比输入大时也照样写出（默认不写）
        """
        args: list[str] = ["--opt", str(level)]
        if strip in ("safe", "all"):
            args += ["--strip", strip]
        if threads > 0:
            args += ["--threads", str(threads)]
        if force:
            args.append("--force")
        args += ["--quiet", "--out", str(dst), str(src)]
        return args

    def parse_progress(self, line: str) -> int | None:
        return None
