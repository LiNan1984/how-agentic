# 阅读网站的本地预览与维护

使用 Python 3.13，在仓库根目录运行：

```bash
python tools/serve.py
```

在浏览器中打开终端显示的地址。阅读网站通过 HTTP 加载正文，请务必使用该命令启动预览，不要直接双击打开本地 HTML 文件。

## 修改内容

- `README.md` 同时作为 GitHub 项目主页与阅读网站的“项目介绍”，仅维护这一份源文件。
- `docs/zh/` 存放中文正文，每章对应一个 Markdown 文件。
- `docs/zh/guide/code.md` 集中说明配套代码、环境准备与 AutoDL 镜像。
- `site.json` 维护章节标题、顺序与语言发布配置。
- `docs/assets/` 存放配图、示例视频与阅读样式。

修改完成后，在仓库根目录执行校验与构建：

```bash
python tools/check_release.py
python tools/build_site.py
```

刷新浏览器即可查看更新结果。构建生成的静态网站位于 `_site/` 目录，不提交到 Git，也不应手工修改其中的文件。

## 发布到 GitHub Pages

在仓库的 `Settings → Pages` 中将发布来源设为 GitHub Actions。代码推送到 `main` 分支后，工作流会自动校验并构建网站，再发布 `_site/` 目录。网站根地址默认进入中文项目介绍，英文目录暂不发布。

阅读网站兼容 GitHub Pages 的仓库子路径。正文中的实验入口在 GitHub 页面中指向本仓库文件，在静态阅读网站中则自动转换为对应的 GitHub 地址。
