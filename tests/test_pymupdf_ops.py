"""PyMuPDF 相关模块（PDF 转图片 / 图片转 PDF）与页码解析测试。

重点守住实测踩出来的坑：
1. Pixmap.save 的参数名是 jpg_quality，不是 quality
2. PyMuPDF 不支持 WebP 输出，必须转 PIL
3. convert_to_pdf() 会读图片 DPI 元数据，导致「按原图尺寸」被缩放
"""
from __future__ import annotations

import pytest

from app.plugins.image.to_pdf import core as to_pdf_core
from app.plugins.pdf import common as pdf_common
from app.plugins.pdf.to_images import core as to_images_core


# ---------- 页码解析（1 起始 → 0 起始） ----------
def test_empty_means_all_pages():
    assert pdf_common.parse_page_range("", 5) == [0, 1, 2, 3, 4]


def test_single_page():
    assert pdf_common.parse_page_range("3", 5) == [2]


def test_range():
    assert pdf_common.parse_page_range("1-3", 5) == [0, 1, 2]


def test_open_ended_to_last():
    assert pdf_common.parse_page_range("3-", 5) == [2, 3, 4]


def test_open_ended_from_first():
    assert pdf_common.parse_page_range("-2", 5) == [0, 1]


def test_even_and_odd_are_one_based():
    """even 是「第 2、4 页」即索引 1、3，不是索引 2、4。"""
    assert pdf_common.parse_page_range("even", 5) == [1, 3]
    assert pdf_common.parse_page_range("odd", 5) == [0, 2, 4]


def test_combined_expressions():
    assert pdf_common.parse_page_range("1,3-4", 5) == [0, 2, 3]


def test_whitespace_ignored():
    assert pdf_common.parse_page_range(" 1 , 3 - 4 ", 5) == [0, 2, 3]


def test_duplicates_removed_keeping_order():
    assert pdf_common.parse_page_range("3,1,3", 5) == [2, 0]


def test_out_of_range_raises():
    with pytest.raises(ValueError, match="超出范围"):
        pdf_common.parse_page_range("1-99", 5)


def test_zero_page_raises():
    with pytest.raises(ValueError, match="超出范围"):
        pdf_common.parse_page_range("0", 5)


def test_reversed_range_raises():
    with pytest.raises(ValueError, match="起止颠倒"):
        pdf_common.parse_page_range("4-2", 5)


def test_empty_item_raises():
    with pytest.raises(ValueError, match="空项"):
        pdf_common.parse_page_range("1,,2", 5)


def test_empty_page_count_raises():
    with pytest.raises(ValueError, match="没有页面"):
        pdf_common.parse_page_range("1", 0)


def test_empty_required_raises():
    with pytest.raises(ValueError, match="不能为空"):
        pdf_common.parse_page_range("", 5, allow_empty=False)


# ---------- PDF 转图片 ----------
def test_format_tables_consistent():
    assert set(to_images_core.FORMAT_EXT) == set(to_images_core.FORMAT_QUALITY)


def test_png_has_no_quality():
    """PNG 是无损格式，不传质量参数。"""
    assert to_images_core.FORMAT_QUALITY["PNG"] is None
    assert to_images_core.FORMAT_EXT["PNG"] == ".png"


def test_jpeg_and_webp_have_quality():
    assert to_images_core.FORMAT_QUALITY["JPEG"] > 0
    assert to_images_core.FORMAT_QUALITY["WebP"] > 0


def test_empty_files_returns_empty(tmp_path):
    assert (
        to_images_core.run([], tmp_path, progress=lambda p, m: None, token=_Token())
        == []
    )


# ---------- 图片转 PDF ----------
def test_page_sizes_are_points():
    """A4 是 595×842 点，不是毫米。"""
    assert to_pdf_core.PAGE_SIZES["A4 纵向"] == (595.0, 842.0)
    assert to_pdf_core.PAGE_SIZES["A4 横向"] == (842.0, 595.0)


def test_landscape_is_width_greater_than_height():
    for name, (w, h) in to_pdf_core.PAGE_SIZES.items():
        if "横向" in name:
            assert w > h, f"{name} 应是宽大于高"
        else:
            assert h > w, f"{name} 应是高大于宽"


def test_fit_rect_subtracts_margin():
    x0, y0, x1, y1 = to_pdf_core._fit_rect(595, 842, 40)
    assert (x0, y0, x1, y1) == (40, 40, 555, 802)


def test_fit_rect_zero_margin():
    assert to_pdf_core._fit_rect(595, 842, 0) == (0, 0, 595, 842)


def test_fit_rect_never_inverts_on_huge_margin():
    """边距比页面还大时也不能算出负数宽高，否则 PyMuPDF 会报错。"""
    x0, y0, x1, y1 = to_pdf_core._fit_rect(100, 100, 500)
    assert x1 > x0 and y1 > y0


def test_unknown_page_size_raises(tmp_path):
    with pytest.raises(ValueError, match="不支持的纸张"):
        to_pdf_core.run(
            [tmp_path / "a.jpg"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            page_size="B5 什么鬼",
        )


def test_empty_files_returns_empty(tmp_path):
    assert (
        to_pdf_core.run([], tmp_path, progress=lambda p, m: None, token=_Token())
        == []
    )


class _Token:
    cancelled = False
