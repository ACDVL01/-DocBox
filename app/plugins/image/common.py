"""图片模块的公共工具：中文字体解析。

**为什么需要这个**：实测发现 ImageMagick 当前构建没有注册任何字体
（`magick -list font` 为空）。不显式指定 `-font` 时，命令会返回成功，
但中文水印**一个像素都不会画上去**——这是静默失败，比报错更难排查。

所以中文水印必须显式给字体文件路径。本模块按优先级查找系统里的 CJK 字体，
找不到时明确告知，而不是让用户得到一张「加了水印但看不见」图。

铁律：本文件不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path

from app.core.logger import get_logger
from app.core.paths import resources_dir

log = get_logger("image.common")

# 按显示效果排序的候选字体。微软雅黑最清晰，等线是 Win10+ 默认。
_WINDOWS_FONTS = (
    "msyh.ttc",  # 微软雅黑
    "msyhbd.ttc",  # 微软雅黑粗体
    "Deng.ttf",  # 等线
    "simhei.ttf",  # 黑体
    "simsun.ttc",  # 宋体
)
_FONT_DIRS = (
    Path("C:/Windows/Fonts"),
    Path("/System/Library/Fonts"),  # macOS 备用
    Path("/usr/share/fonts"),  # Linux 备用
)


def find_cjk_font() -> Path | None:
    """找一个可用的中文字体文件。

    查找顺序：项目自带 resources/fonts/ → 系统字体目录。
    找不到返回 None，调用方必须给出明确提示，不能静默继续。
    """
    bundled = resources_dir() / "fonts"
    if bundled.is_dir():
        for name in _WINDOWS_FONTS:
            candidate = bundled / name
            if candidate.is_file():
                return candidate
        for candidate in sorted(bundled.glob("*.tt*")):
            if candidate.is_file():
                return candidate

    for directory in _FONT_DIRS:
        if not directory.is_dir():
            continue
        for name in _WINDOWS_FONTS:
            candidate = directory / name
            if candidate.is_file():
                return candidate

    return None


def require_cjk_font() -> Path:
    """拿字体，缺失时抛带明确说明的异常。"""
    font = find_cjk_font()
    if font is None:
        raise RuntimeError(
            "未找到可用的中文字体，水印会显示不出来。\n"
            "解决办法：把任意中文字体（.ttf / .ttc，例如微软雅黑 msyh.ttc）"
            "复制到程序目录的 resources/fonts/ 下。"
        )
    log.debug("使用字体：%s", font)
    return font


def font_arg(font: Path) -> str:
    """把字体路径转成能安全传给 ImageMagick -font 的形式。

    **必须用正斜杠**。ImageMagick 的选项解析把反斜杠当转义符，
    `C:\\Windows\\Fonts\\msyh.ttc` 会被吃成 `C:WindowsFontsmsyh.ttc`，
    而它只报 warning 不报错——结果是命令成功但水印一个像素都没画上去，
    属于静默失败，极难排查。

    实测：传正斜杠路径时渲染正常（2459 个像素变化），
    传反斜杠路径时 0 像素变化且只有一行 warning。
    """
    return font.as_posix()


def escape_annotate_text(text: str) -> str:
    """转义 ImageMagick -annotate 的格式字符。

    -annotate 会把 %w %h %n 等当成格式占位符替换成图片属性。实测
    「%w」会直接渲染成图片宽度（400），所以「100%w」会变成「100400」。
    把 % 写成 %% 才能显示字面量百分号。
    """
    return text.replace("%", "%%")
