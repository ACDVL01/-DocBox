"""设计系统：设计令牌 + QSS 样式表生成。

设计方向：精密工具（precision tool）。
    这是一个处理文档和图片的桌面工具，使用者会长时间盯着它。
    所以基调是「冷静的中性面 + 一个明确的强调色 + 清晰的分区」，
    不做装饰性渐变和阴影，靠边框和背景色差建立层级。

Qt QSS 的能力边界（写样式前必须知道，否则会白写）：
    支持：border / border-radius / background / padding / margin / font / color
    不支持：box-shadow、transition、CSS 变量、:focus-visible
    所以这里用「边框 + 背景色差」代替阴影，用 :focus 代替 :focus-visible，
    令牌在 Python 里定义，再格式化进 QSS 字符串。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

# ============================================================
# 设计令牌
# ============================================================

# 字体：Windows 中文界面字体优先，退化到系统 UI 字体
FONT_FAMILY = '"Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif'
FONT_MONO = '"Cascadia Mono", "Consolas", "Microsoft YaHei UI", monospace'

# 字号阶梯（px）。桌面工具偏紧凑，正文 13px 比 14px 更省空间
SIZE_CAPTION = 11
SIZE_SMALL = 12
SIZE_BODY = 13
SIZE_SUBTITLE = 15
SIZE_TITLE = 19

# 间距阶梯，4px 基数
SPACE_XS = 4
SPACE_SM = 8
SPACE_MD = 12
SPACE_LG = 16
SPACE_XL = 20
SPACE_2XL = 28

# 圆角
RADIUS_SM = 4
RADIUS_MD = 6
RADIUS_LG = 10

# 关键尺寸
SIDEBAR_WIDTH = 224
TOPBAR_HEIGHT = 52
CONTROL_HEIGHT = 32
BUTTON_HEIGHT = 34
PRIMARY_BUTTON_HEIGHT = 40

# 亮色主题
LIGHT = {
    "bg_app": "#f4f5f7",
    "bg_sidebar": "#eceef1",
    "bg_surface": "#ffffff",
    "bg_subtle": "#f7f8fa",
    "bg_input": "#ffffff",
    "bg_hover": "#e8eaee",
    "border": "#e1e4e9",
    "border_strong": "#cdd2da",
    "text_primary": "#16181d",
    "text_secondary": "#565e6d",
    "text_tertiary": "#8891a0",
    "accent": "#3b5bdb",
    "accent_hover": "#3450c8",
    "accent_pressed": "#2c44ad",
    "accent_soft": "#eef1fd",
    "accent_border": "#c5cff8",
    "success": "#2f9e44",
    "success_soft": "#ebfbee",
    "warning": "#e8590c",
    "danger": "#e03131",
    "danger_soft": "#fff5f5",
    "on_accent": "#ffffff",
    "selection": "#eef1fd",
}

# 暗色主题
DARK = {
    "bg_app": "#16181c",
    "bg_sidebar": "#1c1f24",
    "bg_surface": "#22252b",
    "bg_subtle": "#1e2127",
    "bg_input": "#1a1d22",
    "bg_hover": "#2b2f37",
    "border": "#2f343c",
    "border_strong": "#3d434d",
    "text_primary": "#e8eaed",
    "text_secondary": "#a2a9b5",
    "text_tertiary": "#737b89",
    "accent": "#5c7cfa",
    "accent_hover": "#748ffc",
    "accent_pressed": "#4c6ef5",
    "accent_soft": "#252b3d",
    "accent_border": "#3a4468",
    "success": "#51cf66",
    "success_soft": "#1e2a22",
    "warning": "#ff922b",
    "danger": "#ff6b6b",
    "danger_soft": "#2e2224",
    "on_accent": "#ffffff",
    "selection": "#2a3040",
}

THEMES = {"light": LIGHT, "dark": DARK}


def _icon_url(name: str) -> str:
    """把图标文件名解析成 QSS 可用的 url()。找不到返回空串。"""
    from app.core.paths import resources_dir

    path = resources_dir() / "icons" / name
    if not path.is_file():
        return ""
    return path.as_posix()


def app_icon_path() -> Path | None:
    """应用图标（SVG）路径。冻结后会自动在 exe 同级和 _internal 之间查找。"""
    from app.core.paths import resources_dir

    path = resources_dir() / "icons" / "blueberry.svg"
    return path if path.is_file() else None


def load_app_icon(size: int = 0):
    """加载应用图标为 QIcon。size>0 时返回缩放后的 QPixmap。找不到返回 None。"""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon, QPixmap

    path = app_icon_path()
    if path is None:
        return None
    if size <= 0:
        return QIcon(str(path))
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    return pixmap.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


# ============================================================
# QSS 生成
# ============================================================
def build_stylesheet(theme: str = "light") -> str:
    """生成完整 QSS。theme 为 "light" 或 "dark"。"""
    c = THEMES.get(theme, LIGHT)
    f = FONT_FAMILY

    # 对勾图标路径必须在运行时解析：冻结后 resources 的位置和源码期不同。
    # Qt QSS 的 url() 在 Windows 上要求正斜杠，所以用 as_posix()。
    check_icon = _icon_url("check.svg")

    return f"""
