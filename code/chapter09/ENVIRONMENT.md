# 环境准备

小食铺采用双进程架构：仿真进程负责渲染画面并执行动作，模型进程负责读取画面并预测动作，两者通过本机接口通信。这种拆分使训练用的 Python 环境无需同时承担图形渲染任务。

以下命令均从本章目录执行。下载文件统一存放在 `runtime/`，实验输出统一存放在 `results/`。

两个 `requirements` 文件均锁定了直接依赖，并分别读取 `constraints-sim.txt` 与 `constraints-train.txt` 以约束间接依赖。仿真约束对应已验收的 Windows 环境，训练约束对应 Linux/WSL2 训练环境，两套环境不可合并。

若计划使用 AutoDL，只需将训练与模型导出放在云端，接口回放、物理仿真与小食铺界面仍在本地运行，具体配置见 [AutoDL 训练指南](autodl/README.md)。云端路径复用同一套训练代码，目前仍待云端真实训练验收。下文经过完整验证的组合仍是 Windows 本地仿真配合 WSL2 模型环境。

如果只想先体验小食铺，需准备已训练模型与场景素材。其中模型下载后约占 1.12 GiB，场景素材约占 0.85 GiB，Python 环境与运行输出另需预留空间。

如果计划自行训练，还需额外下载约 0.85 GiB 的预训练权重与处理器，以及约 1.97 GiB 的示范任务数据。每个包含优化器状态的训练检查点约占 1.50 GiB，训练至默认上限时会保存十个检查点。计入环境、缓存与输出文件，建议为完整学习过程预留至少 40 GB 可用磁盘空间。

## 推荐配置

建议先确定计划完成哪些步骤，再准备相应硬件。下表给出为模型、渲染与桌面环境保留余量的配置建议，并非逐档实测所得的最低门槛。已有电脑可先运行文末的启动前检查，再决定是否需要调整设备。

| 学习内容 | 显卡与显存建议 | 系统内存 | CPU | 可用 SSD 空间 |
| --- | --- | --- | --- | --- |
| 示范回放：实验 9-1 | 支持 Vulkan 的独立显卡，8 GB 显存 | 16 GB | 4 核及以上 | 20 GB |
| 加载模型体验小食铺、运行实验 9-3 | 支持 CUDA 与原生 BF16 的 NVIDIA 显卡，16 GB 显存 | 32 GB | 8 核及以上 | 30 GB |
| 自己训练并完成三个实验 | 支持 CUDA 与原生 BF16 的 NVIDIA 显卡，24 GB 显存 | 32 GB，较充裕时可用 64 GB | 8 核及以上 | 60 GB |

完整训练已在单卡 24 GB 显存环境下验证通过，而回放与推理两档属于资源规划建议，尚未在对应容量显卡上逐一实测。需要注意，显存容量相同不代表软硬件兼容性一致：当前训练与推理代码依赖 CUDA 与原生 BF16（一种用于降低计算与存储开销的数值格式），需要显卡架构与软件栈同时支持。CPU、集成显卡、Apple 芯片或其他 GPU 后端均无法直接套用当前模型命令。

推荐采用 Windows 原生仿真与 WSL2 模型环境的组合，新装系统可选 Windows 11、WSL2 和 Ubuntu 22.04。两套 Python 环境均采用 3.10 版本，分别安装 `requirements.txt` 与 `requirements-train.txt`，切勿混装。模型环境固定使用 PyTorch 2.7.1 与 CUDA 12.6 安装包，显卡驱动须满足其版本要求。WSL 直接复用 Windows 宿主提供的显卡驱动，切勿在 WSL 内部另行安装 Linux 显卡驱动，配置规范见 [NVIDIA WSL 指南](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)。

显存紧张时，请将训练与模型推理分时运行：在训练保存检查点后先结束训练进程，再启动模型服务与仿真，不要将训练进程的显存占用视作日常运行小食铺的显存需求。SSD 空间需同时容纳下载缓存、检查点与录像，若保留多轮训练产物，应相应扩大预留空间。

## Windows：运行仿真

请准备 Python 3.10 与支持 Vulkan 的显卡驱动，在 PowerShell 中执行：

