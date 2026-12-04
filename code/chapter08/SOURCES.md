# 来源与实现

- 计算器实验采用 [Agent Lightning](https://github.com/microsoft/agent-lightning)，固定提交为 `d381995396274039f2bb1cbe5ff42ac8067f4e47`，沿用 `examples/calc_x` 中的工具、提示与评分实现。
- 退货实验采用 [verl-agent](https://github.com/langfengQ/verl-agent)，固定提交为 `20bd331bdbc9026a5668e11362178e10ab7400c8`，使用其原生 GiGPO 采样、优势估计与训练目标，由 `returns-v3/native_adapter.py` 负责将退货环境接入该接口。
- 两个基座模型及其固定版本记录在 `shared/training/models.required.json` 中，上游源码及对应许可证均随 `shared/training/` 一并保留。
- 计算器数据集取自固定 Calc-X 来源，在规范化题目层面执行去重与划分。由于属于公开任务族，仍不能排除与基座模型预训练语料存在题目重叠的可能。
- 退货订单、客户回复规则与评价条件均由本项目构造，不包含真实客户数据，生成脚本、固定种子与文件校验值随数据集提供。

`shared/source-manifest.json` 记录了训练源码快照的校验值以及打包过程中的路径调整说明。兼容性适配涵盖依赖接口、采样温度设置、开发集选模与运行监测，这些工程适配不称作新的训练算法。

随附的 `verl-agent` 源码仅保留退货实验所需的训练、轨迹采集、环境基类与模型导出模块。退货适配器通过启动器与 Ray 工作进程钩子完成注册，上游仓库中的其他任务及素材可自行从原项目获取。