/* ================= 全局 ================= */
QWidget {{
    font-family: {f};
    font-size: {SIZE_BODY}px;
    color: {c['text_primary']};
}}
QMainWindow, QDialog {{ background: {c['bg_app']}; }}

/* 工作区容器必须显式上色。
   QScrollArea 的 viewport 和内容控件都是普通 QWidget，不指定背景的话
   深色主题下会露出 Qt 默认的浅色调色板 —— 卡片是深色但底板是白的，
   浅色文字直接看不见。 */
QScrollArea {{
    background: {c['bg_app']};
    border: none;
}}
QScrollArea > QWidget {{ background: {c['bg_app']}; }}
QWidget#WorkspaceContent, QWidget#WorkspaceFooter {{ background: {c['bg_app']}; }}
QWidget#HeadBlock {{ background: transparent; }}

/* ================= 顶栏 ================= */
QWidget#TopBar {{
    background: {c['bg_surface']};
    border-bottom: 1px solid {c['border']};
}}
QLabel#BrandName {{
    font-size: {SIZE_SUBTITLE}px;
    font-weight: 600;
    color: {c['text_primary']};
}}
/* 品牌图标是 SVG 位图，不设背景和内边距，否则会在图标周围多出一圈色块 */
QLabel#BrandMark {{
    background: transparent;
    border: none;
    padding: 0;
}}
QLabel#StatusPill {{
    background: {c['bg_subtle']};
    border: 1px solid {c['border']};
    border-radius: 11px;
    padding: 3px 10px;
    color: {c['text_secondary']};
    font-size: {SIZE_SMALL}px;
}}
QLabel#StatusPill[state="ok"] {{
    background: {c['success_soft']};
    border-color: {c['success']};
    color: {c['success']};
}}
QLabel#StatusPill[state="warn"] {{
    background: {c['danger_soft']};
    border-color: {c['danger']};
    color: {c['danger']};
}}

/* ================= 侧边栏 ================= */
QWidget#Sidebar {{
    background: {c['bg_sidebar']};
    border-right: 1px solid {c['border']};
}}
QLabel#SidebarHeading {{
    color: {c['text_tertiary']};
    font-size: {SIZE_CAPTION}px;
    font-weight: 600;
    padding-left: 8px;
}}
QLabel#NavCategory {{
    color: {c['text_tertiary']};
    font-size: {SIZE_CAPTION}px;
    font-weight: 600;
    padding: 10px 8px 4px 8px;
}}
QPushButton#NavItem {{
    background: transparent;
    border: none;
    border-radius: {RADIUS_MD}px;
    height: 30px;
    padding: 0 10px;
    text-align: left;
    color: {c['text_secondary']};
    font-size: {SIZE_BODY}px;
    font-weight: 400;
}}
QPushButton#NavItem:hover {{
    background: {c['bg_hover']};
    color: {c['text_primary']};
}}
QPushButton#NavItem:checked {{
    background: {c['accent']};
    color: {c['on_accent']};
    font-weight: 600;
}}
QPushButton#NavItem:checked:hover {{
    background: {c['accent_hover']};
    color: {c['on_accent']};
}}

/* ================= 卡片 ================= */
QWidget#Card {{
    background: {c['bg_surface']};
    border: 1px solid {c['border']};
    border-radius: {RADIUS_LG}px;
}}
QLabel#CardTitle {{
    font-size: {SIZE_BODY}px;
    font-weight: 600;
    color: {c['text_primary']};
}}
QLabel#CardHint {{
    font-size: {SIZE_SMALL}px;
    color: {c['text_tertiary']};
}}

/* ================= 工作区头部 ================= */
QLabel#OpTitle {{
    font-size: {SIZE_TITLE}px;
    font-weight: 700;
    color: {c['text_primary']};
}}
QLabel#OpSummary {{
    font-size: {SIZE_BODY}px;
    color: {c['text_secondary']};
    line-height: 1.5;
}}
QLabel#CategoryChip {{
    background: {c['accent_soft']};
    border: 1px solid {c['accent_border']};
    color: {c['accent']};
    font-size: {SIZE_CAPTION}px;
    font-weight: 600;
    border-radius: 10px;
    padding: 2px 9px;
}}

