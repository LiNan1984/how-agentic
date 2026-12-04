<div align='center'>
  <img src="./docs/assets/site/How-Agentic.png" alt="how-agentic Banner" width="100%">
  <h1>how-agentic</h1>
  <h3>🐋 《从零开始设计智能体》</h3>
  <p><em>从基本概念到系统设计与研究，从上下文组织到环境交互，理解并设计能够行动的智能体</em></p>
  <img src="https://img.shields.io/github/stars/jjyaoao/how-agentic?style=flat&logo=github" alt="GitHub stars"/>
  <img src="https://img.shields.io/github/forks/jjyaoao/how-agentic?style=flat&logo=github" alt="GitHub forks"/>
  <img src="https://img.shields.io/badge/language-Chinese-brightgreen?style=flat" alt="Language"/>
  <a href="https://github.com/jjyaoao/how-agentic"><img src="https://img.shields.io/badge/GitHub-Project-blue?style=flat&logo=github" alt="GitHub Project"></a>
</div>


## 🎯 项目介绍

> <em>很多小伙伴在看完 Datawhale 开源项目：[Hello-Agents 从零开始构建智能体](https://github.com/datawhalechina/hello-agents) 后，感觉意犹未尽，想要深入了解智能体为什么能够行动，以及有哪些值得继续探索的研究方向。how-agentic 希望帮助大家对智能体的理解更进一步。</em>

&emsp;&emsp;当我们谈论 Agent 时，除了学习如何使用框架，还会遇到更深一层的问题：一次模型调用怎样成为持续运行的系统？上下文、记忆和工具分别承担什么职责？一个看似有效的方法，在不同任务中是否仍然成立？为此，我们将 <strong>how-agentic：《从零开始设计智能体》</strong> 组织为一本理论与实战并重的学习手册，覆盖从基本概念到专题研究的核心路径。

&emsp;&emsp;我们相信，<strong>最好的学习方式就是动手实践</strong>。配套代码与正文分别组织，让你能够核查真实输入、运行过程与结果，并在既有基线上设计自己的对照。希望这个项目能成为你探索智能体的起点，帮助你从智能体系统的“使用者”，逐步走向“设计者”与“研究者”。

## 📚 快速开始

> **项目维护者**：[陈思州](https://github.com/jjyaoao) (Datawhale 成员) <a href="https://www.xiaohongshu.com/user/profile/67b9cc34000000000e013517" target="_blank"><img alt="Static Badge" src="https://img.shields.io/badge/Rednote-小红书-e93c49"></a>

[在线阅读](https://datawhalechina.github.io/how-agentic/) · [阅读前言](docs/zh/preface.md) · [进入第 1 章](docs/zh/part01/chapter01.md) · [下篇导读](docs/zh/part02/introduction.md) · [配套代码](docs/zh/guide/code.md)

中文正文与配套代码持续完善，英文版将在中文版定稿后统一翻译。也可以下载仓库，按[本地阅读说明](tools/README.md)启动阅读网站。

### ✨ 你将收获什么？

- 📖 <strong>从零理解智能体</strong>：从基本术语开始，建立核心概念之间的联系。
- 🧠 <strong>理解系统机制</strong>：看清上下文、记忆、工具与运行控制如何共同影响行动。
- 🛠️ <strong>亲手验证做法</strong>：通过配套实验检查输入、状态、执行结果与失败原因。
- 🔬 <strong>定位科研方向</strong>：从方法比较与实验梳理中发现值得继续研究的问题。
- 💡 <strong>形成自己的设计</strong>：理解不同方案的适用条件，在已有基线上开展修改与验证。

## 📖 内容导航

<strong>上篇建立共同基础，下篇提供独立的专题路线。</strong>上篇系统讲解与智能体有关的基础知识，并配套可动手操作的小实验，帮助读者在实践中理解系统设计与取舍。下篇围绕智能体记忆、多智能体协作、自进化智能体、Agentic RL、具身智能体与 Agent Infra 六个专题展开，结合完整主题项目与分阶段拆解实验，帮助读者在建立整体认识的基础上，按兴趣独立切入并深入实践。

<details open>
<summary><strong>上篇：智能体基础（第 1–4 章 · 旅行助手递进实现）</strong></summary>

前四章建议按顺序阅读，在同一个旅行助手代码上逐步增加工具组织、上下文管理、知识检索与记忆能力。

| 章节 | 核心内容 | 配套实践 |
| --- | --- | --- |
| [第 1 章 认识智能体](docs/zh/part01/chapter01.md) | 拆解模型、工具与反馈如何组成持续运行的行动循环 | [旅行助手起步](code/chapter01/README.md) |
| [第 2 章 工具与执行](docs/zh/part01/chapter02.md) | 统一工具登记与版本校验，接入 MCP 外部服务与 Agent Skills | [工具与插件](code/chapter02/README.md) |
| [第 3 章 理解上下文](docs/zh/part01/chapter03.md) | 设计多轮状态、输入预算、压缩回读，并剖析 KV 与前缀缓存复用 | [上下文管理](code/chapter03/README.md) |
| [第 4 章 知识与记忆](docs/zh/part01/chapter04.md) | 结合混合检索重排与跨会话偏好记忆，让回答有据可查并持续生效 | [检索与记忆](code/chapter04/README.md) |

</details>

<details open>
<summary><strong>下篇：专题设计与实践（第 5–10 章 · 主题项目与拆解实验）</strong></summary>

掌握共同基础后，可以按兴趣任选一章切入。阅读与实践建议见[下篇导读](docs/zh/part02/introduction.md)。

| 章节 | 核心内容 | 主题项目 |
| --- | --- | --- |
| [第 5 章 智能体记忆](docs/zh/part02/chapter05.md) | 打造具备长期记忆的 Personal Agent，实现时间版本管理、原文回读与小模型记忆整理微调 | [Feya 个人助手](code/chapter05/README.md) |
| [第 6 章 多智能体协作](docs/zh/part02/chapter06.md) | 编排分镜、制作、审阅与声音成员，构建自动创作与剪辑短片的协作流程 | [咕铛的厨房](code/chapter06/README.md) |
| [第 7 章 自进化智能体](docs/zh/part02/chapter07.md) | 实现可交互的智能体小镇小游戏，让智能体在与居民交互和筹备活动中沉淀经验并持续演化技能 | [灯火小镇](code/chapter07/README.md) |
| [第 8 章 Agentic RL](docs/zh/part02/chapter08.md) | 从计算器 GRPO 闭环到模拟退货环境，用交互轨迹与 GiGPO 直接训练决策策略 | [计算器与退货任务](code/chapter08/README.md) |
| [第 9 章 具身智能体](docs/zh/part02/chapter09.md) | 借助 VLA 驱动仿真双臂机器人完成套餐装盘，实践多视角感知、示范学习与闭环控制 | [机器人小食铺](code/chapter09/README.md) |
| [第 10 章 Agent Infra](docs/zh/part02/chapter10.md) | 拆解浏览器可见的沙盒电脑，实现执行隔离、断点恢复、并发调度与预算控制 | [Agent 工作台](code/chapter10/README.md) |

</details>

### 配套代码与实验

本项目将正文与配套代码分离组织，方便按章节按需准备环境与运行实验。

- **代码与实验入口**：前往[配套代码页](docs/zh/guide/code.md)查看各章环境要求与项目入口。上篇第 1 至 4 章沿同一个旅行助手逐步扩展能力，下篇第 5 至 10 章提供独立主题项目与分阶段拆解实验。
- **共用实验材料**：按 [`resources/下载与放置.md`](resources/下载与放置.md) 统一下载解压一次，即可供多章实验共用，无需修改代码路径。
- **AutoDL 配套镜像**：[AutoDL 公共镜像（待补充）](#)（面向需要 GPU 或完整依赖的章节，预置 CPU/API 环境、第 5、8、9 章 GPU 环境与共用材料。具体覆盖范围与使用步骤见[AutoDL 环境说明](deployment/autodl/README.md)）。
- **实验说明边界**：各章的实测结果、运行条件与适用限制均在对应实验文档中单独说明，本地也可按指南独立配置运行。

### PDF 版本下载

  ***本 How-Agentic PDF 教程完全开源免费。为防止各类营销号加水印后贩卖给多智能体系统初学者，我们特地在 PDF 文件中预先添加了不影响阅读的 Datawhale 开源标志水印，敬请谅解～***

> *How-Agentic PDF : [https://github.com/datawhalechina/how-agentic/releases/tag/V1.0.0](https://github.com/datawhalechina/how-agentic/releases/tag/V1.0.0)*
>
> *How-Agentic PDF 国内下载地址 : [https://www.datawhale.cn/learn/summary/xxx](https://www.datawhale.cn/learn/summary/xxx)*

## 💡 如何学习

&emsp;&emsp;本项目兼顾原理讲解与工程实践。零基础读者可以从上篇第 1 章开始，不必预先熟悉某个框架。已经做过智能体应用的读者，可以结合目录直接查阅具体机制。希望进入科研的高年级本科生、研究生和开发者，则可以在掌握共同基础后选择下篇的某一条路线深入研读。

&emsp;&emsp;如果你已经学习过 [Hello-Agents](https://github.com/datawhalechina/hello-agents)，可以带着已有的开发经验来阅读本书，进一步剖析系统的行为机制与设计取舍。这是有帮助的学习背景，但并非阅读本书的前置要求。

整体学习路径分为两部分。

- <strong>上篇：智能体基础。</strong> 按“智能体 → 工具与执行 → 上下文 → 知识与记忆”的顺序阅读，结合每章案例理解各部分如何配合。
- <strong>下篇：专题设计与实践。</strong> 按兴趣阅读独立专题，核对论文的方法、对照与限制，再从配套基线出发设计自己的实验。

&emsp;&emsp;动手实践时，建议先运行当前章节的主案例，再每次修改一个条件，比较输入、工具执行与回答发生了什么变化。各实验均会说明所需的编程基础、模型服务与硬件条件，按当前任务准备即可。遇到问题时，欢迎在 issue 中附上复现步骤以及去除密钥后的错误信息。

## 🌱 未来的社区共创

项目主体完成后，计划支持两种内容共创：为尚未覆盖的智能体研究方向编写新章节，以及围绕已有路线撰写研究专题，介绍自己的工作或带领读者复现相关方法。主章串起发展脉络，专题深入机制与实验，新增内容可以独立接入。

下篇导读[从设计智能体到研究智能体](docs/zh/part02/introduction.md)介绍了学习方式与未来共创规划，提交勘误与改进建议可参考[贡献说明](CONTRIBUTING.md)。

## 🙏 贡献者

- [陈思州-项目负责人](https://github.com/jjyaoao) (Datawhale 成员) <a href="https://www.xiaohongshu.com/user/profile/67b9cc34000000000e013517" target="_blank"><img alt="Static Badge" src="https://img.shields.io/badge/Rednote-小红书-e93c49"></a>



### 特别感谢
- 感谢 [@Sm1les](https://github.com/Sm1les)，[@Kichi](https://github.com/isaacahahah) 对本项目的帮助与支持
- 教程中可能会存在各种问题，欢迎各位学习者在 issue 批评指正~
- 感谢所有为本项目做出贡献的开发者们 ❤️

---

## 🎓 引用

如果 how-agentic 对您的研究或工作有所帮助，欢迎引用：

```bibtex
@misc{how_agentic2026,
  title  = {how-agentic: Designing an AI Agent from Scratch},
  author = {Sizhou Chen},
  year   = {2026},
  url    = {https://github.com/jjyaoao/how-agentic},
  note   = {GitHub repository}
}
```


## 📜 开源协议

本作品采用<a rel="license" href="http://creativecommons.org/licenses/by-nc-sa/4.0/">知识共享署名-非商业性使用-相同方式共享 4.0 国际许可协议</a>进行许可。

---

<div align="center">
  <p><strong>🐋 how-agentic - 从零开始设计智能体</strong></p>
  <p><em>Designing an AI Agent from Scratch · From Fundamentals to Agent Design and Research</em></p>
</div>
