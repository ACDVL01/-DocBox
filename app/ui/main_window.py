"""主窗口。

结构：
    ┌──────────────────────────────────────────────────┐
    │ [蓝莓] 蓝莓DocBox          外部工具 4/4 就绪      │  顶栏 52px
    ├───────────┬──────────────────────────────────────┤
    │  导航栏    │  工作区（卡片分区 + 滚动）            │
    │  224px    │                                      │
    └───────────┴──────────────────────────────────────┘

顶栏把「外部工具状态」从状态栏里提出来做成常驻标签——
工具缺失是这类程序最常见的故障，让它一直可见比藏在菜单里更有用。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.core.adapters import probe_all
from app.core.loader import load_plugins
from app.core.logger import get_logger
from app.core.registry import REGISTRY, get_operation
from app.core.settings import Settings
from app.core.worker import TaskRunner
from app.ui.sidebar import Sidebar
from app.ui.theme import SIDEBAR_WIDTH, TOPBAR_HEIGHT, apply_theme, load_app_icon
from app.ui.workspace import Workspace

log = get_logger("main")

APP_NAME = "蓝莓DocBox"
APP_VERSION = "0.1.0"
APP_AUTHOR = "刘濯雨"
BRAND_ICON_SIZE = 32


class MainWindow(QMainWindow):
    def __init__(self, theme: str = "light") -> None:
        super().__init__()
        self.settings = Settings()
        self.runner = TaskRunner()
        self._tool_infos = []

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1180, 820)
        self.setMinimumSize(900, 620)

        # 窗口图标用 SVG（Qt 原生支持）。找不到时保持默认图标，不报错。
        icon = load_app_icon()
        if icon is not None:
            self.setWindowIcon(icon)

        self._build_ui()
        self._build_menu()
        self._load_plugins()
        self._refresh_tool_status()

        geometry = self.settings.window_geometry()
        if geometry:
            self.restoreGeometry(geometry)

    # ---------- 构建 ----------
    def _build_ui(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ---- 顶栏 ----
        topbar = QWidget()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(TOPBAR_HEIGHT)
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(16, 0, 16, 0)
        top_layout.setSpacing(10)

        mark = QLabel()
        mark.setObjectName("BrandMark")
        mark.setFixedSize(BRAND_ICON_SIZE, BRAND_ICON_SIZE)
        pixmap = load_app_icon(BRAND_ICON_SIZE)
        if pixmap is not None:
            mark.setPixmap(pixmap)
        brand = QLabel(APP_NAME)
        brand.setObjectName("BrandName")
        top_layout.addWidget(mark)
        top_layout.addWidget(brand)
        top_layout.addStretch(1)

        self.tool_pill = QLabel("")
        self.tool_pill.setObjectName("StatusPill")
        # 按用户要求隐藏。外部工具状态仍可从「工具 → 外部工具状态」查看，
        # 这里只是不占顶栏空间。
        self.tool_pill.setVisible(False)
        top_layout.addWidget(self.tool_pill)

        layout.addWidget(topbar)

        # ---- 主体 ----
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.sidebar = Sidebar()
        self.sidebar.setFixedWidth(SIDEBAR_WIDTH)
        self.sidebar.operationSelected.connect(self._on_operation_selected)

        self.workspace = Workspace(self.runner, self.settings)

        splitter.addWidget(self.sidebar)
        splitter.addWidget(self.workspace)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(1)

        layout.addWidget(splitter, 1)
        self.setCentralWidget(central)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("就绪")

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("文件(&F)")
        quit_action = QAction("退出(&Q)", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        tools_menu = self.menuBar().addMenu("工具(&T)")
        reload_action = QAction("重新加载功能模块(&R)", self)
        reload_action.triggered.connect(self._load_plugins)
        tools_menu.addAction(reload_action)
        status_action = QAction("外部工具状态(&S)", self)
        status_action.triggered.connect(self._show_tool_status)
        tools_menu.addAction(status_action)

        view_menu = self.menuBar().addMenu("外观(&V)")
        for name, key in (("浅色", "light"), ("深色", "dark")):
            action = QAction(name, self)
            action.triggered.connect(lambda _=False, t=key: self._switch_theme(t))
            view_menu.addAction(action)

        help_menu = self.menuBar().addMenu("帮助(&H)")
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _switch_theme(self, theme: str) -> None:
        from PySide6.QtWidgets import QApplication

        apply_theme(QApplication.instance(), theme)
        self.settings.set("theme", theme)
        self.settings.sync()

    # ---------- 插件 ----------
    def _load_plugins(self) -> None:
        load_plugins()
        count = self.sidebar.populate()
        if count == 0:
            self.statusBar().showMessage("未找到任何功能模块，请检查 app/plugins/ 目录")
            log.warning("注册表为空")
            return
        self.statusBar().showMessage(f"已加载 {count} 个功能")
        first_id = next(iter(REGISTRY))
        self.sidebar.select(first_id)

    def _on_operation_selected(self, op_id: str) -> None:
        op = get_operation(op_id)
        if op is not None:
            self.workspace.set_operation(op)
            self.statusBar().showMessage(f"{op.category} · {op.label}")

    # ---------- 外部工具状态 ----------
    def _refresh_tool_status(self) -> None:
        infos = probe_all()
        ready = sum(1 for i in infos if i.available)
        self._tool_infos = infos

        total = len(infos)
        if ready == total:
            self.tool_pill.setText(f"外部工具 {ready}/{total} 就绪")
            self.tool_pill.setProperty("state", "ok")
        else:
            missing = ", ".join(i.name for i in infos if not i.available)
            self.tool_pill.setText(f"缺少工具：{missing}")
            self.tool_pill.setProperty("state", "warn")
        self.tool_pill.style().unpolish(self.tool_pill)
        self.tool_pill.style().polish(self.tool_pill)

        self.statusBar().showMessage(f"已加载 {len(REGISTRY)} 个功能")

    def _show_tool_status(self) -> None:
        self._refresh_tool_status()
        lines = []
        for info in self._tool_infos:
            mark = "就绪" if info.available else "缺失"
            lines.append(f"【{mark}】{info.name}")
            if info.available:
                lines.append(f"    路径：{info.path}")
                lines.append(f"    版本：{info.version}")
            else:
                lines.append(f"    {info.detail}")
            lines.append("")
        box = QMessageBox(self)
        box.setWindowTitle("外部工具状态")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText("本程序通过调用以下外部工具实现功能：")
        box.setDetailedText("\n".join(lines))
        box.exec()

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            f"关于 {APP_NAME}",
            f"{APP_NAME} v{APP_VERSION}\n"
            f"作者：{APP_AUTHOR}\n\n"
            "图片、PDF 与视频处理工具，功能模块以插件方式组织。\n"
            "日志文件位于程序目录下的 logs/toolbox.log。",
        )

    # ---------- 关闭 ----------
    def closeEvent(self, event) -> None:
        if self.runner.busy:
            answer = QMessageBox.question(
                self,
                "仍有任务在运行",
                "有任务正在处理，确定要退出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.runner.cancel_all()
            self.runner.wait(3000)
        self.settings.set_window_geometry(self.saveGeometry())
        self.settings.sync()
        event.accept()