/* ================= 按钮 ================= */
QPushButton {{
    background: {c['bg_surface']};
    border: 1px solid {c['border_strong']};
    border-radius: {RADIUS_MD}px;
    padding: 0 {SPACE_MD}px;
    height: {BUTTON_HEIGHT}px;
    color: {c['text_primary']};
    font-size: {SIZE_BODY}px;
}}
QPushButton:hover {{
    background: {c['bg_hover']};
    border-color: {c['text_tertiary']};
}}
QPushButton:pressed {{ background: {c['border']}; }}
/* 可勾选按钮的选中态。不写这条的话，QButtonGroup 里勾中的按钮
   和没勾中的长得一模一样，用户点了没有任何反馈。
   #NavItem 和 #PrimaryButton 有自己的 :checked 规则，优先级更高不受影响。 */
QPushButton:checked {{
    background: {c['accent']};
    border-color: {c['accent']};
    color: {c['on_accent']};
    font-weight: 600;
}}
QPushButton:checked:hover {{
    background: {c['accent_hover']};
    border-color: {c['accent_hover']};
}}
QPushButton:checked:disabled {{
    background: {c['border']};
    border-color: {c['border']};
    color: {c['text_tertiary']};
}}
QPushButton:disabled {{
    color: {c['text_tertiary']};
    border-color: {c['border']};
    background: {c['bg_subtle']};
}}

/* 次要按钮：更安静，用于列表工具栏 */
QPushButton#GhostButton {{
    background: transparent;
    border: 1px solid transparent;
    height: 26px;
    padding: 0 {SPACE_SM}px;
    color: {c['text_secondary']};
    font-size: {SIZE_SMALL}px;
}}
QPushButton#GhostButton:hover {{
    background: {c['bg_hover']};
    color: {c['text_primary']};
}}

/* 主操作：全应用唯一的高强调按钮 */
QPushButton#PrimaryButton {{
    background: {c['accent']};
    border: 1px solid {c['accent']};
    border-radius: {RADIUS_MD}px;
    height: {PRIMARY_BUTTON_HEIGHT}px;
    color: {c['on_accent']};
    font-size: {SIZE_SUBTITLE}px;
    font-weight: 600;
}}
QPushButton#PrimaryButton:hover {{
    background: {c['accent_hover']};
    border-color: {c['accent_hover']};
}}
QPushButton#PrimaryButton:pressed {{
    background: {c['accent_pressed']};
}}
QPushButton#PrimaryButton:disabled {{
    background: {c['border']};
    border-color: {c['border']};
    color: {c['text_tertiary']};
}}

/* ================= 输入控件 ================= */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {c['bg_input']};
    border: 1px solid {c['border_strong']};
    border-radius: {RADIUS_MD}px;
    padding: 0 {SPACE_SM}px;
    height: {CONTROL_HEIGHT}px;
    color: {c['text_primary']};
    selection-background-color: {c['accent']};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {c['accent']};
    border-width: 2px;
    padding: 0 {SPACE_SM - 1}px;
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    background: {c['bg_subtle']};
    color: {c['text_tertiary']};
    border-color: {c['border']};
}}
QLineEdit:read-only {{ background: {c['bg_subtle']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
/* 不自定义箭头：Qt QSS 不支持 CSS 三角形写法（border-top 那个技巧），
   写了会渲染成一个深色小方块。保留 Qt 原生箭头即可。 */
QComboBox QAbstractItemView {{
    background: {c['bg_surface']};
    border: 1px solid {c['border_strong']};
    border-radius: {RADIUS_MD}px;
    padding: 4px;
    outline: none;
    selection-background-color: {c['accent']};
    selection-color: {c['on_accent']};
}}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    width: 18px;
    border: none;
    background: transparent;
}}

/* ================= 滑块 ================= */
QSlider::groove:horizontal {{
    height: 4px;
    background: {c['border']};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {c['accent']};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {c['bg_surface']};
    border: 2px solid {c['accent']};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider::handle:horizontal:hover {{ border-color: {c['accent_hover']}; }}

/* ================= 复选框 ================= */
QCheckBox {{ spacing: {SPACE_SM}px; color: {c['text_primary']}; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {c['border_strong']};
    border-radius: {RADIUS_SM}px;
    background: {c['bg_input']};
}}
QCheckBox::indicator:hover {{ border-color: {c['accent']}; }}
/* 选中态用 SVG 画对勾。完全自定义 indicator 的 background 后 Qt 不会自己画勾，
   必须显式给 image，否则只剩一个纯色方块。 */
QCheckBox::indicator:checked {{
    background: {c['accent']};
    border-color: {c['accent']};
    image: url("{check_icon}");
}}
QCheckBox::indicator:disabled {{ background: {c['bg_subtle']}; border-color: {c['border']}; }}

/* ================= 表单标签 ================= */
QFormLayout QLabel {{
    color: {c['text_secondary']};
    font-size: {SIZE_BODY}px;
}}

/* ================= 拖拽区 ================= */
QFrame#DropZone {{
    border: 1.5px dashed {c['border_strong']};
    border-radius: {RADIUS_LG}px;
    background: {c['bg_subtle']};
}}
QFrame#DropZone[active="true"] {{
    border-color: {c['accent']};
    background: {c['accent_soft']};
}}
QLabel#DropHint {{
    color: {c['text_secondary']};
    font-size: {SIZE_BODY}px;
}}
QLabel#DropSub {{
    color: {c['text_tertiary']};
    font-size: {SIZE_SMALL}px;
}}
QPushButton#DropBrowse {{
    background: transparent;
    border: none;
    color: {c['accent']};
    font-size: {SIZE_SMALL}px;
    height: 22px;
    padding: 0 4px;
}}
QPushButton#DropBrowse:hover {{ color: {c['accent_hover']}; text-decoration: underline; }}

