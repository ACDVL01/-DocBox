"""注册表与加载器测试。

这些测试不依赖任何外部工具，也不需要图形界面。
"""
from __future__ import annotations

import pytest

from app.core.loader import load_plugins
from app.core.registry import (
    CATEGORY_ORDER,
    REGISTRY,
    Param,
    Operation,
    grouped_by_category,
    register,
)


def test_param_rejects_unknown_type():
    with pytest.raises(ValueError, match="不支持"):
        Param("x", "date", "日期")


def test_choice_param_requires_choices():
    with pytest.raises(ValueError, match="必须声明 choices"):
        Param("mode", "choice", "模式")


def test_register_builds_operation():
    @register(
        id="test.dummy",
        label="测试",
        category="系统自检",
        summary="仅用于测试。",
        params=(Param("n", "int", "数量", default=3, minimum=1, maximum=9),),
        accept_ext=(".png",),
    )
    def dummy(files, out_dir, *, progress, token, n):
        return []

    try:
        op = REGISTRY["test.dummy"]
        assert isinstance(op, Operation)
        assert op.params[0].default == 3
        assert op.accepts(".PNG")  # 大小写不敏感
        assert op.accepts(".png")
        assert not op.accepts(".jpg")
    finally:
        REGISTRY.pop("test.dummy", None)


def test_register_rejects_duplicate_id():
    @register(id="test.dup", label="A", category="系统自检", summary="a")
    def first(files, out_dir, *, progress, token):
        return []

    try:
        with pytest.raises(ValueError, match="重复"):

            @register(id="test.dup", label="B", category="系统自检", summary="b")
            def second(files, out_dir, *, progress, token):
                return []

    finally:
        REGISTRY.pop("test.dup", None)


def test_empty_accept_ext_allows_anything():
    op = Operation(
        id="x",
        label="x",
        category="系统自检",
        summary="x",
        params=(),
        func=lambda *a, **k: [],
        accept_ext=(),
    )
    assert op.accepts(".whatever")


def test_loader_discovers_plugins():
    load_plugins()
    assert len(REGISTRY) > 0, "插件加载后注册表不应为空"
    assert "demo.fake_task" in REGISTRY, "自检任务未加载"
    assert "image.strip_exif" in REGISTRY, "EXIF 清除模块未加载"
    assert "pdf.merge" in REGISTRY, "PDF 合并模块未加载"


def test_grouped_by_category_respects_order():
    load_plugins()
    groups = grouped_by_category()
    names = [name for name, _ in groups]
    present = [n for n in CATEGORY_ORDER if n in names]
    assert names[: len(present)] == present, "分类顺序应遵循 CATEGORY_ORDER"
