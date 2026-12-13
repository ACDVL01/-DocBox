"""参数表单自动生成器。

核心思路：功能模块只声明 Param（类型、标签、默认值、范围），
表单控件由这里统一生成。这样普通模块新增功能时**一行界面代码都不用写**。

需要精细打磨的模块（压缩预览、涂黑框选、页面拖拽排序）不走这条路，
它们自己提供 ui.py 自定义面板，但仍然调用同一个 core.py。
"""
from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from app.core.registry import Param


class ParamForm(QWidget):
    """根据 Param 列表生成表单，并可读回当前值。"""

    def __init__(self, params: tuple[Param, ...], parent=None) -> None:
        super().__init__(parent)
        self._params: dict[str, Param] = {}
        self._widgets: dict[str, QWidget] = {}
        self._labels: dict[str, QLabel] = {}
        self._conditional = False

        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(8)

        for param in params:
            widget = self._build_widget(param)
            self._params[param.name] = param
            self._widgets[param.name] = widget
            label = QLabel(param.label)
            self._labels[param.name] = label
            if param.hint:
                label.setToolTip(param.hint)
                widget.setToolTip(param.hint)
            form.addRow(label, widget)
            if param.visible_when is not None:
                self._conditional = True

        # 只有存在条件显示的参数时才接线，避免无谓的信号开销
        if self._conditional:
            self._connect_visibility()
            self._apply_visibility()

    # ---------- 条件显示 ----------
    def _connect_visibility(self) -> None:
        """给所有控件接上「值变了就重算可见性」。"""
        for name, widget in self._widgets.items():
            if isinstance(widget, QComboBox):
                widget.currentTextChanged.connect(self._apply_visibility)
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                widget.valueChanged.connect(self._apply_visibility)
            elif isinstance(widget, QCheckBox):
                widget.toggled.connect(self._apply_visibility)
            elif isinstance(widget, QLineEdit):
                widget.textChanged.connect(self._apply_visibility)

    def _apply_visibility(self, *_args) -> None:
        """按 visible_when 重算每个参数行的可见性。

        QFormLayout 没有「隐藏某一行」的接口，但隐藏 label 和 widget 之后
        该行会自动收拢，效果等价。
        """
        values = self.values()
        for name, param in self._params.items():
            if param.visible_when is None:
                continue
            try:
                visible = bool(param.visible_when(values))
            except Exception:
                # 表达式出错时保持可见。参数一旦被隐藏，用户就没有办法改回来，
                # 宁可多显示一个不该显示的，也不能让界面缺东西。
                visible = True
            self._widgets[name].setVisible(visible)
            self._labels[name].setVisible(visible)

    # ---------- 生成 ----------
    def _build_widget(self, p: Param) -> QWidget:
        if p.type == "int":
            w = QSpinBox()
            low = int(p.minimum) if p.minimum is not None else 0
            high = int(p.maximum) if p.maximum is not None else 999_999
            w.setRange(low, high)
            w.setValue(int(p.default) if p.default is not None else low)
            if p.suffix:
                w.setSuffix(p.suffix)
            return w

        if p.type == "float":
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(
                float(p.minimum) if p.minimum is not None else 0.0,
                float(p.maximum) if p.maximum is not None else 999_999.0,
            )
            w.setValue(float(p.default) if p.default is not None else 0.0)
            if p.suffix:
                w.setSuffix(p.suffix)
            return w

        if p.type == "bool":
            w = QCheckBox()
            w.setChecked(bool(p.default))
            return w

        if p.type == "choice":
            w = QComboBox()
            w.addItems([str(c) for c in p.choices])
            if p.default is not None and str(p.default) in [str(c) for c in p.choices]:
                w.setCurrentText(str(p.default))
            return w

        w = QLineEdit()
        if p.default is not None:
            w.setText(str(p.default))
        if p.hint:
            w.setPlaceholderText(p.hint)
        return w

    # ---------- 读回 ----------
    def values(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, widget in self._widgets.items():
            p = self._params[name]
            if p.type in ("int", "float"):
                out[name] = widget.value()
            elif p.type == "bool":
                out[name] = widget.isChecked()
            elif p.type == "choice":
                out[name] = widget.currentText()
            else:
                out[name] = widget.text().strip()
        return out
