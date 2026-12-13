"""插件层的公共工具。

拆分、分割这类功能会产生多个输出文件，需要「把目录里新增的文件收拢回来」
的能力。图片侧和 PDF 侧共用这一份。

铁律：本文件不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from pathlib import Path


def snapshot(directory: Path) -> set[Path]:
    """记录目录当前的文件集合。"""
    if not directory.exists():
        return set()
    return {p for p in directory.iterdir() if p.is_file()}


def collect_new(directory: Path, before: set[Path]) -> list[Path]:
    """返回目录里相对 before 新增的文件，按文件名排序。"""
    if not directory.exists():
        return []
    current = {p for p in directory.iterdir() if p.is_file()}
    return sorted(current - before, key=lambda p: p.name)


def fresh_subdir(parent: Path, name: str) -> Path:
    """在 parent 下建一个不重名的子目录。

    拆分、分割这类会产生多文件的功能用它隔离输出，
    避免和批量任务里其他文件的输出混在一起。
    """
    target = parent / name
    index = 1
    while target.exists():
        target = parent / f"{name}_{index}"
        index += 1
    target.mkdir(parents=True, exist_ok=True)
    return target
