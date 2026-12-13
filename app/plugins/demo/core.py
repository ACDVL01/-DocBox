"""演示任务的核心算法。

这个模块不调用任何外部工具，专门用来验证
「拖拽导入 → 任务队列 → 进度上报 → 取消」这条链路是否正常。

如果这个任务能正常跑完、进度条会动、取消按钮有效，
说明框架层没问题，之后接入真实工具时出问题就一定在适配层。

铁律：core.py 不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from app.core.paths import unique_path
from app.core.cancel import CancelToken


def run(
    files: list[Path],
    out_dir: Path,
    *,
    progress: Callable[[int, str], None],
    token: CancelToken,
    steps: int = 10,
    delay_ms: int = 120,
) -> list[Path]:
    """对每个文件模拟 steps 步处理，每步之间检查取消令牌。

    返回写出的文件路径列表。被取消时返回已完成的部分。
    """
    if not files:
        return []

    outputs: list[Path] = []
    total = len(files) * steps
    done = 0

    for path in files:
        if token.cancelled:
            break

        for step in range(1, steps + 1):
            if token.cancelled:
                break
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            done += 1
            percent = done * 100 // total
            progress(percent, f"处理 {path.name}　第 {step}/{steps} 步")

        if token.cancelled:
            break

        target = unique_path(out_dir / f"{path.stem}_demo.txt")
        target.write_text(
            f"演示任务输出\n源文件：{path}\n步数：{steps}\n",
            encoding="utf-8",
        )
        outputs.append(target)

    return outputs
