"""左侧导航栏。

按注册表自动生成，不用手写任何功能名 —— 新增功能后它自动出现。

实现上刻意**不用 QTreeWidget**：
    1. 这是一个平铺的导航列表，不是层级树，树形控件的分支列会带来
       选中态高亮残留在缩进区的视觉瑕疵，很难用 QSS 彻底消除。
    2. 用按钮实现可以完全控制悬停/选中/禁用三态，代码也更简单。
    3. 分类标题只是视觉分组，不需要可交互。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.registry import grouped_by_category


def short_tip(summary: str, limit: int = 34) -> str:
    """把功能说明压成一行悬停提示。

    侧边栏的悬停提示会挡住旁边的工作区，而完整说明在选中功能后
    本来就会显示在工作区顶部，所以这里只需要一句话点明它做什么。
    优先在标点处断开，避免把词截成两半。
    """
    text = summary.strip().replace("\n", " ")
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in ("。", "；", "，", "、"):
        pos = cut.rfind(mark)
        if pos >= limit // 2:
            return cut[:pos] + "…"
    return cut + "…"


class Sidebar(QWidget):
    """分类导航。"""

    operationSelected = Signal(str)  # 操作 id

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 14, 10, 12)
        outer.setSpacing(8)

        heading = QLabel("功能")
        heading.setObjectName("SidebarHeading")
        outer.addWidget(heading)

        self._list = QVBoxLayout()
        self._list.setSpacing(1)
        self._list.setContentsMargins(0, 0, 0, 0)
        outer.addLayout(self._list)
        outer.addStretch(1)

        # 互斥选中：点一个自动取消另一个
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

    # ---------- 对外接口 ----------
    def populate(self) -> int:
        """按注册表重建导航，返回功能总数。"""
        self._clear()
        total = 0

        for category, ops in grouped_by_category():
            label = QLabel(category)
            label.setObjectName("NavCategory")
            self._list.addWidget(label)

            for op in ops:
                btn = QPushButton(op.label)
                btn.setObjectName("NavItem")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setToolTip(short_tip(op.summary))
                self._connect(btn, op.id)
                self._group.addButton(btn)
                self._list.addWidget(btn)
                self._buttons[op.id] = btn
                total += 1

        return total

    def select(self, op_id: str) -> None:
        """选中某项并通知外部。

        必须显式发信号：按钮的 setChecked(True) 不会触发 clicked，
        而之前的树形控件 setCurrentItem 会触发 itemSelectionChanged。
        不手动发信号的话，主窗口收不到选中事件，功能面板根本不会初始化
        —— 表现为标题和参数全空、开始按钮灰着。
        """
        btn = self._buttons.get(op_id)
        if btn is not None:
            btn.setChecked(True)
            self.operationSelected.emit(op_id)

    def top_level_count(self) -> int:
        return len(self._buttons)

    # ---------- 内部 ----------
    def _clear(self) -> None:
        while self._list.count():
            item = self._list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                self._group.removeButton(widget)
                widget.setParent(None)
                widget.deleteLater()
        self._buttons.clear()

    def _on_clicked(self, op_id: str) -> None:
        self.operationSelected.emit(op_id)

    def _connect(self, btn: QPushButton, op_id: str) -> None:
        btn.clicked.connect(lambda _=False, i=op_id: self._on_clicked(i))
