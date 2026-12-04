# 在 AutoDL 训练，在本地运行机器人

采用云地分离模式时，AutoDL 云端负责实验 9-2 的示范读取、SmolVLA 微调与模型导出，本地电脑负责实验 9-1 的接口回放、实验 9-3 的物理仿真以及机器人小食铺交互。云端与本地共用同一套训练代码、数据划分和动作接口，云端无需安装仿真器，也无需连接实体机器人。

已有装盘成绩来自本地 Windows 与 WSL2 环境。云端复用相同数据、训练代码与模型接口。环境恢复和数据检查通过后，还需在有卡实例上验证训练与导出，不能把本地成绩直接视作云端复现结果。

## 1. 准备独立训练环境

使用配套镜像时，先以无卡模式准备材料。脚本会核算环境、模型、示范数据和输出预留所需的空间，不必为了下载提前开启 GPU：

```bash
cd /root/how-agentic
how-agentic prepare 9-2 --plan
how-agentic prepare 9-2
```

准备命令会恢复独立的 Python 3.10 环境、下载并校验材料，再生成下一节介绍的数据划分与统计，不会开始训练。完成后再开 GPU，执行 `how-agentic check-gpu food`。训练建议至少配备 24 GB 显存；H20 96GB 可作为训练设备，实际兼容性以有卡检查为准。长时间训练保存多个检查点时，需要另行预留磁盘空间。

若使用自己的 Linux 环境，可在本章目录执行 `bash autodl/setup.sh`，按[环境准备](../ENVIRONMENT.md)配置 Python 3.10、CUDA 版 PyTorch 与 ffmpeg。配套镜像的恢复包不能替代其他系统上的安装过程。

## 2. 下载并核对训练材料

`how-agentic prepare 9-2` 已包含以下两步，无需重复执行。如果需要单独准备材料，可使用以下命令，通过 ModelScope 获取固定版本的预训练模型、处理器与示范数据，不下载仿真场景素材。文件逐一核对 SHA-256，重复执行不会重复下载已通过校验的文件。

```bash
how-agentic models food-training
how-agentic run-gpu food -- python shared/audit_data.py --root /root/autodl-tmp/how-agentic-user/chapter09/data --output /root/autodl-tmp/how-agentic-user/chapter09/prepared
```

材料统一位于 `/root/autodl-tmp/how-agentic-user/chapter09`。检查程序按完整示范划分训练、验证与测试集，归一化参数仅依据训练数据计算。打开生成的 `prepared/initial-scenes.jpg` 可以查看示范画面。恢复训练时继续复用同一份 `prepared`，不要重新划分数据。

## 3. 预览并启动训练

```bash
how-agentic run-gpu food -- python autodl/run.py --resources /root/autodl-tmp/how-agentic-user/chapter09 --output /root/autodl-tmp/how-agentic-user/chapter09/results/cloud-01 --plan
how-agentic run-gpu food -- python autodl/run.py --resources /root/autodl-tmp/how-agentic-user/chapter09 --output /root/autodl-tmp/how-agentic-user/chapter09/results/cloud-01 --run
```

默认配置与本地训练方案保持一致：上限 20,000 步，批量 16，梯度累积 2，每 500 步评估固定验证观察，每 2,000 步保存完整检查点。`--plan` 仅打印计划，不加载模型、不占用 GPU，也不创建输出目录。`--run` 会调用原有的 `9-2_policy_learning/run.py` 启动训练。

建议在 AutoDL 的持久终端会话（如 `tmux`）中启动长时训练，防止关闭 SSH 窗口导致进程中断。切勿针对同一输出目录同时启动两个任务。需要续训时，应保持原有总步数与训练参数一致，例如：

```bash
how-agentic run-gpu food -- python autodl/run.py --resources /root/autodl-tmp/how-agentic-user/chapter09 --output /root/autodl-tmp/how-agentic-user/chapter09/results/cloud-01-resumed --resume /root/autodl-tmp/how-agentic-user/chapter09/results/cloud-01/checkpoint-002000 --run
```

训练程序会校验检查点与数据划分、运行配置的对应关系。一旦修改了模型结构或数据划分，便不能直接沿用旧检查点。

## 4. 把检查点送回本地检查

云端验证损失仅反映模型对示范观察的拟合程度，不能证明机器人在闭环仿真中能够完成装盘。应按约定间隔导出保存完整的检查点，下载回本地并在相同的开发场景中实测执行效果，依据开发场景表现选择模型或决定早停，切勿根据最终测试场景反复调参。

下面以第 2,000 步检查点为例演示导出流程（仅作命令示范，不代表推荐最终模型）：

```bash
how-agentic run-gpu food -- python shared/export_policy.py --checkpoint /root/autodl-tmp/how-agentic-user/chapter09/results/cloud-01/checkpoint-002000 --processor /root/autodl-tmp/how-agentic-user/chapter09/models/smolvlm_processor --output /root/autodl-tmp/how-agentic-user/chapter09/results/policy-step002000
tar -czf /root/autodl-tmp/how-agentic-user/chapter09/results/policy-step002000.tar.gz -C /root/autodl-tmp/how-agentic-user/chapter09/results policy-step002000
```

通过 AutoDL 文件下载或 SFTP 将压缩包取回本地，解压到新建目录，确认目录内包含 `bundle.json`、`pretrained_model/`、`processor/` 和 `train-stats.json`。随后按[小食铺指南](../food_shop/README.md)启动模型服务，将 `--checkpoint`、`--processor` 与 `--stats` 分别指向包内对应路径，再按[闭环实验指南](../9-3_closed_loop/TEACHING.md)验证效果。对比多个检查点时应保留各自目录，不要覆盖当前正在使用的模型包。

导出包专用于推理，不包含优化器状态。如果后续还需继续训练，务必保留云端的原始检查点、数据划分、归一化参数与训练配置。关机或释放实例前请做好备份，并按平台说明确认数据盘上的环境与文件是否持久保留。

完整的训练原理与检查点选择方法见[实验 9-2 指南](../9-2_policy_learning/TEACHING.md)。
