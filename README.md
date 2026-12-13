# 蓝莓DocBox

一个把图片、PDF、视频常用处理操作收敛到同一个界面的 Windows 桌面工具箱。文件只在本机处理，不上传云端。

[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64-blue.svg)](README.md)

当前版本：v0.1.0

## 界面速览

左侧选功能，中间/右侧改参数，底部固定「开始处理」和进度区；支持浅色 / 深色主题。

![图片压缩：左侧导入，右侧参数](docs/screenshots/01-compress.png)

![PDF 旋转：上下布局](docs/screenshots/02-pdf-rotate.png)

![图片水印](docs/screenshots/03-watermark.png)

## 功能一览

共 16 个功能，按类别分组。带外部工具依赖的功能会在工具缺失时给出明确的安装指引。

### 图片处理（7）

| 功能 | 说明 |
| --- | --- |
| 图片压缩 | JPEG / WebP 调质量与色度子采样；PNG 先 pngquant 量化再 oxipng 无损重压。支持预设档位、限制边长、按目标体积二分查找质量，滑块可实时预览压缩后体积。 |
| 图片格式转换 | JPEG / PNG / WebP / BMP / TIFF / GIF / AVIF 互转；透明图转不支持透明的格式时自动铺底色，动图转静态格式只取第一帧。 |
| 图片分割 | 宫格均分（按行列）或固定尺寸切块（适合长图），每个源文件的切块放独立子目录。 |
| 图片拼图合并 | 网格 / 横向 / 纵向三种模式；顺序由左侧文件列表决定，可上移下移。 |
| 清除 EXIF 信息 | 去掉 EXIF、GPS 定位、拍摄设备型号等元数据，发图前避免泄露拍摄地点和时间。 |
| 图片转 PDF | 每张图一页；可选原图尺寸或 A4 / Letter / A3 固定纸张，支持页边距与缩放方式。 |
| 图片加水印 | 文字或图片水印，九宫格定位；中文自动选用系统字体，缺字体时直接报错而不是静默产出无水印图。 |

### PDF 处理（7）

| 功能 | 说明 |
| --- | --- |
| PDF 合并 | 按文件列表顺序合并多个 PDF。 |
| PDF 加页码 | 支持「第 N 页」「N / 总页数」等格式，可设起始页、跳过封面；中文字形用 PyMuPDF 内置字体。 |
| PDF 删除页面 | 填「要删掉的页」；处理前后校验页数，删空时跳过而不产出空文件。 |
| PDF 页面排序 | 按输入的页码顺序重建页面，支持倒序和重复页（重复即复制）。 |
| PDF 旋转 | 旋转选中页或全部页，无损操作。 |
| PDF 拆分 | 每 N 页一份 / 按书签 / 在指定页前断开，结果按源文件分目录。 |
| PDF 转图片 | PyMuPDF 渲染页面，DPI 可调（72 屏幕 / 150 阅读 / 300 印刷）。 |

### 视频处理（1）

| 功能 | 说明 |
| --- | --- |
| 视频压缩 | 调用 ffmpeg 重编码，CRF 控制画质，可设分辨率、编码器、音频处理；输出更大时可自动保留原文件。**需要本机自行安装 ffmpeg / ffprobe。** |

### 系统自检（1）

| 功能 | 说明 |
| --- | --- |
| 框架自检任务 | 不依赖外部工具，模拟多步任务，用来验证拖拽导入 → 队列 → 进度 → 取消这条链路。 |

## 下载与运行

### 方式 A：安装包 / 便携版（推荐）

