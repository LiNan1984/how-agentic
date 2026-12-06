# 阅读网站的本地预览与维护

使用 Python 3.13，在仓库根目录运行：

```bash
python tools/serve.py
```

在浏览器中打开终端显示的地址。阅读网站通过 HTTP 加载正文，请务必使用该命令启动预览，不要直接双击打开本地 HTML 文件。

## 修改内容

- `README.md` 与 `README_EN.md` 分别作为中英文项目介绍，同时用于 GitHub 与阅读网站。
- `docs/zh/` 与 `docs/en/` 分别存放中英文正文，每章对应一个 Markdown 文件。
- `code/README.md` 集中说明配套代码、环境准备与 AutoDL 镜像，同时作为阅读网站的中文“配套代码”页面；英文译文位于 `docs/en/guide/code.md`。
- `site.json` 维护章节标题、顺序与语言发布配置。
- `docs/assets/` 存放配图、示例视频与阅读样式。

调整 README 的公共入口、徽章或版式时，同步更新中英文版本；在线阅读分别指向 `/zh/` 与 `/en/`，访问徽章使用相同的 `page_id`。

修改完成后，在仓库根目录执行校验与构建：

```bash
python tools/check_release.py
python tools/build_site.py
```

刷新浏览器即可查看更新结果。构建生成的静态网站位于 `_site/` 目录，不提交到 Git，也不应手工修改其中的文件。

## 发布到 GitHub Pages

相关文件推送到 `main` 分支后，工作流会自动校验正文、构建网站，并将网站文件保存为 `github-pages` artifact，保留 7 天。默认只构建，不发布网站；私有仓库或尚未启用 Pages 的仓库也可以完成这些检查。检查或构建失败仍会使工作流失败。

需要发布时，按以下步骤配置：

1. 在仓库的 `Settings → Pages` 中，将发布来源设为 **GitHub Actions**。私有仓库能否使用 Pages 取决于账号方案，见 [GitHub 官方说明](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)。
2. 在 `Settings → Secrets and variables → Actions → Variables` 中添加仓库变量 `ENABLE_GITHUB_PAGES`，值设为 `true`。之后每次触发该工作流都会在构建通过后发布。删除该变量即可恢复只构建模式。
3. 若只需手动发布一次，可在 `Actions → Project CI & Deploy → Run workflow` 中勾选“发布到已启用的 GitHub Pages”，无需设置上述变量。Pages 仍须提前启用。

发布任务单独取得 `pages: write` 与 `id-token: write` 权限，检查和构建任务只需读取仓库。开启发布后，Pages 配置或部署失败会正常报错，不会被当作构建成功而忽略。网站提供中文与英文版本，右上角按钮可切换到另一语言的对应章节。首次访问根地址默认进入中文，之后按已选择的语言进入。

阅读网站兼容 GitHub Pages 的仓库子路径。正文中的实验入口在 GitHub 页面中指向本仓库文件，在静态阅读网站中则自动转换为对应的 GitHub 地址。
