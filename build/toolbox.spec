# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置。

用法：
    .venv\\Scripts\\pyinstaller.exe build/toolbox.spec --clean

关键点（缺一个都会出问题）：
1. onedir 而非 onefile —— 启动快得多，且被杀软误报的概率低
2. bin/ 和 resources/ 用 datas 随包携带，不能指望运行时能找到
3. 插件是动态扫描的，必须 collect_submodules 收全，
   否则冻结后注册表为空，表现为「一个功能都没有」
"""
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent
APP_NAME = "蓝莓DocBox"
# exe 图标必须是 .ico，PyInstaller 不认 SVG。
# 转换方式：Qt 的 QSvgRenderer 渲染成 256x256 PNG，再用 Pillow 写多尺寸 ICO。
ICON = ROOT / "resources" / "icons" / "blueberry.ico"


def _datas():
    """收集需要随包携带的非代码资源。"""
    pairs = []
    for folder in ("bin", "resources"):
        src = ROOT / folder
        if src.exists():
            for path in src.rglob("*"):
                if path.is_file():
                    pairs.append((str(path), str(path.parent.relative_to(ROOT))))
    return pairs


hidden_imports = collect_submodules("app.plugins")
# 让冻结后的程序仍能找到 app.plugins 这个包
hidden_imports += ["app.plugins"]

# 下面这些是在函数内部「延迟导入」的，PyInstaller 静态分析扫不到，
# 不显式声明的话打出来的 exe 会在用到时才报 ModuleNotFoundError：
#   pymupdf  —— pdf/to_images/core.py 和 image/to_pdf/core.py 的 run() 里
#   PIL      —— _save_webp() 和 to_pdf 的「按原图尺寸」分支里
hidden_imports += [
    "pymupdf",
    "fitz",  # PyMuPDF 的旧名，某些版本仍需要
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=_datas(),
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "pydoc",
        "test",
        "matplotlib",
        "numpy",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # 不要控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
