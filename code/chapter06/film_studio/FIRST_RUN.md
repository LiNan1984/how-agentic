# 从咕铛的厨房开始

所需外置材料与存放位置见[本章材料准备](../MATERIALS.md)，解压统一资源包后即可继续。

建议先观看一部成片，再沿着分镜和素材理解其制作流程。本指南使用附带的真实生成素材，视频播放与本地剪辑均不调用模型服务。

## 打开放映室

先进入 `film_studio` 目录。在 Windows 下可通过 PowerShell 使用 Python 3.12 启动片场：

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python app.py
```

在 Linux 或 macOS 终端中，使用虚拟环境里的 `bin/python` 启动：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

随后在浏览器打开 <http://127.0.0.1:18766/showcase>。先完整观看一遍，再点击时间线上的“等待”和“揭晓”段落，留意餐罩状态变化与提示音的位置。展示页用于播放与下载已有作品，首页的制作工作台是另一个入口，不必先创建生成任务。

如果只想观看成片，也可以直接用本机播放器打开[当前短片](examples/gudang/gudang-story-v4.mp4)。

## 从实验回到短片

| 当前要做什么 | 使用哪个入口 | 完成后得到什么 |
| --- | --- | --- |
| 看成片与镜头衔接 | 上面的 `/showcase` 展示页 | 已有作品与时间线 |
| 让成员修改同一部短片 | [实验 6-2](../6-2_specialist_handoff/README.md)或[实验 6-3](../6-3_team_negotiation/README.md) | 通过范围检查的 `edit-plan.json` |
| 把修改变成可播放的视频 | 实验指南中的 `render_film_edit.py` 命令 | 新的带声 `story.mp4`，复用已有素材 |
| 制作自己的新镜头 | [模型接入](API_SETUP.md)与制作计划 | 需要额外生成的新素材 |

第一次动手可以沿“实验 6-2 或 6-3 → 检查计划 → 本地剪辑 → 播放新版本”的顺序推进。网页首页的制作工作台与这条命令行剪辑路径彼此独立。如果已经获得 `edit-plan.json`，直接执行实验指南中的导出命令即可。

## 看清各阶段交付了什么

| 看什么 | 对应的问题 | 材料 |
| --- | --- | --- |
| 动作与时长 | 为什么四段不是同样长 | [时间线说明](examples/gudang/TIMELINE.md) |
| 已确认的制作计划 | 每段从什么状态开始、到哪里结束 | [生成前计划](examples/gudang/timing-plan-v2.json) |
| 声音与镜头的联系 | 调整剪辑时，哪些声音要一起移动 | [后期计划](examples/gudang/timing-plan-sound-v3.json) |
| 角色与参考图 | 怎样约束不同镜头中的外观 | [素材说明](examples/gudang/README.md) |

正文围绕这部作品展开，解释成员分工与运行机制。最小程序中的文件检查、任务领取与消息交付用于单独验证相应机制，并不要求先全部运行完毕才能修改短片。

## 做一次自己的改动

第 6.7 节从“缩短等待段，保留揭晓后的反应时间”起步。按[时间线指南](examples/gudang/TIMELINE.md#调整一次等待与声音)复制后期计划，复用现有素材导出新版本，再对比原版与新版。

你可以借助模型协助提出方案并修改代码。动手前请写清希望改进的目标与必须保留的约束，再逐项检查实际输出，不必照搬同一份修改答案。若需要生成新镜头，再配置[模型接口](API_SETUP.md)，并在提交前核对付费范围。
