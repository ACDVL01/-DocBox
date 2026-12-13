"""拖拽文件区。

所有功能模块共用这一个控件。做成共享控件而不是每个模块各写一份，
是因为「拖拽体验做糙了，所有模块都跟着糙」。

视觉上分两层：主提示（做什么）+ 副提示（支持什么格式），
拖入时整块变色，让用户明确知道「松手就会导入」。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class FileDropZone(QFrame):
    """虚线框区域，支持拖入文件和文件夹。"""

    filesDropped = Signal(list)  # list[Path]
    browseRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(104)
        self.setProperty("active", False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 18)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hint = QLabel("把文件或文件夹拖到这里")
        self.hint.setObjectName("DropHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sub = QLabel("")
        self.sub.setObjectName("DropSub")
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub.setVisible(False)

        row = QHBoxLayout()
        row.setSpacing(4)
        row.addStretch(1)
        self.browse_btn = QPushButton("或者点击选择文件")
        self.browse_btn.setObjectName("DropBrowse")
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.clicked.connect(self.browseRequested.emit)
        row.addWidget(self.browse_btn)
        row.addStretch(1)

        layout.addWidget(self.hint)
        layout.addWidget(self.sub)
        layout.addLayout(row)

    def set_formats(self, text: str) -> None:
        """副提示：支持哪些格式。"""
        self.sub.setText(text)
        self.sub.setVisible(bool(text))

    # ---------- 拖放 ----------
    def _set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        # 改了动态属性必须重新算样式，否则 QSS 不会生效
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_active(True)
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._set_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_active(False)
        paths: list[Path] = []
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_dir():
                # 拖入文件夹：展开一层，收集其中的文件
                for child in sorted(path.iterdir()):
                    if child.is_file():
                        paths.append(child)
            elif path.is_file():
                paths.append(path)
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()
