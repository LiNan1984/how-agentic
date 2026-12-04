# 实验 6-2：让剪辑成员接续修改与追问

“第二种更好，就按那个剪。”这样一句自然的追问，交到另一位成员手上时可能完全无法执行。本实验使用咕铛的真实时间线，对比接手成员在收到与未收到上轮方案时如何处理同一句追问。

| 步骤 | 要解决的问题 |
| --- | --- |
| [准备与运行](#准备与运行) | 让剪辑成员提出两种可实施的剪法 |
| [追问与交接](TEACHING.md) | 区分有依据的选择、追问和碰巧猜中 |
| [查看并使用产物](#查看并使用产物) | 用用户实际选中的方案导出新时间线 |

## 准备与运行

本实验需要 Python 3.12 及以上版本，仅使用标准库。请在本实验目录中操作，先按[文字模型配置](../shared/API.md)设置服务，再执行第二条命令：

```powershell
python run.py
python run.py --run --output runs/my_edit
```

第一条命令仅做预览。第二条命令最多发起四次文字请求，依次对应交接摘要、提出两种剪法、缺少上轮回复时的追问以及保有上轮回复时的追问，整个过程不生成视频素材。若遇到非法候选或接口错误，程序立即停止运行并保留已有请求。每次运行请使用新的输出目录。

## 查看并使用产物

运行结束后，先查看 `options.json` 中两个方案的排列顺序，再阅读 `OUTPUT.md` 中并列的回答与判断，也可在 `calls/` 中核对双方实际收到的输入。当保有方案的一组正确识别用户的选择后，程序会从通过校验的方案生成 `edit-plan.json`，保留倒水与揭晓段。如果该组选择了追问或识别错误，程序不会生成可导出的计划。

按[片场指南](../film_studio/README.md)准备好剪辑依赖并确认计划后，使用片场的 Python 环境运行导出命令（Windows 下为 `../film_studio/.venv/Scripts/python.exe`，Linux 下为 `../film_studio/.venv/bin/python`）：

```bash
python ../shared/render_film_edit.py --plan runs/my_edit/edit-plan.json --output runs/my_edit/render --approve
```

该步骤仅使用本地已有素材。完成后打开 `runs/my_edit/render/story.mp4`，与原片对比等待与揭晓段的节奏，无需在网页端重新创建生成任务。修改与检查方法见[实验指南](TEACHING.md)。
