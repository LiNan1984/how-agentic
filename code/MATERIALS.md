# 材料准备

本仓库已直接包含全部源码、实验说明以及正文展示用的图片和视频。部分体积较大的实验材料（如已有运行记录、短片制作素材与固定训练数据）集中打包为一个共享资源包。各章的 `MATERIALS.md` 会明确说明何时需要这份资源包，而模型权重则按对应章节的环境指南单独下载。

## 下载一次，多章共用

- **资源版本**：`2026.12.03-r2`
- **压缩包大小**：`49.7 MB`（解压后约占 `98.8 MB`）

任选以下一个入口下载（两处提供同一个压缩包，目录结构与校验值完全一致）：

- [ModelScope 国内下载](https://modelscope.cn/api/v1/datasets/jjyaoao/how-agentic-resources/repo?Revision=4557d3ccbb9b040d0106f33f9abb961c8a4b9298&FilePath=how-agentic-resources-2026.12.03-r2.zip)
- [Hugging Face 下载](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/resolve/b753bdced8fa886a51aded38bd24303e232b9192/how-agentic-resources-2026.12.03-r2.zip?download=true)

仓库已预留 [`resources` 目录](../resources/下载与放置.md)，其中附有详细的下载与解压说明。请将压缩包内的 **`resources` 文件夹**直接解压到项目根目录，使其与 `code` 并列。注意不要放进单个章节目录，也不要多套一层压缩包名称的文件夹。如果本地已准备过同一版本，跳过下载即可。

```text
how-agentic-public/
├── code/
│   ├── chapter02/
│   ├── chapter05/
│   └── ...
└── resources/
    ├── MANIFEST.json
    ├── chapter02/
    ├── chapter05/
    │   └── 5-1_history_reading/
    │       └── recorded_cases/
    └── ...
```

Windows、macOS 与 Linux 使用完全相同的目录布局。解压完成后，在项目根目录执行校验命令：

```bash
python code/materials.py
```

终端输出“材料准备完成”后，即可回到对应章节的 `README.md` 继续实验。该命令仅校验本地文件，不会联网、不安装依赖，也不会启动模型。如果提示版本不一致，请先移走旧的 `resources` 文件夹再重新解压当前版本，避免旧文件混入。自己运行实验产生的新输出，请另存到实验指南指定的位置。

## 各章使用哪些材料

| 章节 | 包含材料 | 什么时候需要 |
| --- | --- | --- |
| 第 2 至 4 章 | 各实验 `recorded_cases/` 下的已有案例与结果页面 | 查看已有运行记录时需要。自行运行所需的小型输入已随代码提供 |
| 第 5 章 | 长会话、关联图、摘要、公开回答、完整评价与检查点 | 运行 5-1、5-3、5-4 的单题体验，或查看其他实验的完整记录时需要 |
| 第 6 章 | 原始分镜、制作参考图、6-5 的程序交付与运行记录 | 剪辑短片或接手已有合并程序时需要。仅观看开篇成片无需下载 |
| 第 8 章 | 固定数据划分与完整训练、评价结果 | 运行退货环境、训练与评价，或查看逐题结果时需要 |

资源包按章节与实验目录组织：输入与运行记录统一放在 `recorded_cases/`，第 8 章训练数据放在 `datasets/`，第 6 章分镜保留计划中的原文件名。各实验程序会自动从固定位置读取，无需修改源码。

如果只想在线查阅某一份记录，也可以直接访问 [ModelScope 材料仓库](https://modelscope.cn/datasets/jjyaoao/how-agentic-resources)浏览 `resources` 目录。HTML 格式的结果页面建议解压后在本地浏览器打开。正文展示资源仍由 GitHub 托管，单纯阅读正文无需下载本资源包。

上述下载链接已锁定到与当前代码匹配的资源版本，切换下载镜像无需改动任何实验代码。
