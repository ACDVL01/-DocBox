# 外部工具说明

蓝莓DocBox 的图片 / PDF / 视频功能主要调用成熟的命令行工具。这样做的好处是算法稳定、单文件 exe 便于更新；代价是需要正确放置这些 exe。

## 查找顺序

程序按以下顺序找工具：

1. 程序目录下的 `bin/`（源码运行时是项目根目录的 `bin/`；打包后是 exe 同级的 `bin/`，若没有则查 `_internal/bin/`）。
2. 系统 PATH。

`bin/` 优先，方便用户自己替换或升级工具而不用改系统环境变量。

菜单「工具 → 外部工具状态」可以看到每个工具是否就绪、实际路径和探测到的版本。

## 工具清单

| exe 名称 | 用途 | 许可证 | 下载 |
| --- | --- | --- | --- |
| `magick.exe` | 图片压缩 / 格式转换 / 分割 / 拼图 / EXIF / 水印 | ImageMagick License | [ImageMagick 官网](https://imagemagick.org/script/download.php)，选 `portable-Q16-x64` |
| `pdfcpu.exe` | PDF 合并 / 拆分 / 删页 / 排序 / 旋转 / 图片转 PDF | Apache-2.0 | [pdfcpu Releases](https://github.com/pdfcpu/pdfcpu/releases) |
| `pngquant.exe` | PNG 量化压缩 | GPL-3.0（以上游为准） | [pngquant](https://pngquant.org/) |
| `oxipng.exe` | PNG 无损重压 | MIT | [oxipng](https://github.com/shssoichiro/oxipng) |
| `ffmpeg.exe` / `ffprobe.exe` | 视频压缩 | LGPL / GPL（取决于构建） | [ffmpeg.org](https://ffmpeg.org/download.html) 或 [gyan.dev 构建](https://www.gyan.dev/ffmpeg/builds/) |

## 放置方法

以 ImageMagick 为例：下载 `ImageMagick-7.x.x-portable-Q16-x64.zip`，解压后把压缩包里的文件**平铺**到 `bin/`，确保：

```text
bin/magick.exe        ← 直接位于 bin 根目录，不是 bin/ImageMagick-7.x.x/magick.exe
bin/*.xml
bin/sRGB.icc
```

pdfcpu、pngquant、oxipng 都是单文件 exe，直接丢进 `bin/` 即可。

ffmpeg 有两个 exe，`ffmpeg.exe` 用于压缩，`ffprobe.exe` 用于读取视频时长换算进度，两个都需要。可以放进 `bin/`，也可以加入系统 PATH。

> 源码仓库的 `.gitignore` 会忽略 `bin/` 下的所有二进制文件，正常的 `git commit` 不会把它们传上去。

## 安装包与源码的区别

- **安装包**：已包含 ImageMagick、pdfcpu、pngquant、oxipng，开箱即用；**不含 ffmpeg / ffprobe**。
- **便携版**：与安装包内容相同。
- **源码运行**：四种图片 / PDF 工具都要自己放；ffmpeg 只在用视频压缩时需要。

Windows 家庭版和专业版都不自带 ffmpeg。视频压缩检测不到时会提示你把 exe 放到哪里，程序不会联网下载任何东西。
