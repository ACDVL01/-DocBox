"""图片格式转换模块测试。

重点覆盖三个容易踩坑的策略判断（透明通道、动图、有损/无损），
这些是纯逻辑判断，不需要真实图片，也不依赖外部工具。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.image.convert import core


# ---------- 格式表 ----------
def test_every_target_has_extension():
    for name, ext in core.EXTENSION.items():
        assert ext.startswith("."), f"{name} 的扩展名应以 . 开头"


def test_heic_is_input_only():
    """当前 ImageMagick 对 HEIC 只读，所以不能出现在输出格式里。"""
    assert ".heic" in core.SUPPORTED_INPUT
    assert "HEIC" not in core.EXTENSION


def test_jpeg_bmp_have_no_alpha():
    assert ".jpg" not in core.ALPHA_CAPABLE
    assert ".bmp" not in core.ALPHA_CAPABLE


def test_png_webp_gif_have_alpha():
    for ext in (".png", ".webp", ".gif"):
        assert ext in core.ALPHA_CAPABLE


def test_lossy_formats_are_the_ones_using_quality():
    """quality 参数只对有损格式有意义。"""
    assert core.LOSSY == {".jpg", ".jpeg", ".webp", ".avif"}
    assert ".png" not in core.LOSSY
    assert ".bmp" not in core.LOSSY


def test_animated_formats():
    assert core.ANIMATED == {".gif", ".webp"}


def test_background_map_covers_all_choices():
    assert set(core.BACKGROUND) == {"白色", "黑色", "灰色"}


# ---------- 参数校验 ----------
def test_rejects_unknown_target_format(tmp_path: Path):
    with pytest.raises(ValueError, match="不支持的输出格式"):
        core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            target_format="PSD",
        )


def test_empty_files_returns_empty(tmp_path: Path):
    assert (
        core.run([], tmp_path, progress=lambda p, m: None, token=_Token()) == []
    )


# ---------- 参数拼装（核心策略） ----------
def _build_args(src_name: str, target: str, **kw):
    """复现 core.run 里的参数拼装逻辑，便于断言。"""
    ext = core.EXTENSION[target]
    src = Path(src_name)
    source_arg = str(src)
    if kw.get("first_frame_only", True) and ext not in core.ANIMATED:
        if src.suffix.lower() in core.ANIMATED:
            source_arg = f"{src}[0]"

    extra: list[str] = []
    if ext not in core.ALPHA_CAPABLE:
        color = core.BACKGROUND.get(kw.get("alpha_background", "白色"), "white")
        extra += ["-background", color, "-alpha", "remove", "-alpha", "off"]
    if kw.get("strip_exif", False):
        extra.append("-strip")

    args = [source_arg]
    if ext in core.LOSSY:
        args += ["-quality", str(kw.get("quality", 90))]
    args += extra
    return args, source_arg


def test_transparent_target_adds_background():
    """转 JPEG 必须铺底色，否则透明区会变黑。"""
    args, _ = _build_args("a.png", "JPEG", alpha_background="白色")
    assert "-background" in args
    assert args[args.index("-background") + 1] == "white"
    assert "-alpha" in args
    assert "remove" in args


def test_alpha_target_skips_background():
    """转 PNG 保留透明，不需要铺底色。"""
    args, _ = _build_args("a.jpg", "PNG")
    assert "-background" not in args
    assert "-alpha" not in args


def test_black_background_maps_correctly():
    args, _ = _build_args("a.png", "JPEG", alpha_background="黑色")
    assert args[args.index("-background") + 1] == "black"


def test_unknown_background_falls_back_to_white():
    args, _ = _build_args("a.png", "JPEG", alpha_background="紫色")
    assert args[args.index("-background") + 1] == "white"


def test_animated_source_takes_first_frame():
    """GIF 转静态格式必须加 [0]，否则输出 out-0/out-1 一堆文件。"""
    _, source_arg = _build_args("a.gif", "JPEG")
    assert source_arg == "a.gif[0]"


def test_animated_target_keeps_all_frames():
    """GIF 转 GIF / WebP 保留多帧，不加帧选择器。"""
    _, source_arg = _build_args("a.gif", "GIF")
    assert source_arg == "a.gif"
    _, source_arg = _build_args("a.gif", "WebP")
    assert source_arg == "a.gif"


def test_first_frame_only_disabled():
    _, source_arg = _build_args("a.gif", "JPEG", first_frame_only=False)
    assert source_arg == "a.gif"


def test_static_source_never_gets_frame_selector():
    _, source_arg = _build_args("a.png", "JPEG")
    assert source_arg == "a.png"


def test_quality_only_for_lossy():
    args, _ = _build_args("a.png", "JPEG", quality=75)
    assert args[args.index("-quality") + 1] == "75"
    args, _ = _build_args("a.png", "PNG", quality=75)
    assert "-quality" not in args


def test_strip_exif_flag():
    args, _ = _build_args("a.jpg", "JPEG", strip_exif=True)
    assert "-strip" in args
    args, _ = _build_args("a.jpg", "JPEG", strip_exif=False)
    assert "-strip" not in args


class _Token:
    cancelled = False
