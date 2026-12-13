"""插件加载器。

启动时扫描 app/plugins/ 下所有名为 plugin.py 的模块并导入，
导入动作会触发其中的 @register 装饰器，从而填充注册表。

只导入 plugin.py 而不单独导入 core.py：core.py 由 plugin.py 负责引入，
这样 core.py 里的算法可以被单元测试直接 import 而不产生任何副作用。

PyInstaller 打包时必须用 --collect-submodules 收集本包，
否则冻结后扫描不到任何模块，表现为「一个功能都没有」。
"""
from __future__ import annotations

import importlib
import pkgutil
from types import ModuleType

from app.core.logger import get_logger
from app.core.registry import REGISTRY

log = get_logger("loader")

PLUGIN_PACKAGE = "app.plugins"


def _on_walk_error(name: str) -> None:
    """walk_packages 递归进子包时若导入失败，记录但不中断。"""
    log.warning("扫描插件包 %s 时出错，已跳过", name)


def load_plugins(package: str = PLUGIN_PACKAGE) -> list[str]:
    """导入全部 plugin.py，返回成功加载的模块名列表。"""
    before = set(REGISTRY)
    loaded: list[str] = []

    try:
        root: ModuleType = importlib.import_module(package)
    except ModuleNotFoundError:
        log.error("找不到插件包 %s", package)
        return loaded

    for info in pkgutil.walk_packages(
        root.__path__, prefix=f"{package}.", onerror=_on_walk_error
    ):
        if not info.name.endswith(".plugin"):
            continue
        try:
            importlib.import_module(info.name)
            loaded.append(info.name)
        except Exception:
            # 单个插件坏掉不能拖垮整个程序
            log.exception("加载插件 %s 失败", info.name)

    added = set(REGISTRY) - before
    log.info("加载 %d 个插件模块，新增 %d 个功能：%s", len(loaded), len(added), sorted(added))
    return loaded
