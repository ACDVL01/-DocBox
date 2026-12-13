"""配置持久化。

用 INI 文件而不是注册表：便携版 exe 拷到别的机器/别的路径，配置跟着走，
不会在用户注册表里留垃圾。
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSettings

from app.core.paths import app_root, output_dir


class Settings:
    def __init__(self) -> None:
        ini = app_root() / "toolbox.ini"
        self._s = QSettings(str(ini), QSettings.Format.IniFormat)

    def get(self, key: str, default: Any = None) -> Any:
        return self._s.value(key, default)

    def set(self, key: str, value: Any) -> None:
        self._s.setValue(key, value)

    def sync(self) -> None:
        self._s.sync()

    # ---- 常用键 ----
    def output_folder(self) -> str:
        saved = self.get("output_dir", "")
        return str(saved) if saved else str(output_dir())

    def set_output_folder(self, path: str) -> None:
        self.set("output_dir", path)
        self.sync()

    def window_geometry(self):
        """窗口几何数据。必须原样存取 QByteArray，
        转成 bytes 会被 INI 当普通字符串处理从而损坏二进制内容。"""
        return self._s.value("window/geometry", None)

    def set_window_geometry(self, data) -> None:
        self._s.setValue("window/geometry", data)
