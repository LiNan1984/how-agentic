# 来源与依赖

工作台的调度控制器、状态持久化、前端界面与配套实验均为本项目独立实现。容器内桌面环境由公开的开源软件组件组合而成，各组件来源与用途如下。

| 来源 | 在本项目中的用途 |
| --- | --- |
| [OpenSandbox 桌面示例](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/examples/desktop.md) | 参考 Xvfb、VNC 与窗口管理器组成可见 Linux 桌面的设计，本项目直接调用 Docker，不依赖 OpenSandbox 服务 |
| [Docker 资源限制](https://docs.docker.com/engine/containers/resource_constraints/) | CPU、内存和执行资源限制 |
| [LangGraph 持久化](https://docs.langchain.com/oss/python/langgraph/persistence) | 参考检查点和跨运行状态的区分，项目的 SQLite 状态库自行实现，不依赖 LangGraph |
| [OpenTelemetry 可观测性说明](https://opentelemetry.io/docs/concepts/observability-primer/) | 运行阶段、追踪与指标的概念参考，当前数据保存在本地 SQLite 中，未集成 OpenTelemetry SDK 或采集服务 |
| [noVNC](https://github.com/novnc/noVNC) | 浏览器中的真实 VNC 桌面显示，通过 Debian 软件包安装并保留其软件许可 |
| [Debian](https://www.debian.org/) | 基础镜像及 Chromium、Xvfb、x11vnc、Fluxbox、Python 等软件包 |

宿主机控制程序仅依赖 Python 标准库，无需额外 pip 依赖。桌面镜像的完整依赖与构建步骤位于 `sandbox/Dockerfile`。首次构建使用的官方 Debian bookworm-slim amd64 manifest 为 `sha256:c67e92c8099ba22853ab4cfda7cfb494d253d6012ca82dee98ba8976772af018`。由于 Dockerfile 会跟随 bookworm 的安全更新，后续不同时间构建出的软件包版本可能略有差异，不保证字节级完全一致。

如果需要长期留存经过验收的运行环境，可使用 `docker save` 导出自行构建的 `agent-workbench-desktop:v2` 镜像，并同步归档 Dockerfile、源码与包版本清单。需要注意，容器镜像与任务持久卷属于两类独立资产，导出镜像不会包含任务卷中的产出作品。
