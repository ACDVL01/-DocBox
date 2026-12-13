"""pdfcpu 适配器。

pdfcpu（8.9k star，Apache-2.0，Go 单文件）是 PDF 侧的主力，覆盖
合并 / 拆分 / 删页 / 排序 / 旋转 / 图片转PDF。

下载：https://github.com/pdfcpu/pdfcpu/releases
把 pdfcpu.exe 放到 bin/ 目录即可。
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

from app.core.adapters.base import ToolAdapter


class PdfcpuAdapter(ToolAdapter):
    name = "pdfcpu"
    exe_names = ("pdfcpu.exe", "pdfcpu")
    version_args = ("version",)
    install_hint = (
        "下载地址 https://github.com/pdfcpu/pdfcpu/releases\n"
        "下载 Windows 版 pdfcpu.exe 放到 bin/ 目录"
    )

    # ---------- 页面操作 ----------
    def merge_args(self, dst: Path, sources: Sequence[Path]) -> list[str]:
        """合并。注意 pdfcpu 的合并语法是 `merge 输出 输入...`，输出在前。"""
        return ["merge", str(dst), *[str(p) for p in sources]]

    def split_args(self, src: Path, out_dir: Path, span: int = 1) -> list[str]:
        """按 span 页一份拆分。span=1 即每页一个文件。"""
        return ["split", str(src), str(out_dir), str(span)]

    def split_by_bookmark_args(self, src: Path, out_dir: Path) -> list[str]:
        """按书签拆分。源文件必须含目录（outline），否则 pdfcpu 会报错。"""
        return ["split", "-mode", "bookmark", str(src), str(out_dir)]

    def split_at_pages_args(self, src: Path, out_dir: Path, pages: Sequence[int]) -> list[str]:
        """在指定页码之前断开。pages 里的每个页码都会成为一个新文件的起点。"""
        return ["split", "-mode", "page", str(src), str(out_dir), *[str(p) for p in pages]]

    def trim_args(self, src: Path, dst: Path, page_selection: str) -> list[str]:
        """提取指定页。page_selection 形如 "1-3,7,10-"，支持 even/odd/!排除。"""
        return ["trim", "--pages", page_selection, str(src), str(dst)]

    def rotate_args(self, src: Path, dst: Path, degrees: int, page_selection: str | None = None) -> list[str]:
        """旋转。degrees 只能是 90 / 180 / 270。"""
        args = ["rotate"]
        if page_selection:
            args += ["--pages", page_selection]
        args += [str(src), str(degrees), str(dst)]
        return args

    def collect_args(self, src: Path, dst: Path, page_selection: str) -> list[str]:
        """按自定义顺序重排页面。page_selection 里页码的先后即输出顺序。"""
        return ["collect", "--pages", page_selection, str(src), str(dst)]

    def remove_pages_args(self, src: Path, dst: Path, page_selection: str) -> list[str]:
        """删除指定页。"""
        return ["pages", "remove", "--pages", page_selection, str(src), str(dst)]

    def import_images_args(self, dst: Path, images: Sequence[Path]) -> list[str]:
        """图片转 PDF。"""
        return ["import", str(dst), *[str(p) for p in images]]

    def optimize_args(self, src: Path, dst: Path) -> list[str]:
        """无损优化：去掉重复字体/图片等冗余资源。对扫描件几乎无效。"""
        return ["optimize", str(src), str(dst)]

    def validate_args(self, src: Path) -> list[str]:
        return ["validate", str(src)]

    def info_args(self, src: Path) -> list[str]:
        return ["info", str(src)]

    # ---------- 页数与页码选择器 ----------
    def page_count(self, src: Path) -> int:
        """查 PDF 页数。解析 `pdfcpu info` 输出里的 "Page count: N"。"""
        result = self.run(self.info_args(src))
        for line in result.output.splitlines():
            stripped = line.strip()
            if stripped.lower().startswith("page count:"):
                digits = "".join(ch for ch in stripped if ch.isdigit())
                if digits:
                    return int(digits)
        raise RuntimeError(f"无法解析页数：{src.name}\n{result.tail()}")

    # pdfcpu 页码选择器允许的字符集。含 ! 与 n 两种排除写法，以及 l 表示末页。
    _SELECTION_CHARS = set("0123456789,-!nl ")
    _SELECTION_WORDS = {"even", "odd"}

    @classmethod
    def normalize_selection(cls, text: str, *, required: bool = True) -> str:
        """清洗并校验页码选择器。

        pdfcpu 的语法（页码从 1 开始）：
            even / odd          奇偶页
            3 / 1-5 / 7-        单页、范围、到末页
            !3 / n3             排除某页（n 是 ! 的替代，避免 shell 转义）
            l-3- / -l-3         末 3 页 / 除末 3 页外全部
        返回清洗后的字符串；不合法时抛 ValueError。
        """
        cleaned = "".join(text.split())  # 去掉所有空白
        if not cleaned:
            if required:
                raise ValueError("页码不能为空")
            return ""

        for part in cleaned.split(","):
            if not part:
                raise ValueError(f"页码表达式里有空项：{text!r}")
            lowered = part.lower()
            if lowered in cls._SELECTION_WORDS:
                continue
            if not set(lowered) <= cls._SELECTION_CHARS:
                bad = "".join(sorted(set(lowered) - cls._SELECTION_CHARS))
                raise ValueError(f"页码表达式 {part!r} 含非法字符：{bad}")

        return cleaned