```powershell
py -3.10 -m venv .venv-sim
.\.venv-sim\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## WSL2：训练与推理

WSL2 是 Windows 内置的 Linux 运行环境。本章将模型训练与推理放在 WSL2 中执行，仿真画面仍由 Windows 程序渲染。若尚未安装，可先参考微软的 [WSL 安装说明](https://learn.microsoft.com/zh-cn/windows/wsl/install)部署 Ubuntu 22.04，并确认处于 WSL2 模式。

准备 Ubuntu 22.04、Python 3.10 与可供 WSL 调用的 NVIDIA 驱动。先在 WSL 中执行 `nvidia-smi` 确认显卡可见，再在 Linux 文件系统中创建虚拟环境：

```bash
sudo apt-get install python3.10-venv ffmpeg
python3.10 -m venv ~/.venvs/ch09-train
source ~/.venvs/ch09-train/bin/activate
python -m pip install -c constraints-train.txt torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu126
python -m pip install -r requirements-train.txt
```

Windows 中的 D 盘在 WSL 中通常挂载为 `/mnt/d/`。执行训练命令前请先切换到同一份本章目录。例如 Windows 路径为 `D:/book/code/chapter09` 时，在 WSL 中执行 `cd /mnt/d/book/code/chapter09`。

单卡 24 GB 显存下已验证的训练配置采用批量 16、梯度累积 2。训练进程的 PyTorch 峰值已分配显存约 6.11 GiB，若同时打开模型服务、仿真器与桌面应用还会额外增加占用。显存不足时，可先调小批量大小并同比例增大梯度累积步数，确保单次参数更新所使用的示范帧数（两者乘积）保持不变。

纯 Linux 主机也可运行训练与推理。若要在 Linux 上运行原生仿真，还必须配置可用的 Vulkan 图形环境。当前实测通过的是 Windows 原生渲染配合 WSL2 训练，不能仅凭 CUDA 可用就断定图形渲染正常。

## 先体验小食铺

在已激活仿真环境的 PowerShell 中，下载[小食铺 SmolVLA 模型](https://huggingface.co/jjyaoao/how-agentic-food-shop-smolvla)：

```powershell
python shared/resume_download.py --root runtime/policy --manifest shared/manifests/policy.json --source modelscope
```

上述命令通过 [ModelScope 国内镜像](https://modelscope.cn/models/jjyaoao/how-agentic-food-shop-smolvla)直连下载。若需从 Hugging Face 下载，将 `--source modelscope` 改为 `--source huggingface` 即可。两处下载源采用完全相同的文件校验值，`runtime/policy` 目录结构及后续启动命令均保持一致。预训练模型与示范数据同样支持该来源选项，仿真场景素材仍按后文步骤准备。

下载清单固定了 Hugging Face 提交版本，并逐一校验每个文件的大小与 SHA-256。网络中断后重新运行原命令即可续传，无需手动解压。完成后目录结构应如下：

```text
runtime/policy/
├── bundle.json
├── pretrained_model/
├── processor/
└── train-stats.json
```

接着在已激活仿真环境的 PowerShell 中下载机械臂模型与三类食物素材：

```powershell
python shared/fetch_assets.py --archive embodiments.zip --output runtime/assets --pattern "embodiments/aloha-agilex/*"
python shared/fetch_assets.py --archive objects.zip --output runtime/assets --pattern "objects/005_french-fries/*" --pattern "objects/006_hamburg/*" --pattern "objects/008_tray/*"
python shared/resume_download.py --root runtime/assets --manifest shared/manifests/assets.json --verify-only
```

以上命令通过分段读取压缩包仅提取所需文件，无需下载整个场景库。原始仓库中包含的其他任务与大量背景素材在本项目中均无需使用。

准备就绪后，即可按[小食铺指南](food_shop/README.md)启动模型服务与仿真界面，先观察一次装盘过程，再继续准备训练材料。

若本机连接出现短暂超时，客户端会使用相同输入与随机种子重试一次，并在收到模型响应后才执行动作。若等待响应超时或服务返回错误，程序会直接停止并保留现场结果，不会自动重新运行已经执行的动作。此时请先检查模型服务是否仍在运行，再决定后续操作。

## 准备实验材料

在已激活仿真环境的 PowerShell 中下载预训练权重与示范数据：

```powershell
python shared/resume_download.py --root runtime/models --manifest shared/manifests/models.json --source modelscope
python shared/resume_download.py --root runtime/data --manifest shared/manifests/data.json --source modelscope
```

下载器会自动校验文件大小与 SHA-256，中途中断时重复运行相同命令即可，仅缺失或校验不通过的文件会被重新下载。ModelScope 采用直连，如需通过代理访问 Hugging Face，可改为 `--source huggingface` 并附加 `--proxy` 指定代理地址。

实验 9-1 还需提取一段包含相机标定信息的原始示范：

```powershell
python shared/fetch_assets.py --archive dataset/place_burger_fries/demo_clean.zip --output runtime/source --pattern "place_burger_fries/aloha_agilex/data/episode_0000000.hdf5"
```

## 确认数据可以使用

切换到 WSL 的训练环境，执行数据核查与划分：

```bash
python shared/audit_data.py --root runtime/data --output runtime/prepared
```

该步骤会核对动作维度、帧序号与数值范围，按完整示范轨迹划分训练集、验证集与测试集，并仅基于训练集计算归一化参数。打开生成的 `runtime/prepared/initial-scenes.jpg`，可以直观了解示范数据中的食物外观与桌面布局。

准备完成后，请从[实验 9-1](9-1_robot_interface/README.md)开始。完整小食铺工作台的启动方式见[小食铺指南](food_shop/README.md)。

## 启动前逐项检查

先检查模型环境。在 WSL 中激活训练环境后运行：

```bash
python --version
python -m pip check
nvidia-smi
python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA runtime:', torch.version.cuda); assert torch.cuda.is_available(), 'CUDA unavailable'; print('VRAM GiB:', round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1)); assert torch.cuda.is_bf16_supported(including_emulation=False), 'Native BF16 unavailable'; print('CUDA / BF16: ready')"
```

确认 Python 为 3.10、依赖检查无冲突，且最后一行输出 `CUDA / BF16: ready`。这些检查仅确认运行基础条件，当前可用显存是否充裕仍须在实际加载模型时验证。BF16 支持检测接口见 [PyTorch 说明](https://docs.pytorch.org/docs/stable/generated/torch.cuda.is_bf16_supported.html)。

再在 PowerShell 中激活仿真环境并运行：

```powershell
python --version
python -m pip check
python -c "import sapien, numpy, h5py; print('Simulation imports: ready')"
```

随后运行[实验 9-1](9-1_robot_interface/README.md)。成功导入库并不代表图形渲染正常，必须实际看到三张初始相机画面和回放结束后的画面，并确认接口检查全部通过，再继续接入模型。

模型服务启动后，在运行仿真的 PowerShell 终端中测试连通性：

```powershell
Invoke-RestMethod http://127.0.0.1:18790/health | Select-Object ready, action_dim, chunk_size
```

正常响应应返回 `ready=True`、`action_dim=14` 和 `chunk_size=50`。确认 Windows 端能够正常访问模型服务后，再启动一次装盘任务，检查画面、机械臂动作与完成判断是否同步更新。

| 遇到的问题 | 先检查什么 |
| --- | --- |
| CUDA 不可用或 BF16 检查失败 | 是否进入 WSL 的正确虚拟环境，是否安装 CUDA 版 PyTorch，显卡与驱动是否支持所需功能 |
| 导入成功，但仿真黑屏或无法创建相机 | Windows 显卡驱动和 Vulkan 渲染，CUDA 检查通过不能替代图形检查 |
| 模型加载或训练时显存不足 | 先关闭其他 GPU 程序，避免训练与推理并行，训练再按需减小批量 |
| 无法访问模型服务 | 服务是否已就绪、端口是否一致，以及 Windows 与 WSL 的本机通信和防火墙设置 |
| 模型或素材缺失 | 下载清单校验是否通过，命令是否从 `chapter09` 执行，目录是否与启动参数一致 |

建议全部环境检查通过后再启动长时间训练。每当更换依赖版本、显卡驱动或仿真配置后，都应重新运行一次接口回放与模型装盘，确认观察输入与机械臂动作仍然准确衔接。
