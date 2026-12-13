"""PDF 四个模块（拆分 / 旋转 / 删页 / 排序）测试。

覆盖不依赖外部工具的纯逻辑：页码选择器校验、倒序区间展开、
参数拼装、断开位置解析。这些是本轮最容易出错的地方。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.adapters import PdfcpuAdapter
from app.plugins.pdf import common
from app.plugins.pdf.reorder import core as reorder_core
from app.plugins.pdf.rotate import core as rotate_core
from app.plugins.pdf.split import core as split_core


# ---------- 页码选择器校验 ----------
def test_selection_strips_all_whitespace():
    assert PdfcpuAdapter.normalize_selection(" 1 , 3 - 5 ") == "1,3-5"


def test_selection_accepts_even_odd():
    assert PdfcpuAdapter.normalize_selection("even") == "even"
    assert PdfcpuAdapter.normalize_selection("ODD") == "ODD"


def test_selection_accepts_exclusion_forms():
    """! 和 n 都是排除写法，l 表示末页。"""
    for text in ("!3", "n3", "1-", "-5", "l-3-", "-l-3", "2-l-1"):
        assert PdfcpuAdapter.normalize_selection(text) == text


def test_selection_rejects_empty_when_required():
    with pytest.raises(ValueError, match="不能为空"):
        PdfcpuAdapter.normalize_selection("   ", required=True)


def test_selection_allows_empty_when_optional():
    assert PdfcpuAdapter.normalize_selection("  ", required=False) == ""


def test_selection_rejects_garbage():
    with pytest.raises(ValueError, match="非法字符"):
        PdfcpuAdapter.normalize_selection("1,abc")


def test_selection_rejects_empty_item():
    with pytest.raises(ValueError, match="空项"):
        PdfcpuAdapter.normalize_selection("1,,2")


# ---------- 倒序区间展开（pdfcpu 的坑） ----------
def test_descending_range_expands():
    """pdfcpu 把 10-1 当空区间，必须展开成显式降序。"""
    assert reorder_core.expand_descending("10-1") == "10,9,8,7,6,5,4,3,2,1"


def test_ascending_range_untouched():
    assert reorder_core.expand_descending("1-5") == "1-5"


def test_open_ended_range_untouched():
    """10- 是「到末页」，不能当成倒序区间。"""
    assert reorder_core.expand_descending("10-") == "10-"
    assert reorder_core.expand_descending("l-3-") == "l-3-"


def test_mixed_selection_expands_only_descending_part():
    assert reorder_core.expand_descending("3,1,10-8") == "3,1,10,9,8"


def test_huge_descending_range_left_alone():
    """跨度过大的写法交给 pdfcpu 报错，不在这里展开成几万个参数。"""
    assert reorder_core.expand_descending("99999-1") == "99999-1"


def test_single_page_not_a_range():
    assert reorder_core.expand_descending("5") == "5"
    assert reorder_core.expand_descending("5-5") == "5-5"


# ---------- 旋转角度 ----------
def test_rotate_degrees_mapping():
    assert rotate_core.DEGREES["顺时针 90°"] == 90
    assert rotate_core.DEGREES["顺时针 180°"] == 180
    assert rotate_core.DEGREES["顺时针 270°（逆时针 90°）"] == 270


def test_rotate_rejects_unknown_direction(tmp_path: Path):
    with pytest.raises(ValueError, match="不支持的旋转方向"):
        rotate_core.run(
            [tmp_path / "a.pdf"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            direction="斜着转",
        )


# ---------- 拆分断开位置 ----------
def test_break_pages_parses():
    assert split_core._parse_break_pages("5,10") == [5, 10]


def test_break_pages_sorts_and_dedupes():
    assert split_core._parse_break_pages("10,5,5") == [5, 10]


def test_break_pages_drops_page_one():
    """在第 1 页之前断开等于不拆，应忽略。"""
    assert split_core._parse_break_pages("1,5") == [5]


def test_break_pages_rejects_non_numeric():
    with pytest.raises(ValueError, match="不是正整数"):
        split_core._parse_break_pages("5,abc")


def test_break_pages_empty():
    assert split_core._parse_break_pages("  ") == []


# ---------- 公共工具 ----------
def test_fresh_subdir_avoids_collision(tmp_path: Path):
    first = common.fresh_subdir(tmp_path, "doc_拆分")
    second = common.fresh_subdir(tmp_path, "doc_拆分")
    assert first != second
    assert first.is_dir() and second.is_dir()


def test_collect_new_returns_only_added(tmp_path: Path):
    before = common.snapshot(tmp_path)
    (tmp_path / "new.pdf").write_bytes(b"x")
    assert [p.name for p in common.collect_new(tmp_path, before)] == ["new.pdf"]


def test_collect_new_sorted_by_name(tmp_path: Path):
    before = common.snapshot(tmp_path)
    for name in ("c.pdf", "a.pdf", "b.pdf"):
        (tmp_path / name).write_bytes(b"x")
    assert [p.name for p in common.collect_new(tmp_path, before)] == [
        "a.pdf",
        "b.pdf",
        "c.pdf",
    ]


def test_collect_new_handles_missing_dir(tmp_path: Path):
    assert common.collect_new(tmp_path / "nope", set()) == []


# ---------- 适配器参数拼装 ----------
def test_remove_pages_uses_double_dash_pages():
    """pdfcpu 是 Cobra 框架，长选项必须写 --pages，写成 -pages 会被当位置参数。"""
    tool = PdfcpuAdapter()
    args = tool.remove_pages_args(Path("a.pdf"), Path("b.pdf"), "2,4-6")
    assert "--pages" in args
    assert "-pages" not in args


def test_collect_uses_double_dash_pages():
    tool = PdfcpuAdapter()
    args = tool.collect_args(Path("a.pdf"), Path("b.pdf"), "3,1,2")
    assert "--pages" in args
    assert "-pages" not in args


def test_rotate_omits_pages_when_all():
    tool = PdfcpuAdapter()
    args = tool.rotate_args(Path("a.pdf"), Path("b.pdf"), 90)
    assert "--pages" not in args


def test_rotate_includes_pages_when_selected():
    tool = PdfcpuAdapter()
    args = tool.rotate_args(Path("a.pdf"), Path("b.pdf"), 90, "odd")
    assert args[args.index("--pages") + 1] == "odd"


def test_split_span_arg_order():
    tool = PdfcpuAdapter()
    assert tool.split_args(Path("a.pdf"), Path("d"), 3) == ["split", "a.pdf", "d", "3"]


def test_split_bookmark_mode():
    tool = PdfcpuAdapter()
    args = tool.split_by_bookmark_args(Path("a.pdf"), Path("d"))
    assert args[args.index("-mode") + 1] == "bookmark"


class _Token:
    cancelled = False
