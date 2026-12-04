# 模型、示范与仿真来源

小食铺复用公开的机器人任务与示范数据，将学习重点聚焦于观察接入、动作学习与闭环执行。

| 材料 | 来源与固定版本 | 用途 |
| --- | --- | --- |
| SmolVLA | `lerobot/smolvla_base`，`5e8d12a6e2975b0e5e5fce7c8caf47c371d257b6` | 预训练视觉语言主干与动作专家 |
| 视觉语言处理器 | `HuggingFaceTB/SmolVLM2-500M-Video-Instruct`，`4cde9d208e19519c36917aa170fffc7e381aa0ad` | 图像和指令的预处理 |
| 机器人示范 | `lerobot/robotwin_unified`，`1287871839fae2296bc27b88a5457c3e1eba8e1f` | `place_burger_fries` 的 550 段示范 |
| 场景与机械臂素材 | `TianxingChen/RoboTwin2.0`，`3dc3b798668feb99ac61cc9086d84cbcc3d79186` | 双臂模型、汉堡、薯条、餐盘及原始示范 |
| 场景设计依据 | RoboTwin，`ea8b21121ebb3cd201ff5b3fe361944ac94eda3f` | 相机、物体摆放、关节与夹爪映射 |

SmolVLA 模型页面标注许可证为 Apache-2.0。RoboTwin 代码采用 MIT 许可证（副本保存在 `shared/ROBOTWIN_LICENSE`），原始 RoboTwin2.0 数据页同样标注 MIT。统一转换后的 `robotwin_unified` 数据页未提供单独的许可证字段。本项目只提供固定版本的下载入口，不重新分发数据集与模型权重。如需再分发，请自行核对上游来源的许可要求。

本项目基于 SAPIEN 3.0.3 构建原生仿真适配器，每个目标动作保持 15 个物理步，物理仿真频率为 250 Hz。这与官方 RoboTwin 评测采用的轨迹执行器不同，因此本章结果仅属于本项目条件下的验证，不能直接等同于官方榜单成绩。

训练集、验证集与测试集按完整示范轨迹划分，确保同一条轨迹不会跨集合出现。由于源数据未提供可逐一核对的全部场景随机种子，本项目不声称测试布局与训练布局完全不重叠。除离线划分外，实验另保留了固定的开发仿真场景与最终评测仿真场景，用于检验闭环执行效果。

- [SmolVLA 方法介绍](https://huggingface.co/blog/smolvla)
- [RoboTwin 项目](https://github.com/RoboTwin-Platform/RoboTwin)
- [统一示范数据](https://huggingface.co/datasets/lerobot/robotwin_unified)
- [原始场景与示范](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0)