到 [Releases](https://github.com/ACDVL01/-DocBox/releases) 下载：

- `LanmeiDocBox-Setup-v0.1.0.exe` —— 安装到 Program Files，带开始菜单与桌面快捷方式，可正常卸载。
- `LanmeiDocBox-Portable-v0.1.0.zip` —— 便携版，解压后双击 `蓝莓DocBox.exe` 即可。

安装包里已带 ImageMagick、pdfcpu、pngquant、oxipng；**没有带 ffmpeg**。

### 方式 B：从源码运行

需要 Windows + Python 3.10 以上（开发验证为 Python 3.13）：

```bat
git clone https://github.com/ACDVL01/-DocBox.git
cd "./-DocBox"
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

开发 / 打包时改用 `requirements-dev.txt`（额外包含 pytest 与 PyInstaller）。

源码运行时需要自己准备外部工具，见下一节和 [docs/EXTERNAL_TOOLS.md](docs/EXTERNAL_TOOLS.md)。

## 外部工具

程序按「程序目录 `bin/` → 系统 PATH」的顺序查找 exe。仓库不收录这些二进制文件（体积大且各有许可证），只保留 `bin/_把外部工具放这里.txt` 说明文件。

| 工具 | 支持的功能 | 源码仓库 | 安装包 | 获取方式 |
| --- | --- | --- | --- | --- |
| ImageMagick (`magick.exe`) | 图片压缩 / 转换 / 分割 / 拼图 / EXIF / 水印 | 需自备 | 已包含 | [官网](https://imagemagick.org/script/download.php)，选 `portable-Q16-x64`，把文件**平铺**到 `bin/` |
| pdfcpu (`pdfcpu.exe`) | PDF 合并 / 拆分 / 删页 / 排序 / 旋转 / 图片转 PDF | 需自备 | 已包含 | [Releases](https://github.com/pdfcpu/pdfcpu/releases)，取 Windows 版 exe |
| pngquant (`pngquant.exe`) | PNG 量化压缩 | 需自备 | 已包含 | [官网](https://pngquant.org/) |
| oxipng (`oxipng.exe`) | PNG 无损重压 | 需自备 | 已包含 | [GitHub](https://github.com/shssoichiro/oxipng) |
| ffmpeg / ffprobe | 视频压缩 | 需自备 | **未包含** | [ffmpeg.org](https://ffmpeg.org/download.html) 或 [gyan.dev 构建](https://www.gyan.dev/ffmpeg/builds/)，加入 PATH 或放进 `bin/` |

> Windows 家庭版 / 专业版都不自带 ffmpeg。视频压缩首次使用时若检测不到，界面会提示安装位置，不会自动下载任何东西。

## 自检

打包后的程序是窗口模式，没有控制台；出问题时用自检报告定位：

```bat
蓝莓DocBox.exe --selftest
```

会在程序目录生成 `selftest.txt`，包含 Python 版本、路径、已加载功能数、外部工具就绪情况和一次真实 PDF 渲染往返测试。

源码模式同样支持：

```bat
.venv\Scripts\python.exe main.py --selftest
```

刚 clone 的源码目录没有外部工具，报告里出现「外部工具缺失」属正常；把工具放进 `bin/` 后再跑即可。

## 从源码打包

完整命令、裁剪规则和常见问题见 [docs/BUILD.md](docs/BUILD.md)。简要流程：

```bat
.venv\Scripts\python.exe -m PyInstaller build/toolbox.spec --clean --noconfirm
.venv\Scripts\python.exe build\trim.py
"C:\Program Files\Inno Setup 7\ISCC.exe" build\installer.iss
```

三步依次产出便携版 → 裁剪瘦身 → 安装包。

## 测试

```bat
.venv\Scripts\python.exe -m pytest -q
```

干净检出即可通过 `191 passed`。依赖 ffmpeg 的视频往返用例在检测不到 ffmpeg 时会自动跳过；其余用例以参数校验与命令拼装的单元测试为主，不需要外部工具。

## 项目结构

```text
BlueberryDocBox/
├── main.py                 程序入口与 --selftest
├── requirements.txt        运行 / 测试依赖
├── app/
│   ├── core/               注册表、路径、取消令牌、任务队列、外部工具适配器
│   ├── plugins/            按 图片 / PDF / 视频 / 自检 分组的功能模块
│   │   └── <功能>/plugin.py  参数声明   core.py  纯算法   ui.py  可选自定义面板
│   └── ui/                 主窗口、侧边栏、工作区、主题、通用控件
├── resources/icons/        应用图标与勾选图标
├── bin/                    外部工具目录（仓库只留说明）
├── build/                  PyInstaller 配置、裁剪脚本、Inno Setup 脚本
├── tests/                  单元与真实往返测试
├── docs/                   构建说明、外部工具说明、截图
├── CHANGELOG.md
├── NOTICE.md
└── LICENSE
```

新增功能只需在 `app/plugins/` 下建目录，用 `@register` 注册 `plugin.py`，核心算法放在不 import PySide6 的 `core.py` 里；界面会自动生成表单。

## 许可证

本项目采用 [AGPL-3.0](LICENSE)。第三方组件与外部工具的许可证见 [NOTICE.md](NOTICE.md)。
