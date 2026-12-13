"""程序入口。

只做三件事：初始化日志、建 QApplication、开主窗口。
业务逻辑一律不写在这里。

特殊开关：
    蓝莓DocBox.exe --selftest
        不开界面，把运行环境、路径、已加载功能、外部工具状态写成
        <程序目录>/selftest.txt 后退出。
        打包后是窗口模式（没有控制台），出问题只能靠这个文件定位。
"""
from __future__ import annotations

import sys

from app.core.logger import setup_logging


def run_selftest() -> int:
    """自检：把关键运行状态写成文本文件。不需要图形环境。"""
    from app.core.adapters import probe_all
    from app.core.loader import load_plugins
    from app.core.paths import app_root, bin_dir, resources_dir
    from app.core.registry import REGISTRY

    lines: list[str] = []
    lines.append("=== 蓝莓DocBox自检报告 ===")
    lines.append(f"Python        : {sys.version.split()[0]}")
    lines.append(f"frozen        : {getattr(sys, 'frozen', False)}")
    lines.append(f"app_root      : {app_root()}")
    lines.append(f"bin_dir       : {bin_dir()}  (存在={bin_dir().is_dir()})")
    lines.append(f"resources_dir : {resources_dir()}  (存在={resources_dir().is_dir()})")
    lines.append("")

    try:
        import pymupdf

        lines.append(f"PyMuPDF       : {pymupdf.__version__}")
    except ImportError:
        lines.append("PyMuPDF       : 未安装（PDF 转图片 / 图片转 PDF 不可用）")
    try:
        import PIL

        lines.append(f"Pillow        : {PIL.__version__}")
    except ImportError:
        lines.append("Pillow        : 未安装")
    lines.append("")

    load_plugins()
    lines.append(f"已加载功能    : {len(REGISTRY)} 个")
    for op in REGISTRY.values():
        mode = "自定义面板" if op.panel else "自动表单"
        lines.append(f"    [{op.category}] {op.label}  ({mode})")
    lines.append("")

    lines.append("外部工具      :")
    ready = 0
    for info in probe_all():
        if info.available:
            ready += 1
            lines.append(f"    [就绪] {info.name}")
            lines.append(f"           {info.path}")
            lines.append(f"           {info.version[:70]}")
        else:
            lines.append(f"    [缺失] {info.name} —— {info.detail.splitlines()[0]}")
    lines.append(f"    小计 {ready} 个就绪")
    lines.append("")

    problems: list[str] = []
    if len(REGISTRY) < 14:
        problems.append(f"功能数只有 {len(REGISTRY)} 个，预期 14 个")
    if ready < len(probe_all()):
        problems.append("有外部工具缺失")

    # 真实 PDF 往返：build/trim.py 会删掉 pymupdf/layout 和 mupdf-devel 来省 56 MB，
    # 这里确认删完之后渲染和写 PDF 仍然正常。静态检查不足以保证这点，
    # pymupdf 对 layout 的依赖是延迟导入的，只有真跑一次才知道。
    try:
        import pymupdf

        doc = pymupdf.open()
        page = doc.new_page(width=200, height=100)
        page.insert_text((10, 50), "测试", fontname="china-ss", fontsize=20)
        pix = page.get_pixmap(dpi=72)
        if pix.width <= 0 or pix.height <= 0:
            problems.append("PyMuPDF 渲染返回空图像")
        if pymupdf.get_text_length("测试", fontname="china-ss", fontsize=20) <= 0:
            problems.append("PyMuPDF 量字宽返回 0（china-ss 字体不可用）")
        doc.close()
        lines.append("PDF 往返测试  : 通过")
    except Exception as exc:
        problems.append(f"PyMuPDF 无法渲染 PDF：{exc}")
        lines.append(f"PDF 往返测试  : 失败 —— {exc}")

    lines.append("结论          : " + ("通过" if not problems else "有问题"))
    for problem in problems:
        lines.append(f"    - {problem}")

    report = "\n".join(lines)
    target = app_root() / "selftest.txt"
    target.write_text(report, encoding="utf-8")
    return 0 if not problems else 1


def main() -> int:
    setup_logging()

    if "--selftest" in sys.argv:
        return run_selftest()

    from PySide6.QtWidgets import QApplication

    # Qt6 默认即启用高分屏缩放，不需要额外设置
    app = QApplication(sys.argv)
    app.setApplicationName("蓝莓DocBox")
    app.setOrganizationName("刘濯雨")

    from app.core.settings import Settings
    from app.ui.theme import apply_theme

    # 主题要在建窗口之前应用，否则首帧会闪一下默认样式
    apply_theme(app, Settings().get("theme", "light"))

    # 延后导入：日志和 QApplication 就绪后再加载界面模块
    from app.ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
