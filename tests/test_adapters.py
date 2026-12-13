"""路径工具与适配器测试。

适配器测试不要求外部工具真的存在 —— 重点是验证
「工具缺失时给出清晰的中文提示，而不是崩溃」。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.adapters import MagickAdapter, PdfcpuAdapter, ToolNotFound, probe_all
from app.core.paths import app_root, bin_dir, human_size, unique_path


# ---------- 路径 ----------
def test_unique_path_keeps_original_when_free(tmp_path: Path):
    target = tmp_path / "out.pdf"
    assert unique_path(target) == target


def test_unique_path_appends_counter(tmp_path: Path):
    (tmp_path / "out.pdf").write_bytes(b"")
    (tmp_path / "out_1.pdf").write_bytes(b"")
    assert unique_path(tmp_path / "out.pdf").name == "out_2.pdf"


def test_unique_path_preserves_extension(tmp_path: Path):
    (tmp_path / "a.tar.gz").write_bytes(b"")
    result = unique_path(tmp_path / "a.tar.gz")
    assert result.suffix == ".gz"


@pytest.mark.parametrize(
    "num,expected",
    [(0, "0 B"), (512, "512 B"), (1024, "1.00 KB"), (1536, "1.50 KB")],
)
def test_human_size(num: int, expected: str):
    assert human_size(num) == expected


def test_bin_dir_is_under_app_root():
    assert bin_dir() == app_root() / "bin"


# ---------- 适配器 ----------
def test_adapters_declare_identity():
    for cls in (MagickAdapter, PdfcpuAdapter):
        assert cls.name
        assert cls.exe_names
        assert cls.install_hint, f"{cls.name} 必须给出安装指引"


def test_probe_all_returns_one_info_per_adapter():
    from app.core.adapters import ALL_ADAPTERS

    infos = probe_all()
    assert len(infos) == len(ALL_ADAPTERS)
    for info in infos:
        assert info.name
        assert isinstance(info.available, bool)
        if not info.available:
            assert info.detail, "工具缺失时必须说明怎么装"


def test_missing_tool_raises_chinese_error(tmp_path: Path):
    """模拟工具未安装：搜索目录为空，且关闭 PATH 回退。"""
    tool = MagickAdapter(search_dir=tmp_path, use_path=False)
    assert tool.locate() is None
    with pytest.raises(ToolNotFound) as exc:
        tool.require()
    message = str(exc.value)
    assert "未检测到" in message
    assert "magick.exe" in message


def test_probe_reports_missing_without_crashing(tmp_path: Path):
    tool = PdfcpuAdapter(search_dir=tmp_path, use_path=False)
    info = tool.probe()
    assert info.available is False
    assert info.name == "pdfcpu"
    assert "pdfcpu.exe" in info.detail


def test_pdfcpu_merge_arg_order():
    """pdfcpu 的合并语法是 输出在前、输入在后，这一点容易写反。"""
    tool = PdfcpuAdapter()
    args = tool.merge_args(Path("out.pdf"), [Path("a.pdf"), Path("b.pdf")])
    assert args == ["merge", "out.pdf", "a.pdf", "b.pdf"]


def test_pdfcpu_split_arg_order():
    tool = PdfcpuAdapter()
    args = tool.split_args(Path("a.pdf"), Path("outdir"), span=3)
    assert args == ["split", "a.pdf", "outdir", "3"]


def test_magick_crop_grid_uses_tile_syntax():
    """-crop 3x3@ 里的 @ 表示切成宫格，不能漏。"""
    tool = MagickAdapter()
    args = tool.crop_grid_args(Path("a.jpg"), Path("out_%d.jpg"), 3, 3)
    assert "-crop" in args
    assert "3x3@" in args
    assert "+repage" in args


def test_magick_strip_flag_present():
    tool = MagickAdapter()
    args = tool.convert_args(Path("a.jpg"), Path("b.jpg"), strip=True, quality=70)
    assert "-strip" in args
    assert args[args.index("-quality") + 1] == "70"
    assert args[-1] == "b.jpg"


def test_magick_parse_progress():
    tool = MagickAdapter()
    assert tool.parse_progress("  25% a.jpg") == 25
    assert tool.parse_progress("  100%") == 100
    assert tool.parse_progress("no progress here") is None
