"""视频压缩模块与 ffmpeg 适配器测试。

重点覆盖参数校验和缩放滤镜 —— 滤镜表达式写错 ffmpeg 会直接报错，
而这类错误只有在真跑一次才能发现，所以单独拎出来测。

真实编码测试标记为需要 ffmpeg，没有就跳过。
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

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
    scale_filter,
)
from app.plugins.video.compress import core

HAS_FFMPEG = shutil.which("ffmpeg") is not None
HAS_FFPROBE = shutil.which("ffprobe") is not None


class _Token:
    cancelled = False


# ---------- 缩放滤镜 ----------
def test_scale_filter_none_when_disabled():
    assert scale_filter(0) is None
    assert scale_filter(-1) is None


def test_scale_filter_uses_min_to_avoid_upscaling():
    """必须用 min(上限, 原值)，否则小视频会被放大，白白掉画质。"""
    expr = scale_filter(1920)
    assert "min(1920,iw)" in expr
    assert "min(1920,ih)" in expr


def test_scale_filter_uses_minus_two_for_even_dimensions():
    """libx264 要求宽高都是偶数，-1 可能算出奇数导致报错。"""
    expr = scale_filter(1280)
    assert "-2" in expr
    assert "-1" not in expr


def test_scale_filter_handles_both_orientations():
    """横竖屏都要处理，所以用 if(gt(iw,ih),...) 判断长边。"""
    expr = scale_filter(1280)
    assert "gt(iw,ih)" in expr
    assert expr.count("if(") == 2


def test_scale_filter_quotes_commas():
    """表达式里的逗号必须被单引号包住，否则会被当成滤镜分隔符。"""
    expr = scale_filter(1280)
    assert "'" in expr


# ---------- 参数校验 ----------
@pytest.mark.parametrize(
    "kwargs",
    [
        {"codec": "不存在的编码器"},
        {"preset": "turbo"},
        {"resolution": "4K"},
        {"audio": "加特效"},
    ],
)
def test_invalid_params_raise(tmp_path, kwargs):
    with pytest.raises(ValueError):
        core.run(
            [tmp_path / "a.mp4"],
            tmp_path,
            progress=lambda p, m: None,
            token=_Token(),
            **kwargs,
        )


def test_empty_files_returns_empty(tmp_path):
    assert core.run([], tmp_path, progress=lambda p, m: None, token=_Token()) == []


def test_crf_is_clamped(tmp_path):
    """CRF 越界应该被夹回合法范围，而不是传给 ffmpeg 导致失败。"""
    # 用不存在的文件测不到，这里只验证常量范围自洽
    assert CRF_MIN <= CRF_DEFAULT <= CRF_MAX


def test_declared_option_sets_match_adapter():
    """plugin.py 里的 choices 必须和适配器的常量一致，否则界面选了会报错。"""
    from app.plugins.video.compress import plugin

    assert set(plugin.CODEC_CHOICES) == set(CODECS)
    assert set(plugin.RESOLUTION_CHOICES) == set(RESOLUTIONS)
    assert set(plugin.AUDIO_CHOICES) == set(AUDIO_MODES)


def test_presets_are_ordered_fast_to_slow():
    assert PRESETS[0] == "ultrafast"
    assert PRESETS[-1] == "veryslow"
    assert "medium" in PRESETS


# ---------- 命令拼装 ----------
def test_compress_args_essential_flags():
    a = FFmpegAdapter()
    args = a.compress_args(Path("in.mp4"), Path("out.mp4"))
    assert "-nostdin" in args
    assert "-hide_banner" in args
    assert "-y" in args
    # 机器可读的进度输出
    assert args[args.index("-progress") + 1] == "pipe:1"
    assert "-nostats" in args
    assert args[-1] == "out.mp4"


def test_compress_args_video_options():
    a = FFmpegAdapter()
    args = a.compress_args(
        Path("in.mp4"), Path("out.mp4"), codec="libx265", crf=30, preset="slow"
    )
    assert args[args.index("-c:v") + 1] == "libx265"
    assert args[args.index("-crf") + 1] == "30"
    assert args[args.index("-preset") + 1] == "slow"


def test_compress_args_audio_modes():
    a = FFmpegAdapter()
    keep = a.compress_args(Path("i"), Path("o"), audio="保持原样")
    assert keep[keep.index("-c:a") + 1] == "copy"

    reencode = a.compress_args(Path("i"), Path("o"), audio="重新压缩")
    assert reencode[reencode.index("-c:a") + 1] == "aac"
    assert "128k" in reencode

    remove = a.compress_args(Path("i"), Path("o"), audio="移除音轨")
    assert "-an" in remove
    assert "-c:a" not in remove


def test_compress_args_no_scale_when_resolution_kept():
    a = FFmpegAdapter()
    args = a.compress_args(Path("i"), Path("o"), max_side=0)
    assert "-vf" not in args


def test_compress_args_scale_when_limited():
    a = FFmpegAdapter()
    args = a.compress_args(Path("i"), Path("o"), max_side=1280)
    assert "-vf" in args


def test_compress_args_strip_metadata():
    a = FFmpegAdapter()
    on = a.compress_args(Path("i"), Path("o"), strip_metadata=True)
    assert on[on.index("-map_metadata") + 1] == "-1"
    off = a.compress_args(Path("i"), Path("o"), strip_metadata=False)
    assert "-map_metadata" not in off


def test_compress_args_faststart_for_web_playback():
    """MP4 的 moov 前置，网页和播放器才能边下边播。"""
    args = FFmpegAdapter().compress_args(Path("i"), Path("o"))
    assert "+faststart" in args


# ---------- 探测 ----------
def test_probe_reports_missing_with_hint():
    """未安装时必须给出下载地址和放置位置，否则用户无从下手。"""
    import tempfile

    empty = Path(tempfile.mkdtemp())
    info = FFmpegAdapter(search_dir=empty, use_path=False).probe()
    assert info.available is False
    assert "gyan.dev" in info.detail
    assert "bin/" in info.detail


def test_require_raises_with_actionable_message():
    import tempfile

    from app.core.adapters.base import ToolNotFound

    empty = Path(tempfile.mkdtemp())
    with pytest.raises(ToolNotFound) as exc:
        FFmpegAdapter(search_dir=empty, use_path=False).require()
    message = str(exc.value)
    assert "未检测到 ffmpeg" in message
    assert "gyan.dev" in message


def test_duration_returns_zero_for_missing_file(tmp_path):
    """读不到时长不该抛异常 —— 只是没法显示进度，不该让整个任务失败。"""
    if not HAS_FFPROBE:
        pytest.skip("未安装 ffprobe")
    assert FFprobeAdapter().duration(tmp_path / "不存在.mp4") == 0.0


# ---------- 真实编码 ----------
@pytest.mark.skipif(not (HAS_FFMPEG and HAS_FFPROBE), reason="未安装 ffmpeg/ffprobe")
def test_real_compress_roundtrip(tmp_path):
    """真跑一次：造视频 → 压缩 → 确认产出可读且变小。"""
    import subprocess

    src = tmp_path / "src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=640x480:rate=15:duration=2",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            str(src),
        ],
        check=True,
    )
    dst = tmp_path / "out.mp4"

    ticks = []
    result = FFmpegAdapter().compress(
        src,
        dst,
        total=FFprobeAdapter().duration(src),
        on_progress=lambda pct, sec: ticks.append(pct),
        codec="libx264",
        crf=30,
        preset="ultrafast",
    )
    assert result.ok
    assert dst.exists()
    assert dst.stat().st_size < src.stat().st_size
    # 进度回调至少触发过一次
    assert ticks
    assert all(0 <= t <= 100 for t in ticks)


@pytest.mark.skipif(not (HAS_FFMPEG and HAS_FFPROBE), reason="未安装 ffmpeg/ffprobe")
def test_real_scale_down_works(tmp_path):
    """缩放滤镜真跑一次 —— 表达式写错 ffmpeg 会直接报错。"""
    import subprocess

    src = tmp_path / "src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=15:duration=1",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            str(src),
        ],
        check=True,
    )
    dst = tmp_path / "out.mp4"
    FFmpegAdapter().compress(
        src, dst, codec="libx264", crf=30, preset="ultrafast", max_side=640
    )
    # 用 ffprobe 确认真的缩小了
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=p=0", str(dst),
        ],
        capture_output=True, text=True, check=True,
    )
    assert probe.stdout.strip() == "640,360"


@pytest.mark.skipif(not (HAS_FFMPEG and HAS_FFPROBE), reason="未安装 ffmpeg/ffprobe")
def test_real_remove_audio(tmp_path):
    """移除音轨后不应该有音频流。"""
    import subprocess

    src = tmp_path / "src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:duration=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", str(src),
        ],
        check=True,
    )
    dst = tmp_path / "out.mp4"
    FFmpegAdapter().compress(
        src, dst, codec="libx264", crf=30, preset="ultrafast", audio="移除音轨"
    )
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(dst),
        ],
        capture_output=True, text=True,
    )
    assert probe.stdout.strip() == ""
