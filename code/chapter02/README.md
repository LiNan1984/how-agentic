# 第 2 章：工具与执行

本章材料说明见[材料准备](MATERIALS.md)。

本章从[旅行助手的 Harness](travel_assistant/README.md)起步：先在已有行动循环中接入工具登记表，让助手保存行程并回读核对。随后通过独立实验检验参数校验、版本冲突与未知结果恢复，再接入高德地图 MCP 服务与行程检查技能，最后对比工具目录的全量提供与按需发现。

## 安装与配置

本章主程序与五个实验共用 `travel_assistant/` 下的同一套锁定环境。各实验目录只负责准备对照条件，直接调用主程序中的工具与插件，无需重复安装多套环境。

前两项本地机制实验可直接运行，无需配置模型。涉及模型调用的实验，请先按 `travel_assistant/.env.example` 填写模型服务地址、模型 ID 与 API 密钥（已有 `.env` 时保留原有配置即可）。使用虚拟环境中的 Python 解释器时，macOS / Linux 路径为 `.venv/bin/python`，Windows 路径为 `.venv/Scripts/python.exe`。

## 学习顺序

主程序随正文逐步扩展能力，随文实验则取出同一模块控制单个变量进行对照。MCP、Skill 与工具发现既可以分别启用，也可以自由组合。

| 正文位置 | 入口 | 本次学习重点 |
| --- | --- | --- |
| 2.2 至 2.3 | [旅行助手基础版](travel_assistant/README.md#先运行基础版) | 登记工具，保存并回读真实行程文件 |
| 2.3.3 | [实验 2-1：参数检查与版本冲突](2-1_validation_update/README.md) | 区分参数格式校验与文件版本核对 |
| 2.3.5 | [实验 2-2：未知结果与恢复](2-2_result_recovery/README.md) | 面对反馈丢失时先回读状态，避免盲目重试 |
| 2.4.4 | [实验 2-3：通过 MCP 查询真实路线](2-3_mcp_connection/README.md) | 经由 MCP 查询真实地点与步行路线 |
| 2.5.3 | [实验 2-4：用 Skill 检查步行行程](2-4_skill_adoption/README.md) | 在同一循环内按需加载操作指导，并与 MCP 组合 |
| 2.6.2 | [实验 2-5：工具目录的全量与按需加载](2-5_tool_visibility/README.md) | 对比工具发现机制下的任务效果与调用开销 |

完整的实验操作顺序与观察重点见[实验操作路线](实验操作路线.md)。

## 从设计到代码

建议先在正文中理清工具请求如何流经执行器，再打开代码核对实现。重点沿着 `registry.py` 的 `ToolRegistry.execute`、`plan_tools.py` 的 `save_plan` 以及 `harness.py` 的 `assemble` 三个入口阅读，模型连接与命令行启动代码可按需再看。
