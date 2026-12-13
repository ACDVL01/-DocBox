"""打包后裁剪：删掉打包进去但运行时用不到的文件。

为什么不在 .spec 里用 excludes：
    PyMuPDF 的 ONNX 模型和 MuPDF 开发库是通过 PyMuPDF 自带的 hook
    以「数据文件」形式收集的，excludes 只能排除 Python 模块，管不到数据文件。
    所以只能在 COLLECT 之后把文件删掉。

用法（必须在 PyInstaller 之后、ISCC 之前跑）：
    .venv\\Scripts\\python.exe build\\trim.py

每一项都注明了判断依据。想恢复某一项，把它从下面删掉重新打包即可。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "蓝莓DocBox"

# ---- 整个目录删除 ----
DIRECTORIES = [
    # 49 MB。PyMuPDF 的 AI 版面分析模型（ONNX），用于 pymupdf.layout。
    # 全项目搜索 pymupdf.layout / import layout 零引用，我们只用它渲染和写 PDF。
    "_internal/pymupdf/layout",
    # 6.7 MB。MuPDF 的开发用静态库（.lib）和头文件，运行时不需要。
    "_internal/pymupdf/mupdf-devel",
]

# ---- 通配删除 ----
PATTERNS = [
    # PySide6 自带 99 个语言包共 7 MB，我们只需要中文和英文。
    # 保留 zh_CN / en，其余删掉 —— 不影响 Qt 标准对话框的中文显示。
    # 注意用 qt_*.qm 而不是 qt_*_*.qm：文件名是 qt_ar.qm（一个下划线），
    # 写两个下划线会一个都匹配不上。
    "_internal/PySide6/translations/qt_*.qm",
    "_internal/PySide6/translations/qtbase_*.qm",
    "_internal/PySide6/translations/qtdeclarative_*.qm",
    "_internal/PySide6/translations/qtquick_*.qm",
    # 外部工具自带的文档。
    # 注意只删文档，不动 ImageMagick 的 *.xml / *.icc —— 那些是它的运行配置。
    "_internal/bin/*.md",
    "_internal/bin/*.txt",
    "_internal/bin/*.bat",
    "_internal/bin/COPYRIGHT",
]

# ---- 保留清单：通配符会误伤的文件 ----
KEEP = {
    # Qt 的英文包是其他语言的 fallback，删了会让缺失语言的环境显示乱码
    "qt_en.qm",
    "qtbase_en.qm",
    "qt_zh_CN.qm",
    "qtbase_zh_CN.qm",
}

# 明确不删、说明原因的项目（防止以后有人「顺手优化」掉）：
#   opengl32sw.dll (19.7 MB) —— Qt 的软件 OpenGL 后备。
#       纯 QWidget 程序理论上不需要它，但在没有 GPU 加速的虚拟机/远程桌面上
#       Qt 可能仍会加载它，删掉有启动失败的风险。收益 17%，不值得赌。
#   PIL/_avif*.pyd (7.5 MB) —— 图片转 PDF 要用 PIL 读图片尺寸，
#       SUPPORTED 里包含 .avif，删了会让 AVIF 输入静默失败。


def total_bytes(root: Path) -> int:
    """文件实际字节数。

    不用 du：du 报的是磁盘块占用，文件多时比实际字节大不少，
    报出来的「省了多少」会失真。
    """
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())


def main() -> int:
    if not DIST.is_dir():
        print(f"找不到打包产物：{DIST}")
        print("请先跑 PyInstaller")
        return 1

    before = total_bytes(DIST)
    removed_files = 0
    removed_dirs = 0

    for rel in DIRECTORIES:
        target = DIST / rel
        if target.is_dir():
            shutil.rmtree(target)
            removed_dirs += 1
            print(f"  删除目录  {rel}")

    for pattern in PATTERNS:
        for path in DIST.glob(pattern):
            if path.is_file() and path.name not in KEEP:
                path.unlink()
                removed_files += 1

    after = total_bytes(DIST)
    saved = before - after
    print()
    print(f"删除 {removed_dirs} 个目录、{removed_files} 个文件")
    print(f"体积 {before / 1048576:.1f} MB → {after / 1048576:.1f} MB（省 {saved / 1048576:.1f} MB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
