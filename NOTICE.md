# 第三方组件与许可说明

蓝莓DocBox 本体采用 [AGPL-3.0](LICENSE)。以下组件由各自作者维护，版权归原权利人所有。

## Python 依赖

| 组件 | 许可能力 | 用途 |
| --- | --- | --- |
| [PySide6-Essentials](https://doc.qt.io/qtforpython/) | LGPLv3 / GPLv3 / 商业许可 | GUI 框架 |
| [Pillow](https://python-pillow.org/) | HPND | 图片尺寸读取、WebP 保存等 |
| [PyMuPDF](https://pymupdf.readthedocs.io/) | AGPL-3.0 / Artifex 商业许可 | PDF 渲染、写 PDF、页码叠加 |

本项目选择 AGPL-3.0，与 PyMuPDF 的开源许可保持一致。若要以其他条款分发，需要自行取得 PyMuPDF 的商业授权。

## 外部命令行工具

源码仓库不收录这些可执行文件；安装包内包含前四个。`ffmpeg` / `ffprobe` 始终需要用户自行准备。

| 工具 | 许可证 | 说明 |
| --- | --- | --- |
| [ImageMagick](https://imagemagick.org/license/) | ImageMagick License | 图片处理主力工具 |
| [pdfcpu](https://github.com/pdfcpu/pdfcpu) | Apache-2.0 | PDF 页面操作 |
| [pngquant](https://pngquant.org/) | GPL-3.0（以上游声明为准） | PNG 量化压缩 |
| [oxipng](https://github.com/shssoichiro/oxipng) | MIT | PNG 无损重压 |
| [ffmpeg](https://ffmpeg.org/legal.html) | LGPL / GPL（取决于构建选项） | 视频压缩，用户自备 |

各工具随附的许可证文本可在其官网或发布包中查看。打包时 `build/trim.py` 只清理文档文件，不改动 ImageMagick 运行所需的 XML 配置和 ICC 配置文件。

## 图标

`resources/icons/blueberry.svg` 由项目作者提供，作为应用与安装包图标；`check.svg` 为界面复选框对勾图标。
