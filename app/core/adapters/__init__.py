"""外部工具适配器。

每个适配器负责一个外部 exe 的探测、参数拼装与执行。
"""
from app.core.adapters.base import (
    ToolAdapter,
    ToolInfo,
    ToolNotFound,
    ToolResult,
)
from app.core.adapters.ffmpeg import FFmpegAdapter, FFprobeAdapter
from app.core.adapters.magick import MagickAdapter
from app.core.adapters.oxipng import OxipngAdapter
from app.core.adapters.pdfcpu import PdfcpuAdapter
from app.core.adapters.pngquant import PngquantAdapter

# 所有已接入的外部工具。界面的「外部工具状态」对话框会遍历这里。
ALL_ADAPTERS: tuple[type[ToolAdapter], ...] = (
    MagickAdapter,
    PdfcpuAdapter,
    PngquantAdapter,
    OxipngAdapter,
    FFmpegAdapter,
    FFprobeAdapter,
)


def probe_all() -> list[ToolInfo]:
    """探测全部外部工具的可用性。"""
    return [cls().probe() for cls in ALL_ADAPTERS]


__all__ = [
    "ALL_ADAPTERS",
    "FFmpegAdapter",
    "FFprobeAdapter",
    "MagickAdapter",
    "OxipngAdapter",
    "PdfcpuAdapter",
    "PngquantAdapter",
    "ToolAdapter",
    "ToolInfo",
    "ToolNotFound",
    "ToolResult",
    "probe_all",
]
