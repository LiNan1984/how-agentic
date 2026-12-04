# 环境准备

所需外置材料与存放位置见[本章材料准备](MATERIALS.md)，解压统一资源包后即可继续。

本章涉及两类运行环境：退货环境实验仅需 Python 3.12 标准库，而模型训练与评价需要 Linux、NVIDIA GPU 以及各自独立的训练依赖。切勿将计算器实验与 GiGPO 实验的依赖安装到同一个虚拟环境中。

## 选择学习路径

| 路径 | 所需材料 | 是否使用 GPU |
| --- | --- | --- |
| 操作退货环境、检查业务约束 | 随附代码与合成订单 | 否 |
| 阅读参考曲线和逐题结果 | 曲线在 `results/reference/`，逐题记录见[材料准备](MATERIALS.md) | 否 |
| 训练计算器 | 计算器环境、固定数据、Qwen2.5-1.5B-Instruct | 是 |
| 训练退货策略 | GiGPO 环境、固定数据、Qwen3-4B-Instruct-2507 | 是 |
| 导出所选检查点 | 对应环境、自己训练的完整检查点 | CPU，需预留足够内存和磁盘 |

参考训练与测试在单卡 H20 96 GB、16 vCPU、150 GB 内存的机器上完成，两项训练串行执行。该配置为已验证的运行条件，并非所有显卡的最低要求。如果需要保存多个完整检查点与导出模型，建议预留至少 150 GB 可用磁盘空间。

## 训练环境

使用教程配套 AutoDL 镜像时，可直接恢复固定环境，无需自行编译 FlashAttention。在教程根目录按需执行：

```bash
how-agentic install-gpu calculator
how-agentic check-gpu calculator
how-agentic run-gpu calculator -- python 8-1_calculator_grpo/run.py --help

how-agentic install-gpu gigpo
how-agentic check-gpu gigpo
how-agentic run-gpu gigpo -- python 8-3_returns_gigpo/run.py --help
```

`install-gpu` 仅负责下载和恢复环境，`check-gpu` 则需要已分配显卡的实例。后续训练、评价与导出的参数仍按实验指南填写。两套环境可以同时保留，实际训练应串行运行。首次使用镜像的材料、模型下载与 API 配置见 [AutoDL 开始使用](../../deployment/autodl/开始使用.md)。下面的安装说明适用于自行准备 Linux 环境。

| 组件 | 计算器 | 退货 GiGPO |
| --- | --- | --- |
| Python | 3.12 | 3.12 |
| PyTorch | 2.9.0，CUDA 13.0 | 2.8.0，CUDA 12.8 |
| vLLM | 0.12.0 | 0.11.0 |
| Transformers | 4.57.6 | 4.57.3 |
| 训练实现 | Agent Lightning + verl | verl-agent 的原生 GiGPO |

完整的已安装包版本清单分别保存在 `shared/training/environment/calculator-installed.json` 与 `gigpo-installed.json` 中。它们用于核对环境一致性，并非可直接传入 pip 的通用锁文件。使用 CUDA 13.0 时必须匹配相应的宿主显卡驱动，不能仅凭 AutoDL 镜像名称中的 CUDA 版本判断。

计算器安装脚本通过 `training-constraints.txt` 加载 `constraints-calculator.txt`，将 GPU 安装阶段的依赖锁定在参考版本。GiGPO 则采用 `requirements-gigpo.txt`，对构建工具与 PyTorch 版本同样施加约束。两套环境分别维持独立的 CUDA 与 PyTorch 组合，不可混用。

如果本机已有配套环境，可通过 `--python` 参数指定对应解释器。若需自行配置，在本章目录下分别执行：

```bash
# 计算器：需要 uv 与匹配 CUDA 13.0 的宿主驱动
bash shared/training/calc/setup.sh --gpu

# GiGPO：先预览，再创建独立环境；不会开始训练
bash shared/training/environment/setup_gigpo.sh --plan
bash shared/training/environment/setup_gigpo.sh --install
```

GiGPO 环境默认创建在 `~/autodl-tmp/envs/ch08-gigpo`。可通过 `CH08_PYTHON` 指定 Python 3.12 路径，通过 `CH08_GIGPO_ENV` 指定新环境目录。脚本不会覆盖已有环境，若需检查既有环境可使用 `--check`。安装过程要求系统具备可用的 NVIDIA 驱动以及终端可直接调用的 CUDA 编译器 `nvcc`。当 FlashAttention 缺少匹配的预编译包时会从源码编译，耗时可能较长。切勿直接安装上游旧版 `requirements` 覆盖这套固定配置。

训练与测试流程已具备完整运行记录，新增安装入口在干净实例上的验收范围见[环境验证说明](../../deployment/autodl/VALIDATION.md)。安装脚本通过语法检查并不等同于跨机器环境安装已全部验证通过。

