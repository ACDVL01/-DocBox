"""文件列表控件。

所有模块共用同一份文件列表（共享服务）：导入一次，切换功能不用重新导入。
排序按钮很重要 —— PDF 合并、拼图的输出顺序都由列表顺序决定。

空列表时显示引导文案，而不是一片空白。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.paths import human_size


class FileListWidget(QWidget):
    """带工具栏的文件列表。"""

    _HEIGHT_EMPTY = 96
    _HEIGHT_LIST = 170

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stretchy = True

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(2)
        self.count_label = QLabel("未导入文件")
        self.count_label.setObjectName("FileCount")
        bar.addWidget(self.count_label)
        bar.addStretch(1)

        self._buttons: dict[str, QPushButton] = {}
        for text, slot in (
            ("上移", self._move_up),
            ("下移", self._move_down),
            ("移除", self._remove_selected),
            ("清空", self._clear),
        ):
            btn = QPushButton(text)
            btn.setObjectName("GhostButton")
            btn.setEnabled(False)
            btn.clicked.connect(slot)
            bar.addWidget(btn)
            self._buttons[text] = btn

        self.list = QListWidget()
        self.list.setObjectName("FileList")
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        # 固定高度区间：列表太长时内部滚动，而不是把整个页面撑高
        self.list.setMinimumHeight(120)
        self.list.setMaximumHeight(220)
        self.list.itemSelectionChanged.connect(self._refresh_buttons)

        self.empty_hint = QLabel("还没有文件\n从上面的虚线框拖进来，或点击「选择文件」")
        self.empty_hint.setObjectName("EmptyHint")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 列表和空状态提示叠在一起，按需切换。
        # 用最小高度而不是固定高度：QStackedWidget 会为最大的页面预留空间，
        # 不设下限的话显示两行提示文字时也会占满整个列表的高度；
        # 但设成固定高度的话，文件卡被撑高时列表又不会跟着长，底部会留白。
        # 所以只设下限，让它在有空间时自然生长。
        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(self._HEIGHT_EMPTY)
        self.stack.addWidget(self.empty_hint)
        self.stack.addWidget(self.list)
        self.stack.setCurrentWidget(self.empty_hint)

        layout.addLayout(bar)
        layout.addWidget(self.stack, 1)

    # ---------- 对外接口 ----------
    def set_stretchy(self, stretchy: bool) -> None:
        """列表区是否随卡片一起长高。

        columns 布局下文件卡要和右栏等高，列表区需要能长；
        stack 布局下文件卡不能抢占垂直空间 —— 否则参数卡和输出卡会被
        挤到折叠线以下，用户得滚动才能看到自己设置的参数。
        """
        self._stretchy = stretchy
        self._apply_height()

    def _apply_height(self) -> None:
        """按当前状态和拉伸策略设置列表区高度。

        只设 minimumHeight 拦不住 QStackedWidget —— 它的 sizeHint 取所有页面
        的最大值（列表页约 192px），仍会把卡片撑高。所以拉伸关闭时必须
        同时设 maximumHeight 把上限定死。
        """
        base = self._HEIGHT_LIST if self.list.count() else self._HEIGHT_EMPTY
        self.stack.setMinimumHeight(base)
        self.stack.setMaximumHeight(16777215 if self._stretchy else base)

    def paths(self) -> list[Path]:
        """按界面显示顺序返回文件路径。"""
        result: list[Path] = []
        for row in range(self.list.count()):
            item = self.list.item(row)
            result.append(Path(item.data(Qt.ItemDataRole.UserRole)))
        return result

    def add_paths(self, paths: list[Path]) -> int:
        """追加文件，已存在的跳过。返回实际新增数量。"""
        existing = {str(p).lower() for p in self.paths()}
        added = 0
        for path in paths:
            key = str(path).lower()
            if key in existing:
                continue
            existing.add(key)
            item = QListWidgetItem(self._display_text(path))
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            self.list.addItem(item)
            added += 1
        if added:
            self._refresh()
        return added

    def clear(self) -> None:
        self.list.clear()
        self._refresh()

    # ---------- 内部 ----------
    def _display_text(self, path: Path) -> str:
        try:
            size = human_size(path.stat().st_size)
        except OSError:
            size = "?"
        return f"{path.name}        {size}"

    def _refresh(self) -> None:
        count = self.list.count()
        if count == 0:
            self.count_label.setText("未导入文件")
            self.stack.setCurrentWidget(self.empty_hint)
        else:
            total = 0
            for p in self.paths():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
            self.count_label.setText(f"共 {count} 个文件 · {human_size(total)}")
            self.stack.setCurrentWidget(self.list)
        self._apply_height()
        self._refresh_buttons()
        self.changed.emit()

    def _refresh_buttons(self) -> None:
        has_files = self.list.count() > 0
        has_selection = bool(self.list.selectedItems())
        self._buttons["上移"].setEnabled(has_selection)
        self._buttons["下移"].setEnabled(has_selection)
        self._buttons["移除"].setEnabled(has_selection)
        self._buttons["清空"].setEnabled(has_files)

    def _move_up(self) -> None:
        rows = sorted(self.list.row(i) for i in self.list.selectedItems())
        for row in rows:
            if row == 0:
                continue
            item = self.list.takeItem(row)
            self.list.insertItem(row - 1, item)
            item.setSelected(True)
        self._refresh()

    def _move_down(self) -> None:
        rows = sorted((self.list.row(i) for i in self.list.selectedItems()), reverse=True)
        for row in rows:
            if row >= self.list.count() - 1:
                continue
            item = self.list.takeItem(row)
            self.list.insertItem(row + 1, item)
            item.setSelected(True)
        self._refresh()

    def _remove_selected(self) -> None:
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self._refresh()

    def _clear(self) -> None:
        self.clear()
