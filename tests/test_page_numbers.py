"""PDF 加页码模块测试。

重点覆盖位置计算和格式模板——这两处算错了页码会跑到页面外，
而 PyMuPDF 不会报错，只会静默画出一个看不见的页码。
"""
from __future__ import annotations

import pytest

from app.plugins.pdf.page_numbers import core


# ---------- 格式模板 ----------
def test_all_formats_render():
    assert core.format_text("仅页码", 3, 10) == "3"
    assert core.format_text("第 N 页", 3, 10) == "第 3 页"
    assert core.format_text("N / 总页数", 3, 10) == "3 / 10"
    assert core.format_text("- N -", 3, 10) == "- 3 -"
    assert core.format_text("Page N", 3, 10) == "Page 3"


def test_unknown_format_raises():
    with pytest.raises(ValueError, match="不支持的页码格式"):
        core.format_text("自定义 {n}", 1, 1)


def test_font_is_cjk_capable():
    """helv 画中文会静默丢字形，必须用 china-ss。"""
    assert core.FONT_NAME == "china-ss"


def test_all_positions_are_six():
    assert len(core.POSITIONS) == 6


# ---------- 位置计算 ----------
def test_bottom_center_is_horizontally_centered():
    x, y = core.compute_point(400, 560, 20, 14, "center", "bottom", 28)
    assert x == pytest.approx(190.0)  # (400-20)/2
    assert y == 560 - 28  # 基线贴底边距


def test_bottom_right_aligns_to_right_margin():
    x, _ = core.compute_point(400, 560, 20, 14, "right", "bottom", 28)
    assert x == pytest.approx(400 - 28 - 20)


def test_bottom_left_starts_at_margin():
    x, _ = core.compute_point(400, 560, 20, 14, "left", "bottom", 28)
    assert x == pytest.approx(28.0)


def test_top_baseline_accounts_for_font_height():
    """insert_text 的 y 是基线，顶部对齐必须自己加字号，否则字会贴到页面外。"""
    _, y = core.compute_point(400, 560, 20, 14, "center", "top", 28)
    assert y == 28 + 14


def test_bottom_baseline_stays_inside_page():
    """基线必须在页高之内，否则文字下半截会被裁掉。"""
    _, y = core.compute_point(400, 560, 20, 14, "center", "bottom", 28)
    assert 0 < y < 560


def test_zero_margin_still_inside_page():
    """边距 0 时基线不能正好压在底边上，否则下伸部会被裁掉。"""
    _, y = core.compute_point(400, 560, 20, 14, "center", "bottom", 0)
    assert y == pytest.approx(560 - 14 * 0.3)  # 至少留出下伸部
    assert y < 560


def test_normal_margin_is_respected():
    """边距足够大时按用户给的值，不被下伸部规则覆盖。"""
    _, y = core.compute_point(400, 560, 20, 14, "center", "bottom", 28)
    assert y == 560 - 28


def test_huge_margin_does_not_go_negative():
    """边距比页面还大时不能算出负坐标。"""
    x, y = core.compute_point(400, 560, 20, 14, "right", "bottom", 9999)
    assert x >= 0
    assert y >= 14


def test_text_wider_than_page_clamps_to_zero():
    x, _ = core.compute_point(100, 560, 500, 14, "center", "bottom", 28)
    assert x == 0.0


# ---------- 参数校验 ----------
def test_unknown_position_raises(tmp_path):
    with pytest.raises(ValueError, match="不支持的位置"):
        core.run(
            [tmp_path / "a.pdf"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            position="正中间偏左一点",
        )


def test_unknown_format_raises(tmp_path):
    with pytest.raises(ValueError, match="不支持的页码格式"):
        core.run(
            [tmp_path / "a.pdf"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            page_format="自定义",
        )


def test_empty_files_returns_empty(tmp_path):
    assert (
        core.run([], tmp_path, progress=lambda p, m: None, token=_Token()) == []
    )


def test_colors_are_rgb_triples():
    for name, rgb in core.COLORS.items():
        assert len(rgb) == 3, f"{name} 应是 RGB 三元组"
        assert all(0.0 <= v <= 1.0 for v in rgb), f"{name} 的分量应在 0~1"


class _Token:
    cancelled = False
