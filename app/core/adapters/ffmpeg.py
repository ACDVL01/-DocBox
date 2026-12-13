"""ffmpeg / ffprobe 适配器。

ffmpeg 是视频处理的事实标准，Windows 不自带，需要用户自行安装。

为什么拆成两个适配器：
    ffmpeg 负责转码，ffprobe 负责读元数据（总时长）。
    没有总时长就无法把「已处理时长」换算成进度百分比 —— 视频压缩动辄几分钟，
    没有进度条等于卡死。

探测顺序继承基类：先找 bin/，再退回系统 PATH。所以用户把 exe 放进 bin/ 即可覆盖系统版本。

下载（Windows 不自带，FFmpeg 官方也不提供安装包）：
    https://www.gyan.dev/ffmpeg/builds/
    选 release essentials（7z 约 35 MB，含 libx264 / libx265 / libvpx）。
    解压后把 bin/ 里的 ffmpeg.exe 和 ffprobe.exe 放到本程序 bin/ 目录。

注意 ffmpeg 用单横杠参数（-version），不是 --version。
"""
from __future__ import annotations

import re
from pathlib import Path

from app.core.adapters.base import ToolAdapter, ToolResult

# x264 的 preset，决定「编码速度 vs 体积」。从上到下越来越慢、越来越小。
PRESETS = (
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "slower",
    "veryslow",
)

# 编码器。libx264 兼容性最好；libx265 体积更小但老设备可能放不了。
CODECS = {
    "H.264（兼容性最好）": "libx264",
    "H.265（体积更小）": "libx265",
}

# CRF 质量档。数值越小画质越好、体积越大。23 是 x264 的默认值。
CRF_MIN, CRF_MAX, CRF_DEFAULT = 1, 51, 23

# 限制长边时的可选值。0 = 不限制。
RESOLUTIONS = {
    "保持原始": 0,
    "1080p": 1920,
    "720p": 1280,
    "480p": 854,
}

AUDIO_MODES = ("保持原样", "重新压缩", "移除音轨")

# ffmpeg -progress pipe:1 输出的 out_time_us=<微秒>
_OUT_TIME_RE = re.compile(r"^out_time_us=(\d+)")


def scale_filter(max_side: int) -> str | None:
    """生成限制长边的缩放滤镜，0 表示不缩放。

    两个细节：
      1. 用 min(上限, 原值) 而不是直接设成上限 —— 否则小视频会被放大，白白掉画质还变慢。
      2. 另一边写 -2 而不是 -1 —— libx264 要求宽高都是偶数，-1 可能算出奇数导致报错。
    横竖屏都要处理，所以用 if(gt(iw,ih),...) 判断长边在哪一边。
    表达式里的逗号用单引号包住，否则会被 ffmpeg 当成滤镜分隔符。
    """
    if max_side <= 0:
        return None
    long_side = f"min({max_side},iw)"
    long_side_h = f"min({max_side},ih)"
    return (
        f"scale='if(gt(iw,ih),{long_side},-2)':"
        f"'if(gt(iw,ih),-2,{long_side_h})'"
    )


class FFprobeAdapter(ToolAdapter):
    """读视频元数据。"""

    name = "ffprobe"
    exe_names = ("ffprobe.exe", "ffprobe")
    version_args = ("-version",)
    install_hint = (
        "下载地址 https://www.gyan.dev/ffmpeg/builds/\n"
        "选 release essentials，解压后把 bin/ffprobe.exe 放到本程序 bin/ 目录"
    )

    def duration(self, src: Path, token=None) -> float:
        """返回视频总时长（秒）。读不到返回 0。

        读不到不抛异常：没有时长只是没法显示进度，不该让整个任务失败。
        """
        try:
            result = self.run(
                [
                    "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=nw=1:nk=1",
                    str(src),
                ],
                token=token,
                timeout=30,
            )
        except Exception:
            return 0.0
        if not result.ok:
            return 0.0
        text = result.output.strip().splitlines()
        if not text:
            return 0.0
        try:
            value = float(text[0].strip())
        except ValueError:
            return 0.0
        # 某些容器会返回 N/A 或负数
        return value if value > 0 else 0.0


class FFmpegAdapter(ToolAdapter):
    """视频转码压缩。"""

    name = "ffmpeg"
    exe_names = ("ffmpeg.exe", "ffmpeg")
    version_args = ("-version",)
    install_hint = (
        "下载地址 https://www.gyan.dev/ffmpeg/builds/\n"
        "选 release essentials，解压后把 bin/ffmpeg.exe 放到本程序 bin/ 目录"
    )

    def compress_args(
        self,
        src: Path,
        dst: Path,
        *,
        codec: str = "libx264",
        crf: int = CRF_DEFAULT,
        preset: str = "medium",
        max_side: int = 0,
        audio: str = "重新压缩",
        strip_metadata: bool = True,
    ) -> list[str]:
        """拼装压缩命令。

        关键参数：
          -nostdin           stdin 已重定向到 DEVNULL，不加会报交互错误
          -hide_banner       少打一堆版本信息，日志更干净
          -progress pipe:1   输出机器可读的进度（out_time_us=），比解析 stderr 稳得多
          -nostats           关掉 stderr 的人肉进度条，避免和上面的重复
          -movflags +faststart  MP4 的 moov 前置，网页/播放器能边下边播
        """
        args: list[str] = [
            "-hide_banner",
            "-nostdin",
            "-y",
            "-progress", "pipe:1",
            "-nostats",
            "-i", str(src),
        ]

        args += ["-c:v", codec, "-crf", str(crf), "-preset", preset]

        vf = scale_filter(max_side)
        if vf:
            args += ["-vf", vf]

        if audio == "移除音轨":
            args += ["-an"]
        elif audio == "重新压缩":
            args += ["-c:a", "aac", "-b:a", "128k"]
        else:  # 保持原样
            args += ["-c:a", "copy"]

        if strip_metadata:
            args += ["-map_metadata", "-1"]

        # 输出路径放最后。-y 已在前面，这里只是防止文件名以 - 开头被当选项
        args += ["-movflags", "+faststart", str(dst)]
        return args

    def compress(
        self,
        src: Path,
        dst: Path,
        *,
        total: float = 0.0,
        on_progress=None,
        token=None,
        **options,
    ) -> ToolResult:
        """压缩单个视频。

        total 是总时长（秒），用来把已处理时长换算成百分比。
        传 0 则只上报已处理秒数，调用方自己决定怎么显示。

        on_progress(percent, seconds) —— percent 为 -1 表示算不出百分比。
        """
        args = self.compress_args(src, dst, **options)

        def handle_line(line: str) -> None:
            if on_progress is None:
                return
            match = _OUT_TIME_RE.match(line.strip())
            if match is None:
                return
            seconds = int(match.group(1)) / 1_000_000
            if total > 0:
                percent = max(0, min(100, int(seconds / total * 100)))
            else:
                percent = -1
            on_progress(percent, seconds)

        result = self.run(args, token=token, on_line=handle_line)
        if not result.ok:
            raise RuntimeError(
                f"{self.name} 执行失败（退出码 {result.returncode}）\n{result.tail()}"
            )
        return result