## 模型与数据

模型清单记录在 `shared/training/models.required.json` 中，每个仓库均锁定至具体提交版本。请使用以下下载入口获取完整模型目录，以保留配置文件、分词器与许可证，随后将本地目录路径传给 `--model`，不要混用其他版本的分词器：

```bash
# 从 ModelScope 官方仓库下载经过校验的固定版本
python shared/download_models.py calculator --source modelscope --output /root/autodl-tmp/models/calculator-base
python shared/download_models.py returns --source modelscope --output /root/autodl-tmp/models/returns-base
```

如果下载因网络波动中断，重新执行原命令即可续传。国内镜像的固定提交与逐文件 SHA-256 保存在 `code/base_model_mirrors.json`，已与参考训练使用的底模核对。需要使用 Hugging Face 时，将 `--source modelscope` 改为 `--source huggingface`，并在对应环境中安装 `huggingface_hub`。请勿让不同模型共用同一存放目录。

| 模型 | 仓库 | 用途 |
| --- | --- | --- |
| Qwen2.5-1.5B-Instruct | `Qwen/Qwen2.5-1.5B-Instruct` | 计算器训练的起点 |
| Qwen3-4B-Instruct-2507 | `Qwen/Qwen3-4B-Instruct-2507` | 退货训练的起点 |

请先按[材料准备](MATERIALS.md)解压全书资源包。训练数据与固定划分位于项目根目录下的 `resources/chapter08/datasets/`，程序会自动读取该路径。其中计算器数据集包含 7,351 道训练题、256 道开发题与 512 道测试题，退货数据集包含 3,072 个训练案例、192 个开发案例与 384 个测试案例。退货数据由 `returns-v3/prepare_data.py` 生成，生成规则与三类业务分支均可直接查阅。若修改任务设定，应另存新数据集，不要覆盖本章的固定划分。

训练脚本仅读取本地模型目录，不会在运行中自动下载权重或调用付费模型 API。如果显存、磁盘或数据准备不足，请先停止并排查，不要在缺失文件的状态下反复重启训练。

## 直接评价已训练模型

你也可以先下载并评价教材选出的已训练模型，再决定是否自行从头训练。公开发布的模型为[计算器 GRPO（第 64 步）](https://huggingface.co/jjyaoao/how-agentic-calculator-grpo)和[退货 GiGPO（第 16 步）](https://huggingface.co/jjyaoao/how-agentic-returns-gigpo)。两者均为完整推理权重，大小分别约 3.57 GB 与 8.84 GB，不包含继续训练所需的优化器状态。

在本章目录执行以下命令即可通过 ModelScope 国内镜像下载，无需登录或额外安装下载库：

```bash
python shared/download_models.py calculator --trained --source modelscope --output runtime/models/calculator-trained
python shared/download_models.py returns --trained --source modelscope --output runtime/models/returns-trained
```

国内镜像页面为[计算器 GRPO](https://modelscope.cn/models/jjyaoao/how-agentic-calculator-grpo)和[退货 GiGPO](https://modelscope.cn/models/jjyaoao/how-agentic-returns-gigpo)。将 `--source modelscope` 改为 `--source huggingface` 即可切换至原下载源。两处来源的文件具备完全相同的 SHA-256 校验值，下载目录与后续命令保持不变。

`shared/trained_models.json` 固定了模型提交版本与文件校验值。下载完成后，可分别按[计算器指南](8-1_calculator_grpo/TEACHING.md#直接检查已训练模型)和[退货指南](8-3_returns_gigpo/TEACHING.md#直接检查已训练模型)在各自对应的 GPU 环境中运行评价。推理权重目录直接传入 `--model` 参数，而 `--checkpoint` 参数仅适用于训练程序保存的原生检查点，不可指向这两个推理目录。

## 启动前检查

在对应的训练环境中运行以下命令核对依赖与显卡状态：

```bash
python -c "import torch; print(torch.__version__, torch.version.cuda); print(torch.cuda.is_available())"
python -c "import vllm, transformers; print(vllm.__version__, transformers.__version__)"
nvidia-smi
```

在 GiGPO 环境中，还可以执行 `python shared/training/environment/check_gigpo.py --gpu`，通过一次小型注意力计算校验 GPU 内核与参考实现的结果一致性。该检查不会加载策略模型，也不会启动训练。

请先核对版本信息，再按实验指南预览运行命令。依赖能够成功导入仅表示环境安装无语法报错，而真正的训练可用性还须经过轨迹采集、梯度更新、开发评价以及检查点保存与重载的完整检验。

所有执行入口均要求指定新的输出目录。训练任务最长运行六小时，模型评价最长运行两小时。如果中途发生中断，已产生的输出会保留在目录中，请先排查停止位置再安排下一次运行。两个实验共用同一把 GPU 锁，以防止误操作同时启动并行训练。
