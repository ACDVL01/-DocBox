# 发布到 GitHub 的检查清单

## 1. 确认仓库地址

本次发布的目标仓库为 `https://github.com/ACDVL01/-DocBox`，`README.md` 中的 clone 与 Releases 地址已按此配置。若以后改用其他仓库，记得同步修改这两处。

## 2. 检查仓库内容

```bat
cd BlueberryDocBox
git status --short
```

确认：

- `bin/` 下只有 `_把外部工具放这里.txt`，没有 `*.exe`。
- 没有 `.venv/`、`dist/`、`build/toolbox/`、`logs/`、`output/`。
- `docs/screenshots/` 三张截图能正常显示。
- `LICENSE`、`NOTICE.md`、`CHANGELOG.md` 都在根目录。

`.gitignore` 已经会忽略掉上述临时内容，正常情况下不需要手工删。

## 3. 初始化并提交

```bat
git init -b main
git add .
git commit -m "Initial commit: 蓝莓DocBox v0.1.0"
```

如果 `git init -b` 报参数错误（老版本 Git），改用：

```bat
git init
git checkout -b main
```

## 4. 创建远端仓库并推送

本次已创建远端仓库并绑定为 `origin`：

```bat
git remote add origin https://github.com/ACDVL01/-DocBox.git
git push -u origin main
```

如果换到新环境重新推送，需要先在本机配置 GitHub 凭据（Personal Access Token 或 Credential Manager）。

## 5. 发布 Release

在仓库页面右侧点 **Releases → Draft a new release**：

- Tag：`v0.1.0`
- Title：`蓝莓DocBox v0.1.0`
- 说明可直接粘贴 `CHANGELOG.md` 里的 v0.1.0 部分。
- 附加文件：
  - `蓝莓DocBox安装包_v0.1.0.exe`
  - 便携版目录压缩成 zip，例如 `蓝莓DocBox_便携版_v0.1.0.zip`

注意：GitHub Release 附件的单个文件上限为 2 GB；本项目约 58 MB / 192 MB，没有问题。

## 6. CI

仓库带了一个 GitHub Actions 工作流：push 和 PR 时会在 Windows 上跑 `pytest -q`。当前干净检出实测 `191 passed`。依赖 ffmpeg 的真实视频往返用例在检测不到 ffmpeg 时会自动跳过；图片 / PDF 用例以参数与命令拼装的单元测试为主。
