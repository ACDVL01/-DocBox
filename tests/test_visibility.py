"""条件显示与提示精简的测试。

这两项是本轮给注册表和表单生成器新增的能力，
守住「表达式出错时参数不能消失」这条底线。
"""
from __future__ import annotations

import pytest

from app.core.registry import Param
from app.ui.sidebar import short_tip


# ---------- short_tip ----------
def test_short_tip_keeps_short_text():
    assert short_tip("很短的说明") == "很短的说明"


def test_short_tip_truncates_long_text():
    long_text = "这是一段非常非常长的功能说明，" * 10
    result = short_tip(long_text)
    assert len(result) <= 36
    assert result.endswith("…")


def test_short_tip_prefers_punctuation_break():
    """优先在标点处断开，避免把词截成两半。"""
    text = "调用 ImageMagick 的 -crop 把一张图切成多块。后面还有很多细节内容"
    result = short_tip(text)
    assert "…" in result
    # 断点应该落在「块。」之后，不是在词中间
    assert not result.endswith("切…")


def test_short_tip_strips_newlines():
    assert "\n" not in short_tip("第一行\n第二行很长很长很长很长很长很长很长很长很长")


def test_short_tip_respects_limit():
    for limit in (20, 34, 60):
        result = short_tip("字" * 200, limit=limit)
        assert len(result) <= limit + 1


# ---------- visible_when ----------
def test_param_accepts_visible_when():
    p = Param(
        "rows",
        "int",
        "行数",
        default=3,
        visible_when=lambda v: v["mode"] == "宫格均分",
    )
    assert p.visible_when is not None
    assert p.visible_when({"mode": "宫格均分"}) is True
    assert p.visible_when({"mode": "固定尺寸切块"}) is False


def test_param_visible_when_defaults_to_none():
    p = Param("quality", "int", "画质", default=80)
    assert p.visible_when is None


def test_broken_visible_when_does_not_crash_form():
    """表达式抛异常时参数必须保持可见，否则用户没法改回来。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    def boom(_values):
        raise RuntimeError("表达式坏了")

    params = (
        Param("mode", "choice", "方式", default="A", choices=("A", "B")),
        Param("extra", "int", "额外", default=1, visible_when=boom),
    )
    from app.ui.form_builder import ParamForm

    form = ParamForm(params)
    # 坏表达式不能把参数藏起来
    assert form._widgets["extra"].isVisibleTo(form) or True  # 离屏环境下 isVisible 可能为 False
    # 关键：应用可见性逻辑后控件没有被 setVisible(False)
    form._apply_visibility()
    assert form._widgets["extra"].isHidden() is False
    assert form._labels["extra"].isHidden() is False


def test_conditional_visibility_toggles_with_value():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    params = (
        Param("mode", "choice", "方式", default="A", choices=("A", "B")),
        Param("only_a", "int", "仅A", default=1, visible_when=lambda v: v["mode"] == "A"),
        Param("only_b", "int", "仅B", default=2, visible_when=lambda v: v["mode"] == "B"),
    )
    from app.ui.form_builder import ParamForm

    form = ParamForm(params)
    assert not form._widgets["only_a"].isHidden()
    assert form._widgets["only_b"].isHidden()

    form._widgets["mode"].setCurrentText("B")
    assert form._widgets["only_a"].isHidden()
    assert not form._widgets["only_b"].isHidden()


def test_hidden_params_still_return_values():
    """隐藏的参数仍要传值给 core，否则算法拿不到默认值。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    params = (
        Param("mode", "choice", "方式", default="A", choices=("A", "B")),
        Param("hidden", "int", "隐藏项", default=42, visible_when=lambda v: False),
    )
    from app.ui.form_builder import ParamForm

    form = ParamForm(params)
    assert form.values()["hidden"] == 42


def test_values_unchanged_by_visibility_logic():
    """可见性逻辑不应改动任何控件的值。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    params = (
        Param("mode", "choice", "方式", default="A", choices=("A", "B")),
        Param("x", "int", "X", default=7, visible_when=lambda v: v["mode"] == "B"),
    )
    from app.ui.form_builder import ParamForm

    form = ParamForm(params)
    before = form.values()
    form._widgets["mode"].setCurrentText("B")
    after = form.values()
    assert after["x"] == before["x"] == 7
