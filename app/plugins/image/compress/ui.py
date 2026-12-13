"""图片压缩的自定义参数面板。

压缩模块不能用自动生成的表单，原因有二：
1. 参数之间有联动 —— 选了预设档位，底下所有参数都要跟着变
2. 需要实时预览 —— 拖滑块时立刻算出压缩后体积，这是「打磨精细」的关键

预览在后台线程跑（QRunnable + 去抖），不会卡界面。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.logger import get_logger
from app.core.paths import human_size

log = get_logger("image.compress.ui")

# 预设档位：(质量, 色度子采样, PNG 颜色数)
PRESETS = {
    "原生画质": (92, "4:4:4", 256),
    "均衡推荐": (80, "4:2:0", 192),
    "极致压缩": (60, "4:2:0", 96),
}


class _PreviewSignals(QObject):
    done = Signal(int, str)  # 压缩后字节数, 方案说明
    failed = Signal(str)


class _PreviewTask(QRunnable):
    """后台算一个文件的压缩结果，只为显示体积。"""

    def __init__(self, src: Path, params: dict) -> None:
        super().__init__()
        self.src = src
        self.params = params
        self.signals = _PreviewSignals()

    def run(self) -> None:
        try:
            # 延后导入：避免面板初始化时就拉起适配器
            from app.plugins.image.compress import core

            with tempfile.TemporaryDirectory() as tmp:
                dst = Path(tmp) / f"preview{self.src.suffix}"
                size, strategy = core.compress_one(
                    self.src,
                    dst,
                    quality=self.params["quality"],
                    subsampling=self.params["subsampling"],
                    png_colors=self.params["png_colors"],
                    max_side=self.params["max_side"],
                    strip_exif=self.params["strip_exif"],
                )
            self.signals.done.emit(size, strategy)
        except Exception as exc:
            log.debug("预览失败：%s", exc)
            self.signals.failed.emit(str(exc))


class CompressPanel(QWidget):
    """压缩参数面板。"""

    def __init__(self, operation=None, parent=None) -> None:
        super().__init__(parent)
        self._files: list[Path] = []
        self._pool = QThreadPool()
        self._pool.setMaxThreadCount(1)  # 预览串行，避免拖滑块时堆积任务

        # 去抖：拖动滑块时只在停顿 500ms 后才真的算一次
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._run_preview)

        self._build_ui()

    # ---------- 构建 ----------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # ---- 常用 ----
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        preset_row.addWidget(QLabel("预设"))
        self._preset_group = QButtonGroup(self)
        for i, name in enumerate(PRESETS):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setFixedHeight(28)
            if i == 1:
                btn.setChecked(True)
            self._preset_group.addButton(btn, i)
            preset_row.addWidget(btn)
        preset_row.addStretch(1)
        self._preset_group.idClicked.connect(self._on_preset)
        root.addLayout(preset_row)

        form = QFormLayout()
        form.setSpacing(8)

        # 目标体积
        target_row = QHBoxLayout()
        self.target_enable = QCheckBox("压到指定体积以内")
        self.target_kb = QSpinBox()
        self.target_kb.setRange(1, 1_000_000)
        self.target_kb.setValue(500)
        self.target_kb.setSuffix(" KB")
        self.target_kb.setEnabled(False)
        self.target_enable.toggled.connect(self.target_kb.setEnabled)
        self.target_enable.toggled.connect(self._on_target_toggled)
        target_row.addWidget(self.target_enable)
        target_row.addWidget(self.target_kb)
        target_row.addStretch(1)
        form.addRow("目标体积", target_row)

        self.strip_exif = QCheckBox("清除 EXIF 等元数据")
        self.strip_exif.setChecked(True)
        self.strip_exif.toggled.connect(self._schedule_preview)
        form.addRow("", self.strip_exif)

        root.addLayout(form)

        # ---- 高级设置（默认折叠）----
        # 画质、色度子采样、颜色数、边长限制这些参数大多数时候用预设就够了，
        # 收起来可以让首屏只留下「选文件 → 选预设 → 开始」这条主路径。
        self.advanced_toggle = QPushButton("▶  高级设置")
        self.advanced_toggle.setObjectName("GhostButton")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.advanced_toggle.toggled.connect(self._on_advanced_toggled)
        # 包一层横向布局让按钮按自然宽度靠左。直接 addWidget 的话按钮会撑满整行，
        # 文字居中显示，看起来像飘在中间。
        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(0, 0, 0, 0)
        toggle_row.addWidget(self.advanced_toggle)
        toggle_row.addStretch(1)
        root.addLayout(toggle_row)

        advanced = QWidget()
        advanced_form = QFormLayout(advanced)
        advanced_form.setContentsMargins(0, 4, 0, 0)
        advanced_form.setSpacing(8)

        # 质量滑块 + 数字框联动
        quality_row = QHBoxLayout()
        self.quality_slider = QSlider()
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(80)
        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(1, 100)
        self.quality_spin.setValue(80)
        self.quality_spin.setSuffix(" %")
        self.quality_spin.setFixedWidth(74)
        self.quality_slider.valueChanged.connect(self.quality_spin.setValue)
        self.quality_spin.valueChanged.connect(self.quality_slider.setValue)
        self.quality_slider.valueChanged.connect(self._schedule_preview)
        quality_row.addWidget(self.quality_slider, 1)
        quality_row.addWidget(self.quality_spin)
        advanced_form.addRow("JPEG / WebP 质量", quality_row)

        self.subsampling = QComboBox()
        self.subsampling.addItems(["4:4:4", "4:2:2", "4:2:0"])
        self.subsampling.setCurrentText("4:2:0")
        self.subsampling.setToolTip("色度子采样。4:2:0 体积最小，4:4:4 色彩细节最完整")
        self.subsampling.currentTextChanged.connect(self._schedule_preview)
        advanced_form.addRow("JPEG 色度子采样", self.subsampling)

        self.png_colors = QSpinBox()
        self.png_colors.setRange(2, 256)
        self.png_colors.setValue(192)
        self.png_colors.setSuffix(" 色")
        self.png_colors.setToolTip("PNG 量化颜色数。256 画质最好，低于 64 色带会明显")
        self.png_colors.valueChanged.connect(self._schedule_preview)
        advanced_form.addRow("PNG 颜色数", self.png_colors)

        self.max_side = QSpinBox()
        self.max_side.setRange(0, 20000)
        self.max_side.setValue(0)
        self.max_side.setSingleStep(100)
        self.max_side.setSuffix(" px")
        self.max_side.setSpecialValueText("不限制")
        self.max_side.setToolTip("限制最长边。超过才缩小，不会放大小图")
        self.max_side.valueChanged.connect(self._schedule_preview)
        advanced_form.addRow("限制最大边长", self.max_side)

        self.skip_if_larger = QCheckBox("压缩后未变小时保留原图（不输出）")
        self.skip_if_larger.setChecked(True)
        advanced_form.addRow("", self.skip_if_larger)

        self.advanced_body = advanced
        self.advanced_body.setVisible(False)
        root.addWidget(self.advanced_body)

        # ---- 预览区 ----
        self.preview = QLabel("导入文件后，这里会显示压缩后的预计体积")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet(
            "padding: 8px; border-radius: 6px; background: #f4f6f8;"
            " color: #3b4350;"
        )
        root.addWidget(self.preview)

    def _on_advanced_toggled(self, checked: bool) -> None:
        self.advanced_body.setVisible(checked)
        self.advanced_toggle.setText("▼  高级设置" if checked else "▶  高级设置")

    # ---------- 对外接口 ----------
    def values(self) -> dict:
        """交给 core.run 的参数。"""
        return {
            "quality": self.quality_spin.value(),
            "subsampling": self.subsampling.currentText(),
            "png_colors": self.png_colors.value(),
            "max_side": self.max_side.value(),
            "strip_exif": self.strip_exif.isChecked(),
            "target_kb": self.target_kb.value() if self.target_enable.isChecked() else 0,
            "skip_if_larger": self.skip_if_larger.isChecked(),
        }

    def set_files(self, paths: list[Path]) -> None:
        """工作区在文件列表变化时调用。"""
        self._files = list(paths)
        self._schedule_preview()

    # ---------- 交互 ----------
    def _on_preset(self, button_id: int) -> None:
        name = list(PRESETS)[button_id]
        quality, subsampling, colors = PRESETS[name]
        # 批量改值时先屏蔽信号，避免触发三次预览
        for widget in (
            self.quality_slider,
            self.quality_spin,
            self.png_colors,
        ):
            widget.blockSignals(True)
        self.subsampling.blockSignals(True)

        self.quality_slider.setValue(quality)
        self.quality_spin.setValue(quality)
        self.subsampling.setCurrentText(subsampling)
        self.png_colors.setValue(colors)

        for widget in (
            self.quality_slider,
            self.quality_spin,
            self.png_colors,
        ):
            widget.blockSignals(False)
        self.subsampling.blockSignals(False)

        self._schedule_preview()

    def _on_target_toggled(self, checked: bool) -> None:
        # 启用目标体积后，质量/颜色数由二分查找决定，灰掉避免误解
        self.quality_slider.setEnabled(not checked)
        self.quality_spin.setEnabled(not checked)
        self.png_colors.setEnabled(not checked)
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        if self._files:
            self._timer.start()

    def _run_preview(self) -> None:
        if not self._files:
            self.preview.setText("导入文件后，这里会显示压缩后的预计体积")
            return

        src = self._files[0]
        if not src.exists():
            return

        self.preview.setText(f"正在测算 {src.name} …")
        params = self.values()
        if params["target_kb"] > 0:
            self.preview.setText(
                f"已启用目标体积 {params['target_kb']} KB，"
                "实际结果以批量处理为准（会逐个文件二分查找质量）"
            )
            return

        task = _PreviewTask(src, params)
        task.signals.done.connect(self._on_preview_done)
        task.signals.failed.connect(self._on_preview_failed)
        self._pool.start(task)

    def _on_preview_done(self, size: int, strategy: str) -> None:
        if not self._files:
            return
        src = self._files[0]
        try:
            before = src.stat().st_size
        except OSError:
            return
        if size <= 0:
            self.preview.setText(f"{src.name}：压缩失败")
            return
        saved = before - size
        ratio = saved / before * 100 if before else 0
        self.preview.setText(
            f"以 {src.name} 为样本测算：\n"
            f"　{human_size(before)} → {human_size(size)}"
            f"　（省 {ratio:.1f}%）\n"
            f"　方案：{strategy}"
        )

    def _on_preview_failed(self, message: str) -> None:
        self.preview.setText(f"预览失败：{message}")
