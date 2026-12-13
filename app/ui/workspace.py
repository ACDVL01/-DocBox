"""右侧工作区。

布局（左右两栏）：
    标题 + 分类标签 + 说明                    ← 切换功能时重建
    ┌─ 文件 ────────┬─ 参数 ────────────┐
    │ 拖拽区         │ 表单或自定义面板      │  ← 参数区切换功能时重建
    │ 文件列表       │                     │
    │               ├─ 输出 ────────────┤
    │               │ 输出目录             │
    └───────────────┴────────────────────┘
    ── 以下固定在滚动区外，永远可见 ──
    ┌─ 进度 ─────────────────────────────┐
    │ 进度条 + 状态 + 日志                  │
    └────────────────────────────────────┘
    [        开始处理        ]      ← 全应用唯一的高强调按钮

分区成卡片而不是平铺，是因为这个工作区有五类性质不同的内容，
平铺时用户看不出「哪些是一组」。文件列表和进度面板做成持久的共享服务：
导入一次文件，切换功能不用重新导入。

整体放进滚动区，窗口变矮时不会出现控件被挤压或截断。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.logger import get_logger
from app.core.registry import Operation
from app.core.settings import Settings
from app.core.worker import Task, TaskResult, TaskRunner
from app.ui.form_builder import ParamForm
from app.ui.theme import SPACE_LG, SPACE_MD, SPACE_XL
from app.ui.widgets.file_drop import FileDropZone
from app.ui.widgets.file_list import FileListWidget
from app.ui.widgets.progress_panel import ProgressPanel

log = get_logger("workspace")


def _clear_layout(layout, keep: int = 0) -> None:
    """清空布局里的控件和嵌套布局，只保留前 keep 项。

    必须处理三种情况：
      1. 控件项    —— setParent(None) 立即脱离父容器。deleteLater 是延迟删除，
                     只调它的话控件仍挂在父容器上继续绘制，会和新内容重叠。
      2. 嵌套布局  —— takeAt().widget() 对布局项返回 None，必须递归处理，
                     否则标题行这类用 addLayout 加进去的内容清不掉。
      3. 弹簧项    —— 直接丢弃即可。
    """
    while layout.count() > keep:
        item = layout.takeAt(keep)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            _clear_layout(child)
            child.deleteLater()


def _card(title: str, hint: str = "") -> tuple[QFrame, QVBoxLayout]:
    """建一张带标题的卡片，返回 (卡片, 内容区布局)。

    卡片是这个界面的基本分组单元：白底 + 1px 边框 + 10px 圆角。
    不用阴影，因为 Qt QSS 不支持 box-shadow，
    边框 + 与页面底色的色差已经足够建立层级。
    """
    card = QFrame()
    card.setObjectName("Card")

    outer = QVBoxLayout(card)
    outer.setContentsMargins(SPACE_LG, SPACE_MD, SPACE_LG, SPACE_LG)
    outer.setSpacing(SPACE_MD)

    if title:
        head = QHBoxLayout()
        head.setSpacing(SPACE_MD)
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        head.addWidget(title_label)
        if hint:
            hint_label = QLabel(hint)
            hint_label.setObjectName("CardHint")
            head.addWidget(hint_label)
        head.addStretch(1)
        outer.addLayout(head)

    return card, outer


class Workspace(QWidget):
    """当前功能的工作面板。"""

    def __init__(self, runner: TaskRunner, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.runner = runner
        self.settings = settings
        self.op: Operation | None = None
        self.form: ParamForm | None = None
        self.panel: QWidget | None = None
        self._task: Task | None = None

        self._build_ui()

    # ---------- 构建 ----------
    def _build_ui(self) -> None:
        # 滚动区只放「会变高的内容」：头部、参数、文件、输出
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        # 必须显式命名并上色：QScrollArea 的内容控件是普通 QWidget，
        # 不指定背景的话在深色主题下会露出 Qt 默认的浅色调色板，
        # 表现为「卡片是深色但底板是白色」，浅色文字直接看不见。
        content.setObjectName("WorkspaceContent")
        root = QVBoxLayout(content)
        root.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_MD)
        root.setSpacing(SPACE_LG)

        # 头部：切换功能时整体重建
        self.head = QWidget()
        self.head_layout = QVBoxLayout(self.head)
        self.head_layout.setContentsMargins(0, 0, 0, 0)
        self.head_layout.setSpacing(6)
        root.addWidget(self.head)

        # ---- 两套布局容器，按功能的 layout 字段切换 ----
        # columns：文件在左、参数在右。适合参数多的功能，两边都看得全。
        # stack  ：文件在上、参数在下。适合参数很少的功能 —— 用两栏的话
        #          右栏大片留白，而左栏文件列表被压窄到 42%，反而更难用。
        self._columns_widget = QWidget()
        self._columns_widget.setObjectName("WorkspaceContent")
        self._columns = QHBoxLayout(self._columns_widget)
        self._columns.setSpacing(SPACE_LG)
        self._columns.setContentsMargins(0, 0, 0, 0)
        self._left = QVBoxLayout()
        self._left.setSpacing(SPACE_LG)
        self._left.setContentsMargins(0, 0, 0, 0)
        self._right = QVBoxLayout()
        self._right.setSpacing(SPACE_LG)
        self._right.setContentsMargins(0, 0, 0, 0)

        self._stack_widget = QWidget()
        self._stack_widget.setObjectName("WorkspaceContent")
        self._stack_layout = QVBoxLayout(self._stack_widget)
        self._stack_layout.setSpacing(SPACE_LG)
        self._stack_layout.setContentsMargins(0, 0, 0, 0)

        self._body = QStackedWidget()
        self._body.addWidget(self._columns_widget)
        self._body.addWidget(self._stack_widget)

        # 左右子布局只添加一次，之后 _arrange 只搬卡片不改结构
        # （重复 addLayout 同一个布局对象会出问题）
        self._columns.addLayout(self._left, 42)
        self._columns.addLayout(self._right, 58)

        # 文件卡片
        self.files_card, files_layout = _card("文件", "顺序即处理顺序")
        self.drop_zone = FileDropZone()
        self.drop_zone.filesDropped.connect(self._on_files_dropped)
        self.drop_zone.browseRequested.connect(self._on_browse)
        files_layout.addWidget(self.drop_zone)

        self.file_list = FileListWidget()
        self.file_list.changed.connect(self._on_files_changed)
        # 拉伸因子 1：文件卡被撑高时，多余空间给列表区，而不是让卡片底部留白
        files_layout.addWidget(self.file_list, 1)

        # 参数卡片
        self.params_card, self.params_layout = _card("参数")

        # 输出卡片
        self.output_card, output_layout = _card("输出")
        out_row = QHBoxLayout()
        out_row.setSpacing(SPACE_MD)
        self.out_edit = QLineEdit(self.settings.output_folder())
        self.out_edit.setReadOnly(True)
        choose = QPushButton("更改…")
        choose.clicked.connect(self._on_choose_output)
        out_row.addWidget(self.out_edit, 1)
        out_row.addWidget(choose)
        output_layout.addLayout(out_row)
        root.addWidget(self._body)
        root.addStretch(1)

        scroll.setWidget(content)

        # ---- 固定底栏：进度 + 主操作 ----
        # 放在滚动区之外，永远可见。参数多的功能会把上面的内容撑高，
        # 但「开始处理」和进度绝不能被挤到折叠线以下 —— 这是工具类界面的底线。
        footer = QWidget()
        footer.setObjectName("WorkspaceFooter")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(SPACE_XL, SPACE_MD, SPACE_XL, SPACE_XL)
        footer_layout.setSpacing(SPACE_MD)

        self.progress_card, progress_layout = _card("进度")
        self.progress = ProgressPanel()
        self.progress.cancelRequested.connect(self._on_cancel)
        progress_layout.addWidget(self.progress)
        footer_layout.addWidget(self.progress_card)

        self.run_btn = QPushButton("开始处理")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.setEnabled(False)
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.clicked.connect(self._on_run)
        footer_layout.addWidget(self.run_btn)

        wrapper = QVBoxLayout(self)
        wrapper.setContentsMargins(0, 0, 0, 0)
        wrapper.setSpacing(0)
        wrapper.addWidget(scroll, 1)
        wrapper.addWidget(footer)

    def _arrange(self, mode: str) -> None:
        """按 mode 把三张卡片摆进对应容器。

        卡片是同一批控件，只是在两套布局间搬家，所以用 takeAt 摘出来再重新 add，
        不能用 _clear_layout（那个会 setParent(None) + deleteLater 把卡片删掉）。
        """
        cards = (self.files_card, self.params_card, self.output_card)
        for layout in (self._left, self._right, self._stack_layout):
            while layout.count():
                layout.takeAt(0)

        # stack 布局下文件卡不能抢占垂直空间，否则参数卡和输出卡会被挤到折叠线以下
        self.file_list.set_stretchy(mode != "stack")

        if mode == "stack":
            self._stack_layout.addWidget(self.files_card)
            self._stack_layout.addWidget(self.params_card)
            self._stack_layout.addWidget(self.output_card)
            self._stack_layout.addStretch(1)
            self._body.setCurrentWidget(self._stack_widget)
        else:
            # 比例 42:58 —— 文件名通常不长，参数表单需要更宽的空间
            self._left.addWidget(self.files_card, 1)
            self._right.addWidget(self.params_card, 1)
            self._right.addWidget(self.output_card)
            self._body.setCurrentWidget(self._columns_widget)

    # ---------- 功能切换 ----------
    def set_operation(self, op: Operation) -> None:
        self.op = op
        self.form = None
        self.panel = None

        self._arrange(op.layout)

        # 清空旧的头部控件和参数卡片内容（保留参数卡片的标题行）
        _clear_layout(self.head_layout)
        _clear_layout(self.params_layout, keep=1)

        title_row = QHBoxLayout()
        title_row.setSpacing(SPACE_MD)
        title = QLabel(op.label)
        title.setObjectName("OpTitle")
        chip = QLabel(op.category)
        chip.setObjectName("CategoryChip")
        title_row.addWidget(title)
        title_row.addWidget(chip)
        title_row.addStretch(1)

        summary = QLabel(op.summary)
        summary.setObjectName("OpSummary")
        summary.setWordWrap(True)

        self.head_layout.addLayout(title_row)
        self.head_layout.addWidget(summary)

        if op.panel is not None:
            # 自定义面板：功能自己负责交互，但仍走同一套任务执行
            self.panel = op.panel(op, self)
            self.params_layout.addWidget(self.panel)
            self._push_files_to_panel()
        elif op.params:
            self.form = ParamForm(op.params)
            self.params_layout.addWidget(self.form)
        else:
            note = QLabel("该功能无需额外参数。")
            note.setObjectName("CardHint")
            self.params_layout.addWidget(note)

        # 卡片被拉伸时，多余空间全部落到底部，而不是均分到各行之间
        # —— 否则标题和第一行参数之间会出现一段突兀的空隙。
        self.params_layout.addStretch(1)

        self.params_card.setVisible(bool(op.params or op.panel))

        ext_text = "、".join(op.accept_ext) if op.accept_ext else "任意类型"
        if "*" in ext_text:
            ext_text = "任意格式"
        self.drop_zone.set_formats(f"支持 {ext_text}")

        self.run_btn.setEnabled(True)
        self.progress.reset()

    def _on_files_changed(self) -> None:
        self._push_files_to_panel()

    def _push_files_to_panel(self) -> None:
        """把当前文件列表推给自定义面板（面板可据此做预览）。"""
        if self.panel is not None and hasattr(self.panel, "set_files"):
            self.panel.set_files(self.file_list.paths())

    # ---------- 文件导入 ----------
    def _on_files_dropped(self, paths: list) -> None:
        added = self.file_list.add_paths([Path(p) for p in paths])
        skipped = len(paths) - added
        if added:
            msg = f"导入 {added} 个文件"
            if skipped:
                msg += f"，跳过 {skipped} 个重复项"
            self.progress.append_log(msg)

    def _on_browse(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "选择文件", "", "所有文件 (*.*)")
        if files:
            self._on_files_dropped([Path(f) for f in files])

    def _on_choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择输出目录", self.out_edit.text())
        if folder:
            self.out_edit.setText(folder)
            self.settings.set_output_folder(folder)

    # ---------- 执行 ----------
    def _on_run(self) -> None:
        if self.op is None or self._task is not None:
            return

        files = self.file_list.paths()
        if len(files) < self.op.min_files:
            QMessageBox.warning(
                self,
                "文件不足",
                f"「{self.op.label}」至少需要 {self.op.min_files} 个文件，当前只有 {len(files)} 个。",
            )
            return

        rejected = [f.name for f in files if not self.op.accepts(f.suffix)]
        if rejected:
            shown = "\n".join(rejected[:8])
            more = f"\n…等共 {len(rejected)} 个" if len(rejected) > 8 else ""
            QMessageBox.warning(
                self,
                "文件类型不符",
                f"「{self.op.label}」不支持以下文件：\n{shown}{more}",
            )
            return

        out_dir = Path(self.out_edit.text())
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.critical(self, "输出目录不可用", str(exc))
            return

        if self.panel is not None:
            params = self.panel.values()
        elif self.form is not None:
            params = self.form.values()
        else:
            params = {}
        log.info("提交任务 %s，参数 %s", self.op.id, params)

        self.progress.log.clear()
        self.progress.set_running(True)
        self.run_btn.setEnabled(False)

        task = Task(self.op.func, files, out_dir, params)
        task.signals.progress.connect(self.progress.set_progress)
        task.signals.finished.connect(self._on_finished)
        task.signals.failed.connect(self._on_failed)
        self._task = task
        self.runner.submit(task)

    def _on_cancel(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self.progress.append_log("已请求取消，等待当前文件处理完…")

    def _on_finished(self, result: TaskResult) -> None:
        self._task = None
        self.run_btn.setEnabled(True)
        self.progress.set_finished(
            f"完成 · 产出 {len(result.outputs)} 个文件 · 用时 {result.elapsed:.1f} 秒"
        )
        for msg in result.messages:
            self.progress.append_log(msg)
        if result.outputs:
            self.progress.append_log("输出文件：")
            for path in result.outputs:
                self.progress.append_log(f"  {path}")
        self.progress.append_log("-" * 40)

    def _on_failed(self, message: str) -> None:
        self._task = None
        self.run_btn.setEnabled(True)
        self.progress.set_failed(message)
        self.progress.append_log(f"[错误] {message}")
        self.progress.append_log("-" * 40)
        if message != "已取消":
            QMessageBox.critical(self, "处理失败", message)
