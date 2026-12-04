# 计算器训练指南

以下命令均从 `chapter08` 目录执行，请将示例中的模型目录和解释器路径替换为你的实际位置。

## 先读一次真实解题

打开[交互节选](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/case-excerpts.json)中的 `calculator.aqua_rat__xdNzBoKds2UrJQQJ`。题目给出买入价 1,500、卖出价 1,230，要求计算亏损比例。

| 观察位置 | 基座模型 | 选定的训练后模型 |
| --- | --- | --- |
| 发给计算器的表达式 | `1230 - 1500`，再算 `1230 / 1500` | `100 * ((1500 - 1230) / 1500)` |
| 工具返回 | `-270`、`0.82` | `18.0` |
| 最终输出 | `### ANSWER: 22%` | `### ANSWER: A`（18%） |

两次运行中计算器都准确执行了传入表达式，真正发生变化的是模型如何列式、如何使用返回值以及如何按约定格式提交答案。需要留意，这是一道独立测试题在训练前后的对照，而非同一训练批次中的两条组内采样，因此不能直接据此计算组内优势。

接着查看同一文件中的温差题 `ape210k__00156560`：训练后同样可能出现由对变错的情况。同时阅读正向与负向变化，再结合[全体测试结果](../RESULTS.md)分析，可避免从单个成功案例草率推断整体效果。

## 完成一次训练

```bash
python 8-1_calculator_grpo/run.py train --python /path/to/calculator-env/bin/python --model /path/to/calculator-base --output results/my-calculator --execute
```

每批次抽取 32 道题，每道题采样 4 次。每完成 8 次参数更新，程序会在完整开发集上执行一次评价并保存检查点，上限为 96 次更新。达到至少 64 次更新后，若连续三次开发评价未能超过历史最佳成绩即触发早停。最终选定开发成绩最高的检查点，成绩相同时保留较早版本。

运行期间可查看 `results/my-calculator/run.log`。目录中 `experiment/rollouts/` 保存实际交互轨迹，`experiment/metrics/` 保存训练指标，`experiment/checkpoints/` 保存检查点状态。建议先挑选一组奖励存在差异的尝试：定位错误发生在列式、工具结果利用还是答案格式上。同时思考，如果同一组内所有轨迹奖励完全相同，这组样本还能提供怎样的相对学习信号？

## 沿自己的输出找到训练信号

训练产生轨迹后，可用随附脚本生成便于检索的索引（不调用模型）：

```bash
python shared/training/calc/inspect_rollouts.py results/my-calculator/experiment/rollouts --output results/my-calculator/trajectory-index.json
```

在索引的 `rows` 中筛选 `is_train=true` 且 `events_available=true` 的记录。其中 `question_sha256` 标识题目，`model_version` 标识生成回答的模型版本，`reward` 为已记录奖励。打开 `file` 字段指向的原始轨迹，在 `events_by_attempt` 中顺次阅读 `model_request` 与 `reward`，在后续轮次请求的 `messages` 中即可看到回传的工具结果。

找出同一批次、同一道题的多次尝试，对比它们从哪一步开始出现分歧，以及分歧是否导致奖励变化。题目相同但 `model_version` 不同的记录属于训练前后对比，不可拼成同一个采样组。该索引仅用于定位原始轨迹，不会重新构造训练器的分组或梯度。

| 要回答的问题 | 到哪里找依据 |
| --- | --- |
| 工具到底收到了什么表达式？ | 原始轨迹的工具请求参数 |
| 模型看见工具结果了吗？ | 后续模型请求中对应的 `tool` 消息 |
| 哪些尝试获得了不同奖励？ | 同批同题的轨迹及 `reward` 事件 |
| 训练是否带来持续改善？ | `experiment/checkpoints/development-selection.json` 的完整开发集评价 |

开发集评价同时决定是否继续训练以及最终选定哪个模型。例如在[参考开发曲线](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/development-history.json)中，第 64 步通过 115/256，随后的第 72、80、88 步分别为 113、115、112，连续三次未能超过最佳值，于是在第 88 步停止并保留第 64 步。第 80 步虽然追平，但不会取代更早的检查点。你自己的实验结论应以实际生成的文件为准。

确认 `best_step` 后，再执行下文的独立测试。训练损失下降或单条高奖励轨迹都不能替代独立测试。

## 在独立任务上比较

先根据开发集结果确定检查点并记下选择理由。以下命令以 `global_step_64` 作为示例路径，实际运行时请替换为你自己选中的步数：

```bash
python 8-1_calculator_grpo/run.py evaluate --python /path/to/calculator-env/bin/python --model /path/to/calculator-base --split test --output results/my-calculator-base-test --execute
python 8-1_calculator_grpo/run.py evaluate --python /path/to/calculator-env/bin/python --model /path/to/calculator-base --checkpoint results/my-calculator/experiment/checkpoints/global_step_64 --split test --output results/my-calculator-trained-test --execute
```

两次评价采用完全相同的测试集与采样温度。程序独立加载检查点，评分仍沿用原有的计算器任务实现。切勿依据最终测试成绩回头挑选其他检查点，如需继续调优，应回到训练与开发材料。

评价结束后，按题号对齐训练前后的答案与工具调用。除总体正确数外，应分别检查由错到对、由对到错以及答案格式变化三类情况，避免只挑取改善案例展示。具体分析方式见[训练效果](../RESULTS.md)。

## 导出模型

```bash
python 8-1_calculator_grpo/run.py export --python /path/to/calculator-env/bin/python --checkpoint results/my-calculator/experiment/checkpoints/global_step_64 --output results/my-calculator-export --execute
```

导出的推理权重保存在输出目录的 `model/` 子目录中，专用于后续推理。完整检查点则额外包含继续训练所需的优化器状态，两者用途不同。请完整保留模型来源说明、分词器与配置文件，再在你的推理程序中加载验证。

## 直接检查已训练模型

按[环境准备](../ENVIRONMENT.md#直接评价已训练模型)下载公开发布的推理权重后，在本章目录使用对应的 GPU 环境执行：

```bash
python 8-1_calculator_grpo/run.py evaluate --python /path/to/calculator-env/bin/python --model runtime/models/calculator-trained --split test --output results/published-calculator-test --execute
```

该命令直接加载完整推理模型，无需传入 `--checkpoint`。配合前文的底模评价命令运行同一测试划分，再逐题对照结果。本次复测用于核验发布模型能否重现参考表现，不要将已公开的测试题用于下一轮选模。如需继续训练，请从前文的训练流程起步并保留自己的完整检查点。