/* ================= 文件列表 ================= */
QListWidget#FileList {{
    background: {c['bg_input']};
    border: 1px solid {c['border']};
    border-radius: {RADIUS_MD}px;
    padding: 4px;
    outline: none;
}}
QListWidget#FileList::item {{
    padding: 5px 8px;
    border-radius: {RADIUS_SM}px;
    color: {c['text_primary']};
}}
QListWidget#FileList::item:hover {{ background: {c['bg_hover']}; }}
QListWidget#FileList::item:selected {{
    background: {c['selection']};
    color: {c['accent']};
}}
QLabel#FileCount {{ color: {c['text_secondary']}; font-size: {SIZE_SMALL}px; }}
QLabel#EmptyHint {{
    color: {c['text_tertiary']};
    font-size: {SIZE_BODY}px;
}}

/* ================= 进度 ================= */
QProgressBar {{
    background: {c['border']};
    border: none;
    border-radius: 3px;
    height: 6px;
    text-align: center;
}}
QProgressBar::chunk {{
    background: {c['accent']};
    border-radius: 3px;
}}
QLabel#ProgressStatus {{
    font-size: {SIZE_SMALL}px;
    color: {c['text_secondary']};
}}
QLabel#ProgressStatus[state="done"] {{ color: {c['success']}; font-weight: 600; }}
QLabel#ProgressStatus[state="error"] {{ color: {c['danger']}; font-weight: 600; }}

/* ================= 日志 ================= */
QPlainTextEdit#LogView {{
    background: {c['bg_subtle']};
    border: 1px solid {c['border']};
    border-radius: {RADIUS_MD}px;
    padding: {SPACE_SM}px;
    font-family: {FONT_MONO};
    font-size: {SIZE_SMALL}px;
    color: {c['text_secondary']};
    selection-background-color: {c['accent']};
}}

/* ================= 滚动条 ================= */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {c['border_strong']};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {c['text_tertiary']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{
    background: {c['border_strong']};
    border-radius: 4px;
    min-width: 32px;
}}

/* ================= 菜单 ================= */
QMenuBar {{
    background: {c['bg_surface']};
    border-bottom: 1px solid {c['border']};
    padding: 2px 6px;
}}
QMenuBar::item {{ padding: 5px 10px; border-radius: {RADIUS_SM}px; }}
QMenuBar::item:selected {{ background: {c['bg_hover']}; }}
QMenu {{
    background: {c['bg_surface']};
    border: 1px solid {c['border_strong']};
    border-radius: {RADIUS_MD}px;
    padding: 5px;
}}
QMenu::item {{ padding: 6px 26px 6px 14px; border-radius: {RADIUS_SM}px; }}
QMenu::item:selected {{ background: {c['accent']}; color: {c['on_accent']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 8px; }}

/* ================= 状态栏 ================= */
QStatusBar {{
    background: {c['bg_surface']};
    border-top: 1px solid {c['border']};
    color: {c['text_tertiary']};
    font-size: {SIZE_SMALL}px;
}}
QStatusBar::item {{ border: none; }}

/* ================= 分隔条 ================= */
QSplitter::handle {{ background: transparent; }}
QSplitter::handle:horizontal {{ width: 1px; background: {c['border']}; }}

/* ================= 消息框 ================= */
QMessageBox {{ background: {c['bg_surface']}; }}
QMessageBox QLabel {{ color: {c['text_primary']}; }}
"""


def apply_theme(app: QApplication, theme: str = "light") -> None:
    """把样式表应用到整个应用。"""
    app.setStyleSheet(build_stylesheet(theme))
