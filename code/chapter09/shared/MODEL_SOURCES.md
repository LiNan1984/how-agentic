# 小食铺动作模型

本模型包专供本章小食铺推理使用，包含微调后的 SmolVLA 权重与配置、SmolVLM 图像及文字处理配置，以及仅基于训练示范计算的归一化参数。具体训练步数与文件校验值见 `bundle.json`。

模型基于 [LeRobot SmolVLA](https://huggingface.co/lerobot/smolvla_base/tree/5e8d12a6e2975b0e5e5fce7c8caf47c371d257b6) 微调，并沿用 [HuggingFaceTB SmolVLM2-500M-Video-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM2-500M-Video-Instruct/tree/4cde9d208e19519c36917aa170fffc7e381aa0ad) 的处理器配置。两个固定版本的模型卡均标注 Apache-2.0，许可证副本随包提供。

微调数据取自 [RoboTwin 统一示范](https://huggingface.co/datasets/lerobot/robotwin_unified/tree/1287871839fae2296bc27b88a5457c3e1eba8e1f)中的 `place_burger_fries` 任务。训练更新了动作模型参数，并将输入输出适配到本项目双臂机器人的 14 维控制接口。本推理包不包含示范数据、仿真素材或优化器状态。

该模型属于本项目的任务适配版本，并非原作者发布的通用厨房模型。请使用它来观察与对比双臂装盘过程，关于完成率的结论应以配套评测的场景与条件为准。
