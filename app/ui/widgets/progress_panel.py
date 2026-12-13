"""进度面板。

进度条 + 状态文字 + 取消按钮 + 运行日志。所有模块共用。

设计要点：
- 进度条是细条（6px）而不是 Qt 默认的粗块，减少视觉噪音
- 状态文字用颜色区分三态：进行中（中性）/ 完成（绿）/ 失败（红）
- 日志默认折叠——大部分用户不需要看日志，需要时再展开，
  不让日志长期占据视觉重心
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import SPACE_SM


class ProgressPanel(QWidget):
    """任务进度与日志。"""

    cancelRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(SPACE_SM)

        self.status = QLabel("就绪")
        self.status.setObjectName("ProgressStatus")
        self.status.setProperty("state", "idle")

        # 日志开关和取消都收在这一行里，不各占一行 —— 底栏是固定高度，
        # 每多一行都会挤掉上面内容的可视区域。
        self.toggle_btn = QPushButton("查看日志")
        self.toggle_btn.setObjectName("GhostButton")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.toggled.connect(self._on_toggle)

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("GhostButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancelRequested.emit)

        row.addWidget(self.status, 1)
        row.addWidget(self.toggle_btn)
        row.addWidget(self.cancel_btn)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)

        self.log = QPlainTextEdit()
        self.log.setObjectName("LogView")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)  # 防止日志无限增长
        self.log.setMinimumHeight(110)
        self.log.setMaximumHeight(180)
        self.log.setVisible(False)

        layout.addLayout(row)
        layout.addWidget(self.bar)
        layout.addWidget(self.log)

    # ---------- 状态切换 ----------
    def _set_state(self, state: str) -> None:
        self.status.setProperty("state", state)
        # 动态属性变了必须重新算样式，否则 QSS 不生效
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _on_toggle(self, checked: bool) -> None:
        self.log.setVisible(checked)
        self.toggle_btn.setText("收起日志" if checked else "查看日志")

    def reset(self) -> None:
        self.bar.setValue(0)
        self.status.setText("就绪")
        self._set_state("idle")
        self.cancel_btn.setEnabled(False)

    def set_running(self, running: bool) -> None:
        self.cancel_btn.setEnabled(running)
        if running:
            self.bar.setValue(0)
            self.status.setText("正在处理…")
            self._set_state("running")

    def set_progress(self, percent: int, message: str = "") -> None:
        self.bar.setValue(max(0, min(100, percent)))
        if message:
            self.status.setText(message)

    def set_finished(self, text: str) -> None:
        self.bar.setValue(100)
        self.status.setText(text)
        self._set_state("done")
        self.cancel_btn.setEnabled(False)

    def set_failed(self, text: str) -> None:
        self.status.setText(f"失败：{text}")
        self._set_state("error")
        self.cancel_btn.setEnabled(False)

    def append_log(self, text: str) -> None:
        self.log.appendPlainText(text)
