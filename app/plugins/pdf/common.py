"""PDF 模块的公共工具。

转发 app/plugins/common.py 的目录工具，并补充 PDF 专用的页码解析。

铁律：本文件不 import 任何界面库（PySide6）。
"""
from __future__ import annotations

from app.plugins.common import collect_new, fresh_subdir, snapshot

__all__ = [
    "collect_new",
    "fresh_subdir",
    "parse_page_range",
    "snapshot",
]


def parse_page_range(text: str, page_count: int, *, allow_empty: bool = True) -> list[int]:
    """把用户写的页码表达式解析成 0 起始的页索引列表。

    界面和文档里一律用 1 起始（符合直觉），PyMuPDF 内部是 0 起始，
    转换只在这一处发生，避免每个模块各写一遍出错。

    支持的写法（逗号分隔，可混用）：
        3        第 3 页
        1-5      第 1 到 5 页
        7-       第 7 页到末页
        -3       首页到第 3 页
        even     所有偶数页
        odd      所有奇数页
    留空表示全部页（allow_empty=True 时）。

    超出范围的页码会报错而不是静默丢弃——用户写错时应当知道。
    """
    cleaned = "".join(text.split())
    if not cleaned:
        if allow_empty:
            return list(range(page_count))
        raise ValueError("页码不能为空")

    if page_count < 1:
        raise ValueError("文档没有页面")

    pages: list[int] = []
    for token in cleaned.split(","):
        if not token:
            raise ValueError(f"页码表达式里有空项：{text!r}")

        lowered = token.lower()
        if lowered == "even":
            pages.extend(i for i in range(page_count) if (i + 1) % 2 == 0)
            continue
        if lowered == "odd":
            pages.extend(i for i in range(page_count) if (i + 1) % 2 == 1)
            continue

        if "-" in token:
            head, _, tail = token.partition("-")
            start = int(head) if head else 1
            end = int(tail) if tail else page_count
        else:
            start = end = int(token)

        if start < 1 or end > page_count:
            raise ValueError(
                f"页码 {token!r} 超出范围，文档共 {page_count} 页（有效范围 1~{page_count}）"
            )
        if start > end:
            raise ValueError(f"页码区间 {token!r} 起止颠倒")

        pages.extend(range(start - 1, end))

    # 去重但保持用户书写的先后顺序
    seen: set[int] = set()
    unique: list[int] = []
    for page in pages:
        if page not in seen:
            seen.add(page)
            unique.append(page)
    return unique
