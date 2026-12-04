# 多模块修复的实测记录

本组实测使用 `https://kuaipao.ai/v1` 与 `deepseek-v4.1-flash`，期间未替换模型 ID。四次真实运行均开启了版本冲突注入，单体与团队使用相同的初始代码、任务约定、公开测试和最终验收。每次运行最多允许 48 次请求，单次输出上限为 2200 token，单次服务超时 120 秒，未启用自动重试。任务分工与接续顺序由 Python 固定编排。

## 全部尝试

| 运行 | 最终验收 | 模型请求 | 已返回总 token | 实际补丁 | 拒绝过期补丁 | 耗时 / 秒 | 原始记录 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `solo_live_01` | 未完成 | 1 | 0 | 0 | 0 | 15.4 | [记录](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/solo_live_01/summary.json) |
| `team_live_01` | 未完成 | 9 | 25268 | 1 | 1 | 120.5 | [记录](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_01/summary.json) |
| `solo_live_02` | 42/42 通过 | 8 | 38627 | 3 | 1 | 156.4 | [记录](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/solo_live_02/summary.json) |
| `team_live_02` | 42/42 通过 | 18 | 62165 | 3 | 1 | 251.1 | [记录](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/summary.json) |

首轮单体在第一次请求时遇到 JSON 解析异常。首轮团队中，规范化成员完成了冲突恢复与局部修复，但账本成员的请求发生了同类异常，导致整体未完成。上述失败与部分产物均原样保留，未将局部成功视作整体验收。第二轮显式发送 `stream: false`，并增加了响应状态、类型、字节数及非 JSON 格式诊断。这些调整没有改变模型、任务或验收条件，也不足以证明已经查明服务异常的根本原因。

在完整运行中，单体与团队均实际提交了三个模块的修改，并各自成功恢复了一次版本冲突。其中单体共发起 8 次请求、已返回总 token 为 38627，团队共发起 18 次请求、已返回总 token 为 62165。在这一案例上，团队模式没有表现出成本优势。由于两种模式各仅完成了一次完整运行，且调用时段存在重叠，不能据此推断一般性的优劣，耗时表现尤其容易受到远端服务负载波动的影响。此外，请求上限相同并非严格意义上的等 token 对照。

全部四次尝试共发起 36 次模型请求，接口已返回的 `usage.total_tokens` 合计为 126060。发生格式异常的请求无法获取实际用量，不作补算，也不折算为账单费用。

## 一条值得追踪的团队轨迹

1. 初始缺陷版本在公开测试中仅通过 1/13。
2. 规范化成员取得 6/6 局部通过，账本成员取得 4/4 局部通过，双方均只修改了自己负责的模块。
3. 合并后公开测试通过 11/13，`paid_and_refund` 与 `mixed_batch` 依然失败。此时局部报告虽然有效，整体程序仍未达到交付标准。
4. 集成成员修复了汇总模块，取得当前版本的公开测试通过凭据，随后独立验收达到 42/42 通过。

可以依次查阅[合并后检查](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/after_merge.json)、[真实补丁](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/changes.diff)、[事件顺序](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/events.json)和[最终验收](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/acceptance.json)。这四份文件分别对应“为什么需要继续修”“具体修了什么”“动作按何顺序发生”以及“最终覆盖了哪些条件”。

单体版本的[补丁](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/solo_live_02/changes.diff)与[验收](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/solo_live_02/acceptance.json)同样完整保留。所有补丁均由真实模型经由工具提交，测试中的参考实现未被放入任务上下文，也未用于替换候选代码。

## 验收与复核

全部 42 项验收由 13 项公开测试和 29 项额外边界与排列用例组成。后续复核补充了严格的输出类型检查，避免 Python 将 `True` 视作整数 1。两份已交付版本在相同的 42 项输入下仍全部通过，详见[单体复核](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/solo_live_02/delivery_recheck.json)与[团队复核](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/blob/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/6-5_reconciliation/recorded_cases/team_live_02/delivery_recheck.json)。资源包保留了原始验收、工具记录与实际交付文件。修改程序后，可使用当前实验的整体检查入口重新验收。

每次真实运行都会保存 `source/` 与 `source_manifest.json`，便于追溯当时的运行循环、测试代码、接口约定、初始源码与共享客户端。日志仅保留公开回复及工具调用记录，不保存认证头、密钥或模型隐藏推理内容，候选代码执行进程也不继承模型凭证。
