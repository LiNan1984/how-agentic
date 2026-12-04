# 多步退货策略训练指南

## 接通环境与策略

动手前请先完成实验 8-2 的 CPU 环境校验。`returns-v3/native_adapter.py` 负责将退货环境接入原生训练器：交互观察进入模型输入，而评价信息严格留在环境侧。同一道题采样的多条轨迹必须对应同一个案例，步骤级比较也只能依赖策略在当前时刻可见的状态。

## 先看一次失败怎样改变

打开[交互节选](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/case-excerpts.json)中的 `returns.C-15050ecedcb523fe`。在这笔收纳盒退货任务中，训练前后都会先询问商品并查询政策，真正的分歧出现在创建草稿阶段：

| 阶段 | 基座模型 | 选定的训练后模型 |
| --- | --- | --- |
| 创建草稿 | 参数缺少 `order_id`，重复尝试三次 | 同时提供 `order_id` 和 `item_ids` |
| 后续行动 | 以等待客户补充结束 | 使用返回的草稿 ID，确认、提交后结束 |
| 最终检查 | 未完成，3 次无效行动 | 完成，0 次无效行动 |

两条轨迹都走了 6 步，最终结果却截然不同。因此分析时应先核对动作是否真正推进了任务，再比较总步数。需要说明，这是一项独立测试上的行为对照，用于展示结果发生了什么变化，不能单独用来归因 GiGPO 中某一个子组件的贡献。

## 运行训练

在本章目录执行以下命令，替换其中的解释器和模型路径：

```bash
python 8-3_returns_gigpo/run.py train --python /path/to/gigpo-env/bin/python --model /path/to/returns-base --output results/my-returns --execute
```

每批次抽取 4 个案例，每个案例采样 8 条轨迹。训练最多进行 96 次更新，每 8 次更新在完整开发集上执行一次评价。至少完成 24 次更新后，若连续三次评价的成功数均未继续提高即触发早停。选模优先比较成功数，其次比较无效行动数与总行动数，全部指标相同时保留较早的检查点。

输出目录中，`experiment/episodes/` 保存任务级动作记录，`experiment/rollouts/` 保存训练输出，`experiment/development-selection.json` 记录开发集变化与选模依据。建议挑出一条包含重复查询的轨迹，检查环境状态是否真的发生变化，再寻找同一状态下采取不同动作后的结果差异。状态分组必须有可解释的业务依据，而不能简单把动作序号相同的步骤归为一类。

## 从轨迹读到步骤比较

在 `experiment/episodes/` 的 JSONL 文件中，`reset` 记录该次任务的起点，`step` 记录具体动作、环境反馈与终局检查。分析时先按文件、`split`、`batch` 和 `slot` 对齐单次任务，再核对 `case_id`。同一案例可能在不同批次中再次出现，切勿将跨批次记录混作同一段经历。

沿着单段经历顺次阅读 `response`、`result.observation` 与 `grade`。任务尚未结束时 `grade` 为 `null`，这并不代表失败，只有结束后才检查 `success`、`invalid_attempts` 与 `steps`。据此可以清晰区分“仍在查询”“被规则拒绝”和“已经完成”三种状态。

回到实验 8-2 的 `visible_state_key`，核对哪些可见字段使两个步骤具备可比性。接着阅读 [native_adapter.py](../shared/training/study-20261129/returns-v3/native_adapter.py) 中 `observations` 输出的 `anchor`，以及 [core_gigpo.py](../shared/training/reference/verl-agent/gigpo/core_gigpo.py) 中的 `build_step_group` 和 `compute_gigpo_outcome_advantage`：前者按可见状态组织可比较的步骤组，后者结合轨迹层与步骤层信号计算优势。相同动作序号未必处于相同状态，评价标注也绝不允许进入状态键。

最后查阅 `experiment/development-selection.json`。`history` 中每一行记录一次完整开发评价的 `successes`、`invalid_attempts` 和 `actions`，`best_step` 给出最终选定的步数。注意区分两条规则：早停仅看成功数是否继续改善，而选模在成功数相同时还会进一步比较无效行动与总行动数。

在[参考运行](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/development-history.json)中，模型在第 16 步达到 192/192，随后三次评价的成功数均未再增加，因此于第 40 步停止。选定检查点仍须通过下方的独立测试检验，不能直接把开发集的 100% 当作最终成绩。

## 冻结选择并测试

先根据开发选模结果确定检查点，再执行独立测试。以下命令中的第 16 步仅为示例路径，请替换为你自己选中的步数：

```bash
python 8-3_returns_gigpo/run.py evaluate --python /path/to/gigpo-env/bin/python --model /path/to/returns-base --split test --output results/my-returns-base-test --execute
python 8-3_returns_gigpo/run.py evaluate --python /path/to/gigpo-env/bin/python --model /path/to/returns-base --checkpoint results/my-returns/experiment/global_step_16 --split test --output results/my-returns-trained-test --execute
```

测试完成后，分别核查三个业务分支的完成情况，再按案例对齐具体动作。评估效率提升时，应先看全体任务的动作数，再看训练前后均成功的共同子集，避免因成功案例构成变化产生误判。

## 导出与使用

```bash
python 8-3_returns_gigpo/run.py export --python /path/to/gigpo-env/bin/python --checkpoint results/my-returns/experiment/global_step_16 --output results/my-returns-export --execute
```

导出的 `model/` 目录包含推理权重与配置文件。若要将其迁移到其他业务，必须重新设计交互环境与测试集。在固定合成订单上达到满分，并不意味着模型已能直接胜任开放场景的真实客服请求。

## 直接检查已训练模型

先按[环境准备](../ENVIRONMENT.md#直接评价已训练模型)下载公开发布的推理权重，再在本章目录使用对应的 GPU 环境执行：

```bash
python 8-3_returns_gigpo/run.py evaluate --python /path/to/gigpo-env/bin/python --model runtime/models/returns-trained --split test --output results/published-returns-test --execute
```

该命令直接加载完整推理模型，不再传入 `--checkpoint`。配合前文的底模评价命令运行同一测试划分，再逐案对照结果。本次复测用于检验发布模型能否重现参考表现，不要将已公开的测试题用于下一轮选模。如需继续训练，请从前文的训练流程开始并保留自己的完整检查点。
