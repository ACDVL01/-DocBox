"""路径与文件名工具。

所有路径解析都走这里，保证开发期（源码运行）和发布期（PyInstaller 冻结）
拿到的是同一套目录布局。

目录约定：
    <app_root>/bin/        外部工具 exe（magick.exe / pdfcpu.exe ...）
    <app_root>/resources/  字体、图标
    <app_root>/output/     默认输出目录

冻结后的差异（PyInstaller onedir）：
    exe 在  dist/蓝莓DocBox/蓝莓DocBox.exe
    数据在 dist/蓝莓DocBox/_internal/bin/   ← PyInstaller 把 datas 放在这里

所以 bin 和 resources 必须按「exe 同级 → _internal」的顺序查找：
前者优先，是为了让用户能自行替换/升级外部工具；
后者是打包时带进去的兜底。日志、输出这类要写入的东西只能放 exe 同级，
因为 _internal 在升级程序时会被覆盖。
"""
from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    """程序根目录，用于放需要写入的东西（日志、输出、配置）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def _search_roots() -> list[Path]:
    """可能存放 bin/resources 的根目录，按优先级排列。"""
    if getattr(sys, "frozen", False):
        roots = [Path(sys.executable).resolve().parent]
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            roots.append(Path(meipass))
        return roots
    return [Path(__file__).resolve().parents[2]]


def _find_dir(name: str) -> Path:
    for root in _search_roots():
        candidate = root / name
        if candidate.is_dir():
            return candidate
    # 都没找到时返回合理默认值，让调用方能给出有意义的报错
    return app_root() / name


def bin_dir() -> Path:
    """外部工具目录。冻结后会自动在 exe 同级和 _internal 之间查找。"""
    return _find_dir("bin")


def resources_dir() -> Path:
    """资源目录（字体、图标）。"""
    return _find_dir("resources")


def output_dir() -> Path:
    d = app_root() / "output"
    d.mkdir(parents=True, exist_ok=True)
    return d


def unique_path(target: Path) -> Path:
    """若目标已存在，追加 _1 / _2 ... 直到不冲突。

    绝不静默覆盖用户已有文件——这是这类工具最容易惹祸的地方。
    """
    if not target.exists():
        return target
    stem, suffix, parent = target.stem, target.suffix, target.parent
    n = 1
    while True:
        candidate = parent / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def human_size(num_bytes: int) -> str:
    """把字节数转成人类可读格式。"""
    step = 1024.0
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < step or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= step
    return f"{value:.2f} TB"
