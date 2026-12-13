"""视频压缩。

参数不少（编码器 / CRF / 预设 / 分辨率 / 音频），所以用左右两栏布局。
"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.video.compress import core

SUPPORTED_INPUT = core.SUPPORTED_INPUT

CODEC_CHOICES = (
    "H.264（兼容性最好）",
    "H.265（体积更小）",
)
RESOLUTION_CHOICES = (
    "保持原始",
    "1080p",
    "720p",
    "480p",
)
AUDIO_CHOICES = ("保持原样", "重新压缩", "移除音轨")


@register(
    id="video.compress",
    label="视频压缩",
    category="视频处理",
    summary=(
        "调用 ffmpeg 重编码视频，用 CRF 控制画质。"
        "CRF 数值越小画质越好、体积越大，23 是通用平衡点。"
        "需要本机装有 ffmpeg 和 ffprobe（Windows 不自带）。"
    ),
    params=(
        Param(
            "codec",
            "choice",
            "编码器",
            default="H.264（兼容性最好）",
            choices=CODEC_CHOICES,
            hint="H.265 体积更小，但老手机/老电视可能放不了",
        ),
        Param(
            "crf",
            "int",
            "画质（CRF）",
            default=23,
            minimum=1,
            maximum=51,
            hint="越小画质越好、体积越大。18 接近无损，23 通用，28 以上明显有损",
        ),
        Param(
            "preset",
            "choice",
            "编码预设",
            default="medium",
            choices=(
                "ultrafast",
                "superfast",
                "veryfast",
                "faster",
                "fast",
                "medium",
                "slow",
                "slower",
                "veryslow",
            ),
            hint="越靠后编码越慢、同画质下体积越小。medium 是默认值",
        ),
        Param(
            "resolution",
            "choice",
            "分辨率",
            default="保持原始",
            choices=RESOLUTION_CHOICES,
            hint="限制长边。小视频不会被放大",
        ),
        Param(
            "audio",
            "choice",
            "音轨",
            default="重新压缩",
            choices=AUDIO_CHOICES,
            hint="「保持原样」不重编码音频，速度最快但体积省不了多少",
        ),
        Param(
            "strip_metadata",
            "bool",
            "清除元数据",
            default=True,
            hint="去掉拍摄设备、时间等信息，能省一点体积",
        ),
        Param(
            "skip_if_larger",
            "bool",
            "压缩后未变小则保留原视频",
            default=True,
            hint="已经压得很狠的素材再压可能反而变大，这时不输出文件",
        ),
    ),
    accept_ext=SUPPORTED_INPUT,
    min_files=1,
    layout="columns",
)
def compress_video(files, out_dir, *, progress, token, **params):
    return core.run(files, out_dir, progress=progress, token=token, **params)
