"""图片压缩核心算法。

三路整合策略（实测数据支撑）：
    JPEG / WebP / 其他  →  ImageMagick（quality + 色度子采样 + 缩放 + 去元数据）
    PNG 第一步          →  pngquant 量化（一步省 66%~77%）
    PNG 第二步          →  oxipng 无损重压（相对量化输出再省约 12%）

工具缺失时自动降级，不会失败：
    无 pngquant  →  PNG 退回 ImageMagick 处理
    无 oxipng    →  跳过重压，直接输出量化结果

「按目标体积压缩」是本模块独有的能力 —— 没有任何开源工具提供，
需要对质量值（或颜色数）做二分查找。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from app.core.adapters import MagickAdapter, OxipngAdapter, PngquantAdapter
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import human_size, unique_path

log = get_logger("image.compress")

PNG_SUFFIXES = {".png", ".apng"}
# JPEG 的色度子采样：数值越小体积越小、色彩细节越少
SAMPLING = {"4:4:4": "4:4:4", "4:2:2": "4:2:2", "4:2:0": "4:2:0"}


@dataclass
class FileOutcome:
    """单个文件的压缩结果，供界面展示。"""

    source: Path
    output: Path | None
    before: int
    after: int
    note: str = ""

    @property
    def saved(self) -> int:
        return self.before - self.after

    @property
    def ratio(self) -> float:
        return (self.saved / self.before * 100) if self.before else 0.0


# ---------- 工具可用性（只探测一次） ----------
def _tools() -> tuple[MagickAdapter, PngquantAdapter | None, OxipngAdapter | None]:
    magick = MagickAdapter()
    magick.require()  # ImageMagick 是硬依赖，缺了就报错
    pngquant = PngquantAdapter()
    oxipng = OxipngAdapter()
    return (
        magick,
        pngquant if pngquant.locate() else None,
        oxipng if oxipng.locate() else None,
    )


# ---------- 基础压缩动作 ----------
def _magick_convert(
    magick: MagickAdapter,
    src: Path,
    dst: Path,
    *,
    quality: int,
    subsampling: str,
    max_side: int,
    strip: bool,
    token: CancelToken,
) -> None:
    resize = None
    if max_side > 0:
        # "1920x1920>" 表示只有超过时才缩小，不会把小图放大
        resize = f"{max_side}x{max_side}>"

    extra: list[str] = []
    if src.suffix.lower() in {".jpg", ".jpeg"}:
        extra += ["-sampling-factor", SAMPLING.get(subsampling, "4:2:0")]
    # 去掉会被破坏的元数据，保留色彩配置以免偏色
    extra += ["+profile", "!icc,*"]

    magick.run_checked(
        magick.convert_args(
            src,
            dst,
            strip=strip,
            quality=quality,
            resize=resize,
            extra=extra,
        ),
        token=token,
    )


def _compress_png(
    magick: MagickAdapter,
    pngquant: PngquantAdapter | None,
    oxipng: OxipngAdapter | None,
    src: Path,
    dst: Path,
    *,
    colors: int,
    quality: int,
    max_side: int,
    strip: bool,
    skip_if_larger: bool,
    token: CancelToken,
) -> str:
    """PNG 压缩。返回本次实际用了哪种方案（用于界面提示）。

    量化是有损且**可能变大**的操作：Floyd-Steinberg 抖动在平滑渐变图上会产生
    大量噪点，PNG 的 deflate 完全压不动，实测 2.9KB 的渐变图量化后会变成 107KB。
    所以每次量化后必须立即比对体积，变大就换方案而不是硬写出去。

    尝试顺序：
        1. pngquant 带抖动   —— 照片、截图效果最好
        2. pngquant 关抖动   —— 渐变图的救星（--nofs）
        3. ImageMagick       —— 不量化，只做缩放和去元数据
    """
    work = dst.with_name(dst.stem + ".__stage.png")
    strategy = "ImageMagick"
    quantized = False

    try:
        src_size = src.stat().st_size
    except OSError:
        src_size = 0

    if pngquant is not None and colors < 256:
        for dither, label in ((True, f"pngquant({colors}色)"), (False, f"pngquant({colors}色,无抖动)")):
            if token.cancelled:
                break
            try:
                ok, _ = pngquant.quantize(
                    src,
                    work,
                    colors=colors,
                    quality_min=0,
                    quality_max=100,
                    speed=4,
                    strip=strip,
                    skip_if_larger=False,  # 是否保留由本模块统一判断
                    dither=dither,
                    token=token,
                )
            except RuntimeError as exc:
                log.warning("pngquant 失败：%s", exc)
                break

            if not ok:
                continue

            work_size = work.stat().st_size if work.exists() else 0
            if 0 < work_size < src_size:
                quantized = True
                strategy = label
                break

            # 量化后反而变大，丢弃这次结果换下一种方案
            log.debug("%s 量化后变大（%d → %d），换方案", src.name, src_size, work_size)
            work.unlink(missing_ok=True)

    if not quantized:
        # 降级：用 ImageMagick 做缩放和去元数据，不量化
        _magick_convert(
            magick,
            src,
            work,
            quality=quality,
            subsampling="4:2:0",
            max_side=max_side,
            strip=strip,
            token=token,
        )

    # 第二步：无损重压
    if oxipng is not None:
        try:
            oxipng.run_checked(
                oxipng.optimize_args(work, dst, level="4", strip="safe"),
                token=token,
            )
            strategy += " + oxipng"
        except RuntimeError as exc:
            log.warning("oxipng 失败，保留未重压结果：%s", exc)
            shutil.move(str(work), str(dst))
    else:
        shutil.move(str(work), str(dst))

    if work.exists():
        work.unlink(missing_ok=True)
    return strategy


# ---------- 按目标体积二分查找 ----------
def _search_quality(
    magick: MagickAdapter,
    src: Path,
    dst: Path,
    *,
    target_bytes: int,
    subsampling: str,
    max_side: int,
    strip: bool,
    token: CancelToken,
) -> tuple[int, int] | None:
    """二分查找能压到 target_bytes 以内的最高质量值。

    返回 (质量值, 实际字节数)，找不到返回 None。
    质量与体积单调相关，所以二分是安全的；约 7 次尝试即可收敛。

    注意：搜索过程中每一轮都会覆盖 dst，而最后一轮很可能是超标的那次，
    所以找到最优质量后必须按它重新生成一次，否则磁盘上留下的不是最优解。
    """
    low, high = 5, 98
    best_quality: int | None = None

    while low <= high:
        if token.cancelled:
            return None
        mid = (low + high) // 2
        try:
            _magick_convert(
                magick,
                src,
                dst,
                quality=mid,
                subsampling=subsampling,
                max_side=max_side,
                strip=strip,
                token=token,
            )
        except (RuntimeError, InterruptedError):
            break

        size = dst.stat().st_size if dst.exists() else 0
        if 0 < size <= target_bytes:
            best_quality = mid
            low = mid + 1  # 还有余量，试试更高质量
        else:
            high = mid - 1  # 超出目标，降低质量

    if best_quality is None:
        dst.unlink(missing_ok=True)
        return None

    # 按最优质量重新生成，确保磁盘上的文件就是返回值对应的那个
    try:
        _magick_convert(
            magick,
            src,
            dst,
            quality=best_quality,
            subsampling=subsampling,
            max_side=max_side,
            strip=strip,
            token=token,
        )
    except (RuntimeError, InterruptedError):
        return None

    final = dst.stat().st_size if dst.exists() else 0
    return (best_quality, final) if final else None


def _search_colors(
    magick: MagickAdapter,
    pngquant: PngquantAdapter | None,
    oxipng: OxipngAdapter | None,
    src: Path,
    dst: Path,
    *,
    target_bytes: int,
    quality: int,
    max_side: int,
    strip: bool,
    token: CancelToken,
) -> tuple[int, int] | None:
    """PNG 按目标体积二分查找颜色数。返回 (颜色数, 实际字节数)。"""
    if pngquant is None:
        return None

    low, high = 2, 256
    best_colors: int | None = None

    while low <= high:
        if token.cancelled:
            return None
        mid = (low + high) // 2
        try:
            _compress_png(
                magick,
                pngquant,
                oxipng,
                src,
                dst,
                colors=mid,
                quality=quality,
                max_side=max_side,
                strip=strip,
                skip_if_larger=False,
                token=token,
            )
        except (RuntimeError, InterruptedError):
            break

        size = dst.stat().st_size if dst.exists() else 0
        if 0 < size <= target_bytes:
            best_colors = mid
            low = mid + 1  # 颜色更多画质更好
        else:
            high = mid - 1

    if best_colors is None:
        dst.unlink(missing_ok=True)
        return None

    # 同 _search_quality：按最优解重新生成
    try:
        _compress_png(
            magick,
            pngquant,
            oxipng,
            src,
            dst,
            colors=best_colors,
            quality=quality,
            max_side=max_side,
            strip=strip,
            skip_if_larger=False,
            token=token,
        )
    except (RuntimeError, InterruptedError):
        return None

    final = dst.stat().st_size if dst.exists() else 0
    return (best_colors, final) if final else None


# ---------- 对外入口 ----------
def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    quality: int = 80,
    subsampling: str = "4:2:0",
    png_colors: int = 256,
    max_side: int = 0,
    strip_exif: bool = True,
    target_kb: int = 0,
    skip_if_larger: bool = True,
) -> list[Path]:
    """批量压缩。返回实际写出的文件列表。

    被取消时返回已完成的部分。单个文件失败不影响整批。
    """
    if not files:
        return []

    magick, pngquant, oxipng = _tools()
    outcomes: list[FileOutcome] = []
    total = len(files)

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        base = (index - 1) * 100 // total
        span = 100 // total
        progress(base, f"处理 {src.name}")

        try:
            before = src.stat().st_size
        except OSError:
            log.warning("读不到文件大小：%s", src)
            continue

        dst = unique_path(out_dir / f"{src.stem}_compressed{src.suffix}")
        is_png = src.suffix.lower() in PNG_SUFFIXES
        note = ""

        try:
            if target_kb > 0:
                target_bytes = target_kb * 1024
                if is_png:
                    found = _search_colors(
                        magick, pngquant, oxipng, src, dst,
                        target_bytes=target_bytes, quality=quality,
                        max_side=max_side, strip=strip_exif, token=token,
                    )
                    note = f"颜色数 {found[0]}" if found else "无法压到目标体积"
                else:
                    found = _search_quality(
                        magick, src, dst,
                        target_bytes=target_bytes, subsampling=subsampling,
                        max_side=max_side, strip=strip_exif, token=token,
                    )
                    note = f"质量 {found[0]}" if found else "无法压到目标体积"

                if not found:
                    outcomes.append(FileOutcome(src, None, before, before, note))
                    progress(index * 100 // total, f"{src.name} {note}")
                    continue
            elif is_png:
                note = _compress_png(
                    magick, pngquant, oxipng, src, dst,
                    colors=png_colors, quality=quality, max_side=max_side,
                    strip=strip_exif, skip_if_larger=skip_if_larger, token=token,
                )
            else:
                _magick_convert(
                    magick, src, dst,
                    quality=quality, subsampling=subsampling,
                    max_side=max_side, strip=strip_exif, token=token,
                )

            after = dst.stat().st_size if dst.exists() else before

            # 压缩后反而变大：按设置保留原图
            if skip_if_larger and after >= before:
                dst.unlink(missing_ok=True)
                outcomes.append(
                    FileOutcome(src, None, before, before, "压缩后未变小，已保留原图")
                )
                progress(index * 100 // total, f"{src.name} 未变小，跳过")
                continue

            outcomes.append(FileOutcome(src, dst, before, after, note))
            progress(
                index * 100 // total,
                f"{src.name}  {human_size(before)} → {human_size(after)}"
                f"（省 {outcomes[-1].ratio:.1f}%）",
            )
        except InterruptedError:
            break
        except Exception as exc:
            log.exception("压缩 %s 失败", src)
            dst.unlink(missing_ok=True)
            outcomes.append(FileOutcome(src, None, before, before, f"失败：{exc}"))
            progress(index * 100 // total, f"{src.name} 失败")

    log.info(
        "压缩完成：%d/%d 个文件产出输出",
        sum(1 for o in outcomes if o.output),
        len(outcomes),
    )
    return [o.output for o in outcomes if o.output is not None]


def compress_one(
    src: Path,
    dst: Path,
    *,
    quality: int = 80,
    subsampling: str = "4:2:0",
    png_colors: int = 256,
    max_side: int = 0,
    strip_exif: bool = True,
) -> tuple[int, str]:
    """压缩单个文件到指定路径，返回 (字节数, 使用的方案)。

    供界面做体积预览用，不做跳过判断。
    """
    magick, pngquant, oxipng = _tools()
    is_png = src.suffix.lower() in PNG_SUFFIXES
    if is_png:
        strategy = _compress_png(
            magick, pngquant, oxipng, src, dst,
            colors=png_colors, quality=quality, max_side=max_side,
            strip=strip_exif, skip_if_larger=False,
            token=CancelToken(),
        )
    else:
        _magick_convert(
            magick, src, dst,
            quality=quality, subsampling=subsampling,
            max_side=max_side, strip=strip_exif, token=CancelToken(),
        )
        strategy = "ImageMagick"
    return (dst.stat().st_size if dst.exists() else 0), strategy
