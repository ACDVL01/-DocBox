"""视频压缩的核心算法。

调用 ffmpeg 重编码视频，通过 CRF 控制画质。

铁律：core.py 不 import 任何界面库（PySide6）。

进度上报的难点：
    ffmpeg 只能告诉「已经处理了多少秒」，要换算成百分比必须先知道总时长，
    所以每个文件都先用 ffprobe 读一次时长。读不到就只报秒数（percent 传 -1），
    界面自己决定怎么显示。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from app.core.adapters.ffmpeg import (
    AUDIO_MODES,
    CODECS,
    CRF_DEFAULT,
    CRF_MAX,
    CRF_MIN,
    PRESETS,
    RESOLUTIONS,
    FFmpegAdapter,
    FFprobeAdapter,
)
from app.core.cancel import CancelToken
from app.core.logger import get_logger
from app.core.paths import unique_path

log = get_logger("video.compress")

SUPPORTED_INPUT = (
    ".mp4",
    ".mkv",
    ".mov",
    ".avi",
    ".webm",
    ".flv",
    ".wmv",
    ".m4v",
    ".mpg",
    ".mpeg",
    ".ts",
)


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    codec: str = "H.264（兼容性最好）",
    crf: int = CRF_DEFAULT,
    preset: str = "medium",
    resolution: str = "保持原始",
    audio: str = "重新压缩",
    strip_metadata: bool = True,
    skip_if_larger: bool = True,
) -> list[Path]:
    """批量压缩视频。返回实际写出的文件列表。"""
    if not files:
        return []

    if codec not in CODECS:
        raise ValueError(f"不支持的编码器 {codec!r}，可选 {sorted(CODECS)}")
    if preset not in PRESETS:
        raise ValueError(f"不支持的预设 {preset!r}，可选 {sorted(PRESETS)}")
    if resolution not in RESOLUTIONS:
        raise ValueError(f"不支持的分辨率 {resolution!r}，可选 {sorted(RESOLUTIONS)}")
    if audio not in AUDIO_MODES:
        raise ValueError(f"不支持的音频处理 {audio!r}，可选 {sorted(AUDIO_MODES)}")

    crf = max(CRF_MIN, min(CRF_MAX, int(crf)))

    ffmpeg = FFmpegAdapter()
    ffprobe = FFprobeAdapter()
    # 先确认工具在位。放在循环外，避免处理到第二个文件才发现没装。
    ffmpeg.require()
    ffprobe.require()

    outputs: list[Path] = []
    total_files = len(files)
    # 每个文件占的进度区间
    span = 100 / total_files

    for index, src in enumerate(files, start=1):
        if token.cancelled:
            break

        base = (index - 1) * span
        progress(int(base), f"读取 {src.name} 的时长")

        duration = ffprobe.duration(src, token=token)

        dst = unique_path(out_dir / f"{src.stem}_压缩.mp4")

        def on_progress(percent: int, seconds: float, _base=base, _name=src.name) -> None:
            if percent < 0:
                text = f"{_name} 已处理 {seconds:.0f} 秒"
                value = int(_base + span * 0.5)
            else:
                text = f"{_name} {percent}%"
                value = int(_base + span * percent / 100)
            progress(min(99, value), text)

        try:
            ffmpeg.compress(
                src,
                dst,
                total=duration,
                on_progress=on_progress,
                token=token,
                codec=CODECS[codec],
                crf=crf,
                preset=preset,
                max_side=RESOLUTIONS[resolution],
                audio=audio,
                strip_metadata=strip_metadata,
            )
        except InterruptedError:
            # 取消时 ffmpeg 会留下写了一半的文件，必须删掉
            dst.unlink(missing_ok=True)
            break
        except Exception as exc:
            log.error("压缩 %s 失败：%s", src.name, exc)
            progress(int(index * span), f"{src.name} 压缩失败，已跳过")
            dst.unlink(missing_ok=True)
            continue

        if not dst.exists():
            progress(int(index * span), f"{src.name} 未产出文件，已跳过")
            continue

        src_size = src.stat().st_size
        dst_size = dst.stat().st_size

        if skip_if_larger and dst_size >= src_size:
            # 压缩后反而变大（常见于已经压得很狠的素材），保留原图不输出
            dst.unlink(missing_ok=True)
            progress(
                int(index * span),
                f"{src.name} 压缩后未变小（{dst_size / 1048576:.1f} MB ≥ {src_size / 1048576:.1f} MB），已跳过",
            )
            continue

        ratio = dst_size / src_size * 100 if src_size else 0
        outputs.append(dst)
        progress(
            int(index * span),
            f"完成 {src.name} → {dst.name}（{src_size / 1048576:.1f} MB → {dst_size / 1048576:.1f} MB，{ratio:.0f}%）",
        )

    log.info("视频压缩完成：%d/%d 个文件成功", len(outputs), total_files)
    return outputs
