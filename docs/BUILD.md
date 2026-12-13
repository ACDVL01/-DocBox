# 从源码构建 Windows 发行包

构建链路固定为三步，顺序不能换：

```text
源码 → PyInstaller（便携版） → trim.py（瘦身） → ISCC（安装包）
```

## 前置条件

- Windows 10/11 x64。
- Python 3.10 以上，开发验证版本为 3.13。
- 依赖：

  ```bat
  py -3 -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
  ```

- Inno Setup 7（需要中文语言包 `ChineseSimplified.isl`）。脚本默认用：

  ```text
  C:\Program Files\Inno Setup 7\ISCC.exe
  ```

  如果装在别处，把命令里的路径换掉即可。

- **先把外部工具放进 `bin/` 再打包**。PyInstaller 会把 `bin/` 整个目录收进包里，打包后再放工具不会进入安装包。

## 第一步：生成便携版

```bat
.venv\Scripts\python.exe -m PyInstaller build/toolbox.spec --clean --noconfirm
```

产物：`dist\蓝莓DocBox\蓝莓DocBox.exe`。

`toolbox.spec` 的几个关键点：

- 用 onedir 而非 onefile：启动快，杀软误报概率低。
- `bin/` 和 `resources/` 通过 `datas` 收集，冻结后位于 `_internal/`。
- 插件是动态扫描的，必须用 `collect_submodules("app.plugins")` 收全，否则冻结后注册表为空。
- `pymupdf` / `fitz` / `PIL.*` 是函数内延迟导入，静态分析扫不到，已显式加入 `hiddenimports`。
- 图标必须是 `.ico`；仓库中的 `resources/icons/blueberry.ico` 由 SVG 渲染生成。

## 第二步：裁剪瘦身

```bat
.venv\Scripts\python.exe build\trim.py
```

实际效果：从打包目录中删掉约 56 MB 无用文件，便携版约 **191.9 MB**；配合 lzma2/max 压缩，安装包从约 114.2 MB 降到 **58.4 MB**。

删除项与依据：

| 项目 | 原因 |
| --- | --- |
| `_internal/pymupdf/layout` | 49 MB 的 ONNX 版面分析模型；项目只做 PDF 渲染和写入，未引用 `pymupdf.layout`。 |
| `_internal/pymupdf/mupdf-devel` | 6.7 MB 的开发用静态库与头文件，运行时不需要。 |
| 多数 `qt_*.qm` / `qtbase_*.qm` 等 | Qt 自带 99 个语言包共约 7 MB，只保留中英文。 |
| `bin/*.md` / `*.txt` / `*.bat` / `COPYRIGHT` | 外部工具自带文档；不动 XML 配置和 ICC 文件。 |

保留清单：

- `qt_en.qm`、`qtbase_en.qm`、`qt_zh_CN.qm`、`qtbase_zh_CN.qm` —— 英文是其他语言的 fallback。
- `opengl32sw.dll` —— 无 GPU 的虚拟机 / 远程桌面需要软件 OpenGL 后备。
- `PIL/_avif*.pyd` —— 图片转 PDF 要读取 AVIF 尺寸。

注意：`PyMuPDF` 对 layout 的依赖是延迟导入的，静态检查不足以证明裁剪安全。`main.py --selftest` 里有一次真实的 PDF 创建 + 中文渲染往返测试，裁剪后必须跑一次。

## 第三步：编译安装包

```bat
"C:\Program Files\Inno Setup 7\ISCC.exe" build\installer.iss
```

产物：`dist\蓝莓DocBox安装包_v0.1.0.exe`。

`installer.iss` 已配置：

- `PrivilegesRequired=admin`，只写 `{autopf}` 与 `{autodesktop}`，不写 per-user 区域，避免 Inno Setup 警告。
- `Compression=lzma2/max` + `SolidCompression=yes`。
- 显式 `VersionInfo*` 字段，避免 Windows 属性里出现末尾多一个 `X` 的现象。
- 安装前用 `taskkill` 结束正在运行的程序；卸载时清理 `logs/`、`output/`、`toolbox.ini`。

## 验证

```bat
dist\蓝莓DocBox\蓝莓DocBox.exe --selftest
type dist\蓝莓DocBox\selftest.txt
```

关注三行：

```text
已加载功能    : 16 个
PDF 往返测试  : 通过
结论          : 通过
```

若「外部工具缺失」，把对应 exe 放进 `dist\蓝莓DocBox\`（与 exe 同级）后重跑。`ffmpeg` / `ffprobe` 未随包分发，只影响视频压缩。

## 常见问题

| 现象 | 原因与处理 |
| --- | --- |
| 冻结后一个功能都没有 | 插件未被收集。检查 `collect_submodules("app.plugins")` 与 `hiddenimports`。 |
| 窗口图标是默认 Qt 图标 | `resources/icons/blueberry.ico` 不存在或未被 `datas` 收集。 |
| 用到某功能时报 `ModuleNotFoundError` | 该模块在函数内延迟导入，需加入 `hiddenimports`。 |
| 源码运行正常，exe 里主题异常 | 检查 `resources/icons/` 是否随包，Qt 语言包是否被误删。 |
| 杀软误报 | onedir + 未加 UPX 压缩；如仍误报需自行签名。 |
