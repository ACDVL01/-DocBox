"""操作注册表。

设计思路（借鉴 senpais-pdf-workshop 的 "operation is data"）：
    功能模块只管「登记自己是什么 + 实现算法」，
    侧边栏、参数表单、任务执行全部由本表驱动。

新增一个功能 = 在 app/plugins/ 下写一个 plugin.py，用 @register 登记，
再写一个 core.py 实现纯算法。不用改任何界面代码。

铁律：core.py 禁止 import 界面库（PySide6）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Sequence

# 分类显示顺序。写在这里的分类按此顺序排列，未列出的按字母序排在后面。
CATEGORY_ORDER = ("图片处理", "PDF 处理", "视频处理", "系统自检")

_VALID_PARAM_TYPES = {"int", "float", "str", "bool", "choice"}


@dataclass(frozen=True)
class Param:
    """一个可调参数。form_builder 会据此自动生成输入控件。"""

    name: str
    type: str  # int | float | str | bool | choice
    label: str
    default: Any = None
    minimum: float | None = None
    maximum: float | None = None
    choices: Sequence[str] = ()
    suffix: str = ""
    hint: str = ""
    # 条件显示。传入当前所有参数的取值，返回该参数是否可见。
    # 例：lambda v: v["mode"] == "宫格均分"
    # 表达式抛异常时按「可见」处理 —— 参数一旦消失用户就没法改回来，
    # 宁可多显示一个不该显示的，也不能让界面缺东西。
    visible_when: Callable[[dict], bool] | None = None

    def __post_init__(self) -> None:
        if self.type not in _VALID_PARAM_TYPES:
            raise ValueError(
                f"参数 {self.name!r} 的类型 {self.type!r} 不支持，"
                f"可选 {sorted(_VALID_PARAM_TYPES)}"
            )
        if self.type == "choice" and not self.choices:
            raise ValueError(f"参数 {self.name!r} 是 choice 类型，必须声明 choices")


@dataclass(frozen=True)
class Operation:
    """一个已注册的功能。"""

    id: str
    label: str
    category: str
    summary: str
    params: tuple[Param, ...]
    func: Callable
    accept_ext: tuple[str, ...] = ()  # 空元组 = 不限制类型
    min_files: int = 1
    # 自定义面板类。None 表示用 Param 自动生成表单。
    # 需要精细交互的功能（压缩预览、涂黑框选、页面拖拽排序）自己提供面板，
    # 面板必须实现 values() -> dict，可选实现 set_files(paths)。
    panel: type | None = None
    # 工作区布局：
    #   "columns" 左右两栏，文件在左、参数在右 —— 适合参数较多的功能
    #   "stack"   上下排列，文件在上、参数在下 —— 适合参数很少的功能
    # 参数只有 0~2 个时用两栏，右栏会大片留白而左栏文件列表被压窄，
    # 这类功能应该声明成 "stack"。
    layout: str = "columns"

    def accepts(self, suffix: str) -> bool:
        if not self.accept_ext or "*" in self.accept_ext:
            return True
        return suffix.lower() in tuple(e.lower() for e in self.accept_ext)


# 全局注册表：id -> Operation。插件被导入时由 @register 填充。
REGISTRY: dict[str, Operation] = {}


def register(
    *,
    id: str,
    label: str,
    category: str,
    summary: str,
    params: Sequence[Param] = (),
    accept_ext: Sequence[str] = (),
    min_files: int = 1,
    panel: type | None = None,
    layout: str = "columns",
) -> Callable:
    """把一个函数登记为功能模块。

    被装饰的函数必须遵循统一签名：

        def func(files: list[Path], out_dir: Path, *,
                 progress: Callable[[int, str], None],
                 token: CancelToken, **params) -> list[Path]

    返回写出的文件路径列表。progress(百分比, 说明文字) 用于上报进度，
    token.cancelled 为 True 时应尽快中断并返回。

    panel 不为 None 时，界面不再自动生成表单，改用该面板类。
    layout 见 Operation.layout 的说明。
    """

    def decorator(func: Callable) -> Callable:
        if id in REGISTRY:
            raise ValueError(f"操作 id 重复：{id!r}（来自 {func.__module__}）")
        if layout not in ("columns", "stack"):
            raise ValueError(f"操作 {id!r} 的 layout 只能是 columns 或 stack，收到 {layout!r}")
        REGISTRY[id] = Operation(
            id=id,
            label=label,
            category=category,
            summary=summary,
            params=tuple(params),
            func=func,
            accept_ext=tuple(accept_ext),
            min_files=min_files,
            panel=panel,
            layout=layout,
        )
        return func

    return decorator


def get_operation(op_id: str) -> Operation | None:
    return REGISTRY.get(op_id)


def grouped_by_category() -> list[tuple[str, list[Operation]]]:
    """按分类分组，分类顺序遵循 CATEGORY_ORDER。"""
    buckets: dict[str, list[Operation]] = {}
    for op in REGISTRY.values():
        buckets.setdefault(op.category, []).append(op)

    ordered: list[tuple[str, list[Operation]]] = []
    for name in CATEGORY_ORDER:
        if name in buckets:
            ordered.append((name, buckets.pop(name)))
    for name in sorted(buckets):
        ordered.append((name, buckets[name]))
    return ordered
