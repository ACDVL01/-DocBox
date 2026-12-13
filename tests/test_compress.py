"""图片压缩模块测试。

覆盖不依赖外部工具的部分：适配器参数拼装、策略选择、参数校验。
真实压缩效果由手动验收负责，不在单元测试里跑（太慢且依赖 exe）。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.adapters import OxipngAdapter, PngquantAdapter
from app.plugins.image.compress import core


# ---------- 适配器参数 ----------
def test_pngquant_args_put_colors_before_filename():
    """ncolors 是位置参数，必须在选项之后、文件名之前，且用 -- 隔开。"""
    tool = PngquantAdapter()
    args = tool.quantize_args(Path("a.png"), Path("b.png"), colors=64, speed=4)
    assert "64" in args
    assert args.index("64") > args.index("--force")
    assert args.index("64") < args.index("--")
    assert args[-1] == "a.png"


def test_pngquant_args_include_quality_range():
    tool = PngquantAdapter()
    args = tool.quantize_args(
        Path("a.png"), Path("b.png"), quality_min=65, quality_max=80
    )
    assert "--quality=65-80" in args


def test_pngquant_output_uses_equals_form():
    """--output 后面跟空格会被 ncolors 位置参数干扰，必须用等号形式。"""
    tool = PngquantAdapter()
    args = tool.quantize_args(Path("a.png"), Path("b.png"))
    assert any(a.startswith("--output=") for a in args)


def test_pngquant_dither_flag_toggle():
    """关抖动要加 --nofs，这是渐变图的关键救星。"""
    tool = PngquantAdapter()
    with_dither = tool.quantize_args(Path("a.png"), Path("b.png"), dither=True)
    without = tool.quantize_args(Path("a.png"), Path("b.png"), dither=False)
    assert "--nofs" not in with_dither
    assert "--nofs" in without


def test_pngquant_skip_if_larger_flag():
    """是否保留由压缩模块统一判断，适配器不应擅自加 --skip-if-larger。"""
    tool = PngquantAdapter()
    args = tool.quantize_args(Path("a.png"), Path("b.png"), skip_if_larger=False)
    assert "--skip-if-larger" not in args


def test_oxipng_args_order_out_before_input():
    tool = OxipngAdapter()
    args = tool.optimize_args(Path("in.png"), Path("out.png"), level="4")
    assert args[args.index("--out") + 1] == "out.png"
    assert args[-1] == "in.png"


def test_oxipng_level_accepts_max():
    tool = OxipngAdapter()
    args = tool.optimize_args(Path("in.png"), Path("out.png"), level="max")
    assert args[args.index("--opt") + 1] == "max"


# ---------- 策略常量 ----------
def test_png_suffix_detection():
    assert ".png" in core.PNG_SUFFIXES
    assert ".apng" in core.PNG_SUFFIXES
    assert ".jpg" not in core.PNG_SUFFIXES


def test_sampling_map_covers_all_choices():
    assert set(core.SAMPLING) == {"4:4:4", "4:2:2", "4:2:0"}


# ---------- 结果对象 ----------
def test_file_outcome_ratio():
    outcome = core.FileOutcome(
        source=Path("a.png"), output=Path("b.png"), before=1000, after=400
    )
    assert outcome.saved == 600
    assert outcome.ratio == pytest.approx(60.0)


def test_file_outcome_handles_zero_size():
    outcome = core.FileOutcome(
        source=Path("a.png"), output=Path("b.png"), before=0, after=0
    )
    assert outcome.ratio == 0.0


# ---------- 运行期行为 ----------
def test_run_with_empty_files_returns_empty():
    assert core.run([], Path("."), progress=lambda p, m: None, token=_Token()) == []


def test_run_rejects_missing_magick(tmp_path: Path, monkeypatch):
    """ImageMagick 是硬依赖，缺失时必须抛带中文说明的异常。"""
    from app.core.adapters import ToolNotFound

    monkeypatch.setattr(core, "_tools", lambda: (_boom(), None, None))
    with pytest.raises(ToolNotFound):
        core.run(
            [tmp_path / "x.png"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
        )


class _Token:
    cancelled = False


def _boom():
    from app.core.adapters import ToolNotFound

    raise ToolNotFound("未检测到 ImageMagick")
