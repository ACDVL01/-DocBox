"""图片分割 / 拼图 / 水印模块测试。

重点守住三个实测踩出来的坑：
1. 水印字体路径必须用正斜杠，否则 ImageMagick 吃反斜杠导致静默失败
2. -annotate 的 % 必须转义
3. montage 的 -geometry 纵向写法必须带 x 占位

这三个坑的共同特点是「命令成功但结果错误」，最容易漏测。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.image import common as image_common
from app.plugins.image.stitch import core as stitch_core
from app.plugins.image.watermark import core as watermark_core


# ---------- 字体解析 ----------
def test_font_arg_uses_forward_slashes():
    """ImageMagick 会把反斜杠当转义符吃掉，必须转成正斜杠。"""
    result = image_common.font_arg(Path("C:\\Windows\\Fonts\\msyh.ttc"))
    assert result == "C:/Windows/Fonts/msyh.ttc"
    assert "\\" not in result


def test_find_cjk_font_returns_path_or_none():
    """只要求不抛异常；结果取决于当前机器装了什么字体。"""
    font = image_common.find_cjk_font()
    assert font is None or isinstance(font, Path)


def test_require_cjk_font_raises_when_missing(monkeypatch):
    monkeypatch.setattr(image_common, "find_cjk_font", lambda: None)
    with pytest.raises(RuntimeError, match="未找到可用的中文字体"):
        image_common.require_cjk_font()


# ---------- % 转义 ----------
def test_percent_is_escaped():
    assert image_common.escape_annotate_text("100% 完成") == "100%% 完成"


def test_format_specifier_is_escaped():
    """%w 会被替换成图片宽度，不转义就会渲染成数字。"""
    assert image_common.escape_annotate_text("%w") == "%%w"


def test_text_without_percent_untouched():
    assert image_common.escape_annotate_text("测试水印") == "测试水印"


# ---------- 填充色与不透明度 ----------
def test_fill_opacity_full():
    assert watermark_core.fill_with_opacity("白色", 100) == "rgba(255,255,255,1.00)"


def test_fill_opacity_partial():
    assert watermark_core.fill_with_opacity("白色", 40) == "rgba(255,255,255,0.40)"


def test_fill_opacity_clamps_out_of_range():
    assert watermark_core.fill_with_opacity("白色", 500) == "rgba(255,255,255,1.00)"
    assert watermark_core.fill_with_opacity("白色", -10) == "rgba(255,255,255,0.00)"


def test_fill_opacity_unknown_color_falls_back_to_white():
    assert watermark_core.fill_with_opacity("紫色", 100) == "rgba(255,255,255,1.00)"


def test_gravity_covers_nine_positions():
    assert len(watermark_core.GRAVITY) == 9
    assert watermark_core.GRAVITY["居中"] == "center"
    assert watermark_core.GRAVITY["右下"] == "southeast"


# ---------- 水印参数校验 ----------
def test_text_watermark_requires_text(tmp_path: Path):
    with pytest.raises(ValueError, match="内容不能为空"):
        watermark_core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            kind="文字水印",
            text="   ",
        )


def test_image_watermark_requires_path(tmp_path: Path):
    with pytest.raises(ValueError, match="需要选择一张水印图片"):
        watermark_core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            kind="图片水印",
            watermark_image="",
        )


def test_image_watermark_rejects_missing_file(tmp_path: Path):
    with pytest.raises(ValueError, match="水印图片不存在"):
        watermark_core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            kind="图片水印",
            watermark_image=str(tmp_path / "nope.png"),
        )


# ---------- 拼图 geometry ----------
def test_grid_geometry_constrains_both():
    assert stitch_core.build_geometry("网格拼图", 400, 300, 4) == "400x300+4+4"


def test_horizontal_geometry_constrains_height_only():
    """横向只约束高度，宽写成 x 省略。"""
    assert stitch_core.build_geometry("横向拼接", 400, 300, 6) == "x300+6+0"


def test_vertical_geometry_keeps_x_placeholder():
    """纵向写成 "300+0+4" 会被 ImageMagick 判为非法，必须是 "300x+0+4"。"""
    result = stitch_core.build_geometry("纵向拼接", 300, 200, 4)
    assert result == "300x+0+4"
    assert "x" in result


def test_geometry_clamps_negative_gap():
    """负间距无意义，钳到 0 避免生成 "400x300+-5+-5" 这种非法参数。"""
    assert stitch_core.build_geometry("网格拼图", 400, 300, -5) == "400x300+0+0"


# ---------- 拼图 tile ----------
def test_horizontal_tile_uses_image_count():
    assert stitch_core.build_tile("横向拼接", 5, 2) == "5x1"


def test_vertical_tile_uses_image_count():
    assert stitch_core.build_tile("纵向拼接", 5, 2) == "1x5"


def test_grid_tile_uses_requested_columns():
    assert stitch_core.build_tile("网格拼图", 9, 3) == "3x0"


def test_grid_tile_caps_columns_at_image_count():
    """列数超过图片数时按实际张数排，避免生成大片空白。"""
    assert stitch_core.build_tile("网格拼图", 2, 9) == "2x0"


def test_tile_rejects_zero_images():
    with pytest.raises(ValueError, match="至少需要 1 张"):
        stitch_core.build_tile("网格拼图", 0, 2)


def test_stitch_requires_two_images(tmp_path: Path):
    with pytest.raises(ValueError, match="至少需要 2 张"):
        stitch_core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
        )


def test_stitch_empty_returns_empty(tmp_path: Path):
    assert (
        stitch_core.run([], tmp_path, progress=lambda p, m: None, token=_Token())
        == []
    )


# ---------- 分割参数校验 ----------
def test_split_rejects_zero_rows(tmp_path: Path, monkeypatch):
    from app.plugins.image.split import core as split_core

    # 让工具探测通过，只测参数校验分支
    monkeypatch.setattr(split_core, "MagickAdapter", _FakeMagick)
    with pytest.raises(ValueError, match="行数和列数必须大于 0"):
        split_core.run(
            [tmp_path / "a.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            mode="宫格均分",
            rows=0,
            cols=3,
        )


def test_split_empty_returns_empty(tmp_path: Path):
    from app.plugins.image.split import core as split_core

    assert (
        split_core.run([], tmp_path, progress=lambda p, m: None, token=_Token())
        == []
    )


class _Token:
    cancelled = False


class _FakeMagick:
    def require(self):
        return Path("magick.exe")

    def run_checked(self, args, token=None):
        return None
