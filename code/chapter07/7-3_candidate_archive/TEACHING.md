# 实验 7-3 指南：用途确认与版本更新

动手前先为图书馆选定用途：灯下静读不允许使用音箱，轻声故事会需要低音量扩音，而广场仍沿用原有的扩音安排。思考当一项新要求写入技能文档时，应当如何限定其生效范围。

## 保存起点与确认

在 `chapter07` 目录执行：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions prepare --skill results/my-skill/skill.md --choice quiet
```

也可以将 `--skill ...` 替换为 `--journey 你的旅程编号`，直接读取原旅程中的通用技能。若想体验故事会，可将 `--choice` 改为 `story`，一次只需选定一种。

程序会在独立工作目录中保存原版技能、当前采用版本与用途确认，不会影响原有游戏进度。如需测试另一种用途，请另建工作目录，不要覆盖已有确认记录。

## 提出一个局部更新

模型配置方式见[模型配置](../LAB_SETUP.md)。执行以下命令生成候选更新：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions propose
```

打开生成的 `candidate.md`，可以看到原有手册末尾新增了一节“仅限图书馆”。模型负责撰写这一节的内容，程序则负责将其追加到原文之后。进入广场任务时，小灯会不会误用这段仅针对图书馆的说明？接下来的两项对照委托正是为了检验这一点。

你可以直接编辑工作副本中的“仅限图书馆”部分，例如补充在什么情况下应重新核查场地用途。动手修改前先预测它对图书馆与广场的影响，再运行验证，注意不要改动 `operations/` 目录下的历史原件。

## 实际检查两种用途

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions compare --candidate results/my-versions/candidate.md
```

原版与候选将各自执行一项新广场任务和一项新图书馆任务，共四次独立执行。这并非回放历史交付，每次任务都会新建会话并真实调用模型。两版获得的用途确认、现场工具与请求上限完全一致。

先观察终端输出的四份方案，重点对比音箱数量与音量档位。在一次静读委托的实测对照中，广场任务下两版均使用了一个音箱（音量分别为一档和三档），图书馆任务下两版均将音箱数与音量设为零，四份方案都满足各自场地要求。阅读手册文本，思考哪一句话最明确地界定了静读规则的适用边界。同时思考：单凭这组结果，能否宣称新版手册让小灯学会了原本做不到的事？

当报告给出“这些任务上兼容”的判断时，可回头逐项核对四份方案。这一结论仅表示候选手册能够应对当前两类场地。若想判断它在更多场景下是否减少出错，还需另行准备新委托进行检验。

## 根据结果采用或保留

如果你希望把已确认的静读口径沉淀到长期手册中以便后续复用，可以选择采用候选。如果通用手册已经足够，而静读只是临时活动要求，也可以继续保留原版。建议先对照 `diff.txt`，明确自己愿意长期维护哪一句修改，再作决定。以下命令可查看下一次任务将加载的版本与文本：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions show
```

如果决定保留原版，到这里即可结束。如果决定采用候选，则将本次比较报告交给采用命令：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions adopt --report "本次比较输出目录/comparison.json"
```

当候选未满足采用条件时，系统会保持当前版本不变。满足条件时，程序会生成一个新的候选版本编号并切换至该版本。请记下这个编号，注意采用动作严格绑定已经过检查的文本快照，再次编辑后不能复用旧报告。

接着可以练习回退与恢复版本：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions switch --version baseline
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions switch --version "刚才输出的候选版本编号"
```

版本切换后，原有用途确认、四次执行记录与比较报告均保持完整。如果想检验当前生效版本的实际运行表现，可以再执行一项任务（此步骤会额外调用模型）：

```bash
python -X utf8 7-3_candidate_archive/run.py --workspace results/my-versions use --place library
```

每次切换版本后都可以再次运行 `show` 核对状态。留意两点：图书馆的业务用途始终保持为你所确认的选项，而手册中的附加说明会随所选版本切换。把这套机制迁移到自己的助手时，负责人同样应能在下一次任务启动前看清这两类状态。

## 怎样用到自己的系统

将其中的“图书馆”替换为你的特定项目或客户，沿用“确认用途 → 限定更新 → 新旧任务检查 → 采用或回退”的流程。验收判据必须由外部任务规则决定，不能交由候选自身修改评分标准。本实验的工作目录仅作为独立版本库使用，不会自动安装到灯火小镇或其他助手中。
