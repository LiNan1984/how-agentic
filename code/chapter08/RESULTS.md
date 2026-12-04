# 训练效果与行为变化

两项实验均从原始基座模型出发开展训练，依据开发集选定检查点，再在独立测试集上对比基座模型与所选模型。评价阶段采用温度 0，每道题运行一次，以下属于单训练种子的实测结果。

| 实验 | 训练前 | 训练后 | 逐题变化 |
| --- | ---: | ---: | --- |
| 计算器，512 题 | 108（21.1%） | 190（37.1%） | 97 题由错到对，15 题由对到错 |
| 退货，384 题 | 262（68.2%） | 384（100%） | 122 题由失败到成功，没有成功题退步 |

![两项训练的开发集曲线](results/reference/development-curves.png)

计算器实验在第 88 次更新后停止，最终选定第 64 次更新的模型。退货实验在第 40 次更新后停止，最终选定第 16 次更新的模型。图中曲线对应开发集表现，并非上表中的独立测试成绩。

## 计算器：答案得分与解题行为

训练后，已知 token 总用量从 337,293 降至 263,336，请求数从 982 增至 1,024，两侧均无缺失用量记录。这表明请求次数增加并不必然意味着总 token 消耗增加，分析时须结合单次生成的平均长度。

得分提升主要集中在选择题。其中至少有 17 道改善样本在训练前其实已经给出了正确选项的内容，训练后改为输出评分器要求的选项字母。因此，不能将全部增分都归因于数学推理能力的提高。此外，核查数据还发现了一条源标签疑点，实验保留了原始标签与正式成绩，未作事后修改。建议将[逐题比较](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/calculator-final/test-comparison.json)与[评分检查](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/calculator-final/score-audit.json)对照阅读。

最终选定的第 64 步累计使用了 2,048 道独立训练题与 8,192 条轨迹。同一道题的多条采样轨迹用于组内比较，不能将其等同于独立任务数量。

## 退货：完成任务与减少无效行动

三类测试分支各包含 128 题：正常办理从 55 提升至 128，拒绝不符合条件的退货从 79 提升至 128，等待客户补充信息保持 128。与此同时，无效行动次数从 1,024 次降至 86 次，这说明任务全部完成并不意味着交互过程已经完全消除冗余尝试。

在训练前后均成功的同一组 262 个案例上，平均行动步数从 4.10 降至 3.56。在共同子集上比较步数，比直接对比两个不同的“成功题子集”更具可解释性。具体动作记录见[逐题比较](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/returns-final/test-comparison.json)。

最终选定的第 16 步累计使用了 64 个独立训练案例与 512 条轨迹。虽然测试订单与训练、开发订单严格分离，但它们共享同一套生成模板和商品词汇表。因此，100% 的完成率仅描述这组受控合成任务上的表现，不代表真实客服场景下的完成率。

## 对照一条具体过程

[交互节选](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/case-excerpts.json)收录了两道计算题与一笔收纳盒退货任务。两道计算题分别展示了亏损率列式的改善与温差列式的退化。退货任务则展示了在相同步数下，模型如何从缺少订单号的重复请求转变为有效草稿、确认与正式提交。节选完整保留了原始请求与回复，仅省略了运行服务等无关元数据。

开发曲线上各点的具体数值可在[逐次开发评价](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter08/recorded_cases/reference/development-history.json)中核对。该记录用于解释选模与早停决策，应与独立测试结果分开阅读。

## 用于自己的实验

开展自定义实验时，应先依据开发集结果决定改动方案与模型版本，再启用最终测试集。撰写实验报告时，请同步注明任务数、轨迹数、采样配置、成功判据与失败类型。一旦修改了环境规则、提示模板或评分器，都必须重新建立一致的对比基线。
