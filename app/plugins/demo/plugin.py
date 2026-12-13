"""演示任务：验证框架链路。

这是唯一一个不需要任何外部工具的功能，用来在没装 ImageMagick / pdfcpu
的机器上确认框架本身是好的。
"""
from __future__ import annotations

from app.core.registry import Param, register
from app.plugins.demo import core


@register(
    id="demo.fake_task",
    label="框架自检任务",
    category="系统自检",
    summary=(
        "不调用任何外部工具，模拟多步处理。"
        "用来验证 拖拽导入 → 任务队列 → 进度上报 → 取消 这条链路是否正常。"
        "拖几个文件进来点开始，进度条应该在动；点取消应该能立即停下。"
    ),
    params=(
        Param(
            "steps",
            "int",
            "每个文件的处理步数",
            default=10,
            minimum=1,
            maximum=200,
            hint="步数越多越容易观察进度和取消",
        ),
        Param(
            "delay_ms",
            "int",
            "每步耗时",
            default=120,
            minimum=0,
            maximum=2000,
            suffix=" ms",
            hint="调大可以从容地点取消按钮",
        ),
    ),
    accept_ext=("*",),
    min_files=1,
)
def demo_task(files, out_dir, *, progress, token, steps, delay_ms):
    return core.run(
        files,
        out_dir,
        progress=progress,
        token=token,
        steps=steps,
        delay_ms=delay_ms,
    )
