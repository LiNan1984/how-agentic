# 教程配套 AutoDL 环境

- **公共镜像入口**：[AutoDL 公共镜像（待补充）](#)

配套镜像提供固定版本的 Python、按实验隔离的虚拟环境、教程源码与共用材料。进入 `/root/how-agentic` 后，可按[开始使用](开始使用.md)选择实验、准备材料并启动运行。公共镜像目前仍待新实例验收与发布，具体核查范围见[环境验证说明](VALIDATION.md)。

镜像只保留实验代码、运行指南、环境配置和配套资源，不收录教材正文及阅读网站。最新正文请在 [GitHub 教材仓库](https://github.com/datawhalechina/how-agentic)阅读。

## 选择学习内容

| 内容 | 学习入口 | 所需条件 |
| --- | --- | --- |
| 旅行助手与工具、上下文、检索和记忆实验 | [第 1 章](../../code/chapter01/README.md)、[第 2 章](../../code/chapter02/README.md)、[第 3 章](../../code/chapter03/README.md)、[第 4 章](../../code/chapter04/README.md) | 本地实验使用 CPU，助手按需连接模型、搜索与地图服务 |
| Feya、短片工作台、灯火小镇 | [第 5 章](../../code/chapter05/README.md)、[第 6 章](../../code/chapter06/README.md)、[第 7 章](../../code/chapter07/README.md) | 需要模型 API，短片的图片与视频服务另行配置 |
| 记忆整理模型 | [实验 5-5](../../code/chapter05/5-5_memory_writer/README.md) | 独立 `writer` GPU 环境、底模与训练材料 |
| 计算器 GRPO 与退货 GiGPO | [第 8 章](../../code/chapter08/README.md) | 独立 `calculator`、`gigpo` GPU 环境，退货环境检查仅需 CPU |
| 机器人模型训练、离线验证与导出 | [第 9 章云端指南](../../code/chapter09/autodl/README.md) | 独立 `food` GPU 环境、预训练模型与示范数据 |

本镜像不安装 Docker，不提供第 10 章沙盒运行环境，也不包含第 9 章物理仿真与交互渲染环境。相关源码仍完整保留，便于对照在线正文查看实现，完整运行条件见各章环境指南。

## 环境与材料

CPU 与 API 环境以及小型分词器、检索模型已预置在系统盘中。四套 GPU 环境的固定压缩包也已预置，按需直接解压到数据盘，无需再次下载。大模型与大型示范数据仍按实验从 ModelScope 下载，采用固定版本与 SHA-256 校验，无需配置下载平台的 Token。

训练实验可先在无卡模式执行 `how-agentic prepare 5-5`（其他实验编号为 `8-1`、`8-3`、`9-2`），一次准备对应环境、模型和训练输入。加 `--plan` 可先查看空间预算；准备完成后再开 GPU，执行对应的 `check-gpu`。系统盘预置包保留供重复使用，缺包时临时下载的归档则在恢复成功后清理。模型和个人结果保留。独立的 `install-gpu` 与 `models` 命令仍可分别使用，所有准备命令都不会启动训练。

共用资源存放在教程根目录下的 `resources/` 中，与 `code/` 并列。请先运行 `how-agentic materials` 校验文件完整性，再按对应章节指南操作。下载来源与手动放置方法见[全书材料准备](../../code/MATERIALS.md)。

不同实验的环境相互独立保留。请勿在已配置好的环境中直接批量升级依赖，如需尝试新版本，应另建虚拟环境并保留原有配置作为对照。

## 填写 API 配置

运行 `how-agentic configure`，按终端提示填写模型地址、模型 ID 与密钥。搜索、地图及媒体服务可按需填写，暂不使用的服务可直接跳过。配置保存在当前用户的 `~/.config/how-agentic/api.json` 中，启动项目时通过 `how-agentic run --api` 注入程序，无需逐章重复编写 `.env`。

高德 Web 服务 Key 的申请流程见[地图服务配置](../../code/chapter02/travel_assistant/地图服务配置.md)。第 6 章的文字模型与图片、视频服务分开配置，详见[短片工作台 API 配置](../../code/chapter06/film_studio/API_SETUP.md)。填写配置本身不会发起任何模型请求。

## 检查与保存

在教程根目录执行 `python deployment/autodl/doctor.py` 可以检查磁盘空间、显卡状态与系统工具，该命令不安装软件，也不启动训练。运行 GPU 实验前，还须执行 `how-agentic check-gpu <环境名>`，再按实验指南核对模型与任务结果。

个人运行结果建议存放在 `/root/autodl-tmp/how-agentic-user/`。推理模型与完整训练检查点用途不同：前者用于体验或部署推理，后者才可用于恢复训练。释放实例前，请务必将需要留存的检查点、数据划分、训练配置和评价结果备份到实例之外。

AutoDL 的系统盘镜像不包含数据盘 `/root/autodl-tmp` 中的内容。新实例可通过准备脚本从预置包恢复环境并下载模型，但个人训练结果必须另行备份。平台规则见 [AutoDL 镜像说明](https://www.autodl.com/docs/image/)。
