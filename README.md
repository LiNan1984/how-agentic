<div align='center'>
  <img src="./docs/assets/site/How-Agentic.png" alt="How-Agentic Banner" width="100%">
  <h1>How-Agentic</h1>
  <h3>🐋 《从零开始设计智能体》</h3>
  <p><em>从基本概念到系统构建，从上下文组织到环境交互，理解并设计能够行动的智能体</em></p>
  <img src="https://img.shields.io/github/stars/jjyaoao/how-agentic?style=flat&logo=github" alt="GitHub stars"/>
  <img src="https://img.shields.io/github/forks/jjyaoao/how-agentic?style=flat&logo=github" alt="GitHub forks"/>
  <img src="https://img.shields.io/badge/language-Chinese-brightgreen?style=flat" alt="Language"/>
  <a href="https://github.com/jjyaoao/how-agentic"><img src="https://img.shields.io/badge/GitHub-Project-blue?style=flat&logo=github" alt="GitHub Project"></a>
</div>


## 🎯 项目介绍

> <em>很多小伙伴在看完 Datawhale 开源项目：[Hello-Agents 从零开始构建智能体](https://github.com/datawhalechina/hello-agents) 后，感觉意犹未尽，想要深入了解智能体为什么能够行动，以及有哪些值得继续探索的研究方向。How-Agentic 希望帮助大家对智能体的理解更进一步。</em>

&emsp;&emsp;2025 年被称为“Agent 元年”，而 2026 年已经迸发出许多与智能体相关的应用。与此同时，借助 AI 工具学习已经是最便捷、高效的途径。既然如此，现在再写一本教程的意义在哪里？

&emsp;&emsp;此前，[Hello-Agents](https://github.com/datawhalechina/hello-agents) 系统梳理了 2025 年的智能体核心知识，2026 年 5 月发布的 [Agent Learning Hub](https://github.com/datawhalechina/Agent-Learning-Hub) 则整理了一份精炼的学习路线与开源项目索引。顺着这条脉络，我们希望在 How-Agentic 中把 2026 年的新知识点与代表性应用继续补齐并讲解清楚。

&emsp;&emsp;因此，我更愿意把 <strong>How-Agentic：《从零开始设计智能体》</strong> 称为一本<strong>学习手册</strong>。它用简洁的语言梳理清晰的学习路线，保持较强的可操作性，并在下篇拆解几个当下热门的智能体应用的制作方法与核心知识点。学习过程中，我们也<strong>强烈建议大家配合 AI 工具边学边做</strong>。

## 📚 快速开始

> **项目维护者**：陈思州（Datawhale 成员 · [GitHub](https://github.com/jjyaoao) · [小红书](https://www.xiaohongshu.com/user/profile/67b9cc34000000000e013517)）

可直接前往[在线阅读](https://datawhalechina.github.io/how-agentic/)浏览全书，也可以下载仓库后按[本地阅读说明](tools/README.md)启动阅读网站。

## 📖 内容导航

<strong>上篇建立共同基础，下篇提供独立的专题路线。</strong>上篇系统讲解与智能体有关的基础知识，并配套可动手操作的小实验，帮助读者在实践中理解系统设计与取舍。下篇围绕智能体记忆、多智能体协作、自进化智能体、Agentic RL、具身智能体与 Agent Infra 六个专题展开，结合完整主题项目与分阶段拆解实验，帮助读者在建立整体认识的基础上，按兴趣独立切入并深入实践。

<details open>
<summary><strong>上篇：智能体基础</strong></summary>

前四章建议按顺序阅读，在同一个旅行助手代码上逐步增加工具组织、上下文管理、知识检索与记忆能力。

| 章节 | 核心内容 | 配套实践 |
| --- | --- | --- |
| [第⁠ ⁠1⁠ ⁠章⁠ ⁠认⁠识⁠智⁠能⁠体](docs/zh/part01/chapter01.md) | 拆解模型、工具与反馈如何组成持续运行的 Agent Loop，从零实现旅行助手并区分工作流与智能体 | [旅⁠行⁠助⁠手⁠起⁠步](code/chapter01/README.md) |
| [第⁠ ⁠2⁠ ⁠章⁠ ⁠工⁠具⁠与⁠执⁠行](docs/zh/part01/chapter02.md) | 设计 Agent Harness 与容错恢复，完成本地工具、MCP 与 Skills 等基建接入并按需加载 | [工⁠具⁠与⁠插⁠件](code/chapter02/README.md) |
| [第⁠ ⁠3⁠ ⁠章⁠ ⁠理⁠解⁠上⁠下⁠文](docs/zh/part01/chapter03.md) | 实现多轮任务状态、输入预算与压缩回读等上下文管理，并剖析 KV 与前缀缓存复用机制 | [上⁠下⁠文⁠管⁠理](code/chapter03/README.md) |
| [第⁠ ⁠4⁠ ⁠章⁠ ⁠知⁠识⁠与⁠记⁠忆](docs/zh/part01/chapter04.md) | 结合 RAG 混合检索重排与跨会话偏好 Memory，兼顾依据溯源与偏好更新，让回答有据可查 | [检⁠索⁠与⁠记⁠忆](code/chapter04/README.md) |

</details>

<details open>
<summary><strong>下篇：专题设计与实践</strong></summary>

掌握共同基础后，可以按兴趣任选一章切入。阅读与实践建议见[下篇导读](docs/zh/part02/introduction.md)。

| 章节 | 核心内容 | 主题项目 |
| --- | --- | --- |
| [第⁠ ⁠5⁠ ⁠章⁠ ⁠智⁠能⁠体⁠记⁠忆](docs/zh/part02/chapter05.md) | 打造具备长期记忆的 Personal Agent，实现时间版本管理、原文回读与小模型记忆整理微调 | [F⁠e⁠y⁠a⁠ ⁠个⁠人⁠助⁠手](code/chapter05/README.md) |
| [第⁠ ⁠6⁠ ⁠章⁠ ⁠多⁠智⁠能⁠体⁠协⁠作](docs/zh/part02/chapter06.md) | 编排分镜、制作、审阅与声音成员，构建自动创作与剪辑短片的协作流程 | [咕⁠铛⁠的⁠厨⁠房](code/chapter06/README.md) |
| [第⁠ ⁠7⁠ ⁠章⁠ ⁠自⁠进⁠化⁠智⁠能⁠体](docs/zh/part02/chapter07.md) | 实现可交互的智能体小镇小游戏，让智能体在与居民交互和筹备活动中沉淀经验并持续演化技能 | [灯⁠火⁠小⁠镇](code/chapter07/README.md) |
| [第⁠ ⁠8⁠ ⁠章⁠ ⁠A⁠g⁠e⁠n⁠t⁠i⁠c⁠ ⁠R⁠L](docs/zh/part02/chapter08.md) | 从计算器 GRPO 闭环到模拟退货环境，用交互轨迹与 GiGPO 直接训练决策策略 | [电⁠商⁠售⁠后⁠助⁠手](code/chapter08/README.md) |
| [第⁠ ⁠9⁠ ⁠章⁠ ⁠具⁠身⁠智⁠能⁠体](docs/zh/part02/chapter09.md) | 借助 VLA 驱动仿真双臂机器人完成套餐装盘，实践多视角感知、示范学习与闭环控制 | [机⁠器⁠人⁠小⁠食⁠铺](code/chapter09/README.md) |
| [第⁠ ⁠1⁠0⁠ ⁠章⁠ ⁠A⁠g⁠e⁠n⁠t⁠ ⁠I⁠n⁠f⁠r⁠a](docs/zh/part02/chapter10.md) | 拆解浏览器可见的沙盒电脑，实现执行隔离、断点恢复、并发调度与预算控制 | [A⁠g⁠e⁠n⁠t⁠ ⁠工⁠作⁠台](code/chapter10/README.md) |

</details>

### 配套代码与实验

本项目将正文与配套代码分离组织，各章均可按需单独配置环境并运行，完整说明见[配套代码页](docs/zh/guide/code.md)。

- **本地运行**：进入对应章节目录，按 `README.md` 配置环境即可。若章节需要外部素材与数据，按 [`resources/下载与放置.md`](resources/下载与放置.md) 下载放置一次资源包，供多章共用。
- **云端运行（推荐 GPU 章节）**：可直接使用 [AutoDL 公共镜像（待补充）](#)，已预置 CPU/API 环境、第 5、8、9 章 GPU 环境及共用资源包，使用步骤见[AutoDL 环境说明](deployment/autodl/README.md)。

### PDF 版本下载

  ***本 How-Agentic PDF 教程完全开源免费。为防止各类营销号加水印后贩卖给多智能体系统初学者，我们特地在 PDF 文件中预先添加了不影响阅读的 Datawhale 开源标志水印，敬请谅解～***

> *How-Agentic PDF : [https://github.com/datawhalechina/how-agentic/releases/tag/V1.0.0](https://github.com/datawhalechina/how-agentic/releases/tag/V1.0.0)*
>
> *How-Agentic PDF 国内下载地址 : [https://www.datawhale.cn/learn/summary/xxx](https://www.datawhale.cn/learn/summary/xxx)*

## 💡 如何学习

### 适合哪些读者

- **在校学生与科研入门者**：希望系统了解当下智能体核心方向，为课程项目、论文阅读或科研实验打下方法与工程基础的本科生与研究生。
- **对智能体感兴趣的开发者与初学者**：想从零理解智能体底层机制，不再只停留在框架调用表层，亲手搭建完整应用与拆解实验。
- **已学习过 [Hello-Agents](https://github.com/datawhalechina/hello-agents) 或有开发经验的读者**：可以带着已有实践经验继续追问机制与设计取舍，并按兴趣直接切入下篇专题。读过 Hello-Agents 是有帮助的背景，但并非阅读本书的前置要求。

### 阅读前希望你具备

- **基础的 Python 语法能力**：能够看懂函数、类、字典与列表，会安装依赖、运行脚本即可，不要求预先熟悉某个智能体框架。
- **对大语言模型的基本了解**：了解大模型的基本概念，能够申请并配置常见模型的 API Key。
- **善用 AI 工具辅助学习与开发**：能够配合 AI 对话或编程工具辅助阅读源码、配置环境、排查报错与尝试修改。本手册鼓励配合 AI 边学边做，不必在陌生语法或环境细节上独自卡壳。
- **无需深厚的算法或模型训练背景**：上篇全部基于 CPU 与模型 API 完成。下篇涉及微调、强化学习或具身智能的章节会从基础概念讲起，并提供完整的环境指南与云端镜像。

### 如何安排学习路径

- **上篇（智能体基础，第 1–4 章）**：建议按“智能体 → 工具与执行 → 上下文 → 知识与记忆”的顺序阅读。前四章围绕同一个旅行助手逐步扩展能力，每章代码均可独立运行，帮助你建立共同基础。
- **下篇（专题设计与实践，第 5–10 章）**：掌握共同基础后，可按兴趣独立选择智能体记忆、多智能体协作、自进化、Agentic RL、具身智能体或 Agent Infra 任一专题切入。建议先运行该章主题项目建立直观感受，再结合随文拆解实验比较不同方法的效果、边界与代价。

### 动手实践与交流

- **先跑通，再单变量改造**：建议先运行当前章节的主案例，再每次只修改一个条件，观察送入模型的输入、工具执行与最终回答发生了什么变化。
- **按链路定位问题**：遇到不符合预期的输出时，先检查模型实际看到了什么、工具是否真正执行，以及反馈有没有进入下一轮调用，往往比反复调整提示词更有效。
- **参与社区交流**：各实验均已说明所需的编程基础、模型服务与硬件条件，按当前任务准备即可。遇到问题欢迎在 GitHub Issue 中附上复现步骤与去除密钥后的报错信息，也欢迎通过 PR 一起完善这本手册。

## 🙏 贡献者

等待各位小伙伴的贡献中，欢迎通过 Issue 或 PR 一起完善项目~ 除日常勘误与代码改进外，本项目支持两种内容共创：为尚未覆盖的智能体研究方向编写新章节，以及围绕已有路线撰写研究专题（介绍自己的论文工作或带领读者复现相关方法）。主章梳理发展脉络，专题深入机制与实验，新增内容均可独立接入。具体投稿约定与参与方式见[下篇导读](docs/zh/part02/introduction.md)与[贡献指南](CONTRIBUTING.md)。

### 特别感谢
- 感谢 [@Sm1les](https://github.com/Sm1les)，[@Kichi](https://github.com/isaacahahah) 对本项目的帮助与支持
- 教程中可能会存在各种问题，欢迎各位学习者在 issue 批评指正~
- 感谢所有为本项目做出贡献的开发者们 ❤️

---

## 🎓 引用

如果 How-Agentic 对您的研究或工作有所帮助，欢迎引用：

```bibtex
@misc{how_agentic2026,
  title  = {How-Agentic: Designing an AI Agent from Scratch},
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
  <p><strong>🐋 How-Agentic - 从零开始设计智能体</strong></p>
  <p><em>Designing an AI Agent from Scratch · From Fundamentals to Agent Design and Research</em></p>
</div>
