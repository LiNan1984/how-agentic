# 第 6 章：多智能体协作

材料下载与存放位置见[材料准备](MATERIALS.md)。

建议先观看一遍《咕铛的厨房》，重点留意咕铛倒完热水后，画面停顿了多久才揭开餐罩。接下来你将接手这几秒钟的剪辑任务，尝试把分镜交给两位成员协作完成，再把他们的决定整合为一部短片。

## 体验完整项目

你可以直接播放[《咕铛的厨房》](film_studio/examples/gudang/gudang-story-v4.mp4)。如果想动手剪辑，请准备 Python 3.12，进入 `film_studio/` 目录并按[首次体验指南](film_studio/FIRST_RUN.md)安装[片场依赖](film_studio/requirements.txt)。视频播放与本地剪辑均无需配置密钥。

如果仅完成实验 6-1 至 6-5 的文字与代码部分，使用 Python 3.12 及以上的标准库即可。实验 6-1 至 6-4 的模型配置见[文字模型指南](shared/API.md)，实验 6-5 的模型修复步骤见[运行指南](6-5_reconciliation/RUNNING.md)。

## 按章节完成实验

| 正文位置 | 实验 | 输出 |
| --- | --- | --- |
| 6.2 | [6-1 两份分镜怎样接成一个故事](6-1_storyboard_collaboration/README.md) | 完整分镜与审阅意见 |
| 6.3 | [6-2 让剪辑成员接续修改与追问](6-2_specialist_handoff/README.md) | 交接摘要、持续会话与可导出的修改计划 |
| 6.4 | [6-3 协调动作、时长与声音](6-3_team_negotiation/README.md) | 双方约束、协商消息与可导出的时间线 |
| 6.6 | [6-4 信息分散以后，怎样形成共同判断](6-4_information_distribution/README.md) | 三种条件下的答案与规则检查 |
| 6.6 | [6-5 局部通过能否转化为整体交付](6-5_reconciliation/README.md) | 修改后的代码与整体验收结果（进阶选做） |
| 6.7 | [6-6 为片场增加一项协作能力](6-6_film_extension/README.md) | 自己设计并实现的一项工作台功能 |

每个实验都配备了独立的材料、入口和指南。若想观察成员如何分工、交接和协商，可在实验 6-1 至 6-3 中接入文字模型。实验 6-4 可以先用自己的开会时间查询日历，实验 6-5 可以直接接手已合并的代码，这两步都在本地完成。实验 6-6 则回到完整工作台，由你实现自己的扩展功能。

如果想检验自己的剪辑效果，可以使用实验 6-2 或 6-3 指南中的导出命令，将确认后的时间线合成为视频。播放时留意揭罩前的两声提示音，观察它们与停顿节奏是否契合。

## 目录结构

```text
chapter06/
├── film_studio/                    完整短片工作台
├── 6-1_storyboard_collaboration/    委派：分镜分工与审阅
├── 6-2_specialist_handoff/          交接：接手后继续处理追问
├── 6-3_team_negotiation/            团队：交换约束并形成安排
├── 6-4_information_distribution/   评价：信息分配对照
├── 6-5_reconciliation/             进阶：多模块修复
├── 6-6_film_extension/             综合设计：扩展短片工作台
├── shared/                        模型接口与会话保存
├── reference_materials/           状态操作、版本检查与工具调用参考
└── README.md                      章节入口
```

[参考材料](reference_materials/README.md)集中收录了状态操作、版本检查与工具调用的实现和说明。正式实验请按上表编号依次开展。
