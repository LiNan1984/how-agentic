# 模型接入与任务恢复

本项目提供两条入口。咕铛案例使用经过实测的命令行流程，网页工作台则另配有方舟与 fal 适配器。两条流程使用的环境变量与接口协议各不相同。

## 先使用附带素材

无需配置模型即可播放作品、调整时间线和重新合成视频。按[时间线指南](examples/gudang/TIMELINE.md)执行本地命令，或启动网页后访问 `/showcase` 观看成片。只有在需要生成新文字方案或新镜头时，才需要配置相应 API。

## 咕铛案例的实际接口

| 用途 | 本例使用的接口 | 环境变量 |
| --- | --- | --- |
| 文字编排与独立审阅 | `https://kuaipao.ai/v1/chat/completions`，模型 `deepseek-v4.1-flash-1017-特价` | `FILM_GATEWAY_KEY` |
| 视频提交与查询 | `https://image.kuaipao.pro/v2/videos`，模型 `doubao-seedance-2.0-特价` | `FILM_VIDEO_KEY`，未设置时才尝试 `FILM_GATEWAY_KEY` |
| 参考图 | Codex 内置图像工具，生成后以文件交接 | 不由上述 Python 脚本调用 |

这组接口已完成真实文字编排，以及 5 秒和 7 秒视频生成。表中模型名为服务端返回的别名，不构成独立的上游模型身份验证。所用令牌须具备对应视频线路的权限，文字令牌可用并不代表可以调用视频接口。

请在运行终端中设置环境变量，不要将密钥写入计划文件、源码或分享目录：

```powershell
$env:FILM_GATEWAY_KEY = '在本机填写文字服务密钥'
$env:FILM_VIDEO_KEY = '在本机填写视频服务密钥'
```

`gudang_refine.py` 调用表中的文字接口与模型，`gudang_produce_plan.py` 调用表中的视频线路。如需更换服务商，必须核对接口协议并调整适配配置，不能仅替换密钥。单镜头入口 `kuaipao_pilot.py` 支持使用 `--base` 指定兼容的 v2 地址。

视频特价线路按参考图方式处理素材，不保证严格的首尾帧控制。多张参考图按计划顺序传入，生成后仍须人工检查角色外观、动作连续性与切点位置。本例不发送该线路不支持的声音、水印或随机种子参数，后期音轨另行独立处理，具体参数见[服务参数规则](https://kuaipao.apifox.cn/521245156e0)。

## 计划与重复提交

`gudang_produce_plan.py dry-run` 仅预览请求范围。`submit` 只处理 `generation_seconds` 非空的镜头，提交前会校验完整计划，并记录计划哈希与任务编号。如果目标素材已存在却没有对应的任务记录，程序会主动停止，防止对附带素材重复计费。

`poll` 用于查询既有任务并在完成后下载结果，不会重新创建视频。状态 `unknown` 表示提交结果尚不确定，需先核对服务端记录，`not_submitted` 表示连接建立失败。当服务端明确返回失败时，程序保留原记录。只有决定重新制作时，才应新建版本与目录，不要删除旧的失败记录。

生成任务运行期间请勿修改已锁定的计划。如需调节剪辑与声音，应先复制为后期计划并继续复用原素材，不要用新计划覆盖正在执行的生成任务。原始响应可能包含临时下载签名，公开交付记录会移除这些地址。实际扣费金额应以账户账单为准，任务次数和 token 数不直接等同于费用。

## 网页工作台的可选服务

`config.ark.example.json` 提供方舟协议配置，`config.example.json` 提供 fal 协议配置。相关适配器与恢复流程已通过程序测试，网页预演也已实际运行。但方舟与 fal 的示例配置不能作为咕铛案例实际制作所用服务的证明，也不代表每个账户默认具备对应权限。

使用时将示例配置复制到项目目录之外，填写 `llm.base_url`、`llm.model` 和 `llm.key_env`，并按媒体配置的 `key_env` 设置对应密钥（方舟示例为 `ARK_API_KEY`，fal 示例为 `FAL_KEY`），然后执行 `app.py --config 配置路径` 启动。需要注意，已经运行中的进程不会自动读取随后新设置的环境变量。

方舟适配器调用同步图片接口 `/images/generations` 与异步视频接口 `/contents/generations/tasks`，fal 适配器则采用其队列协议。快跑 v2 视频命令行属于另一套适配器，不能把它的根地址直接填入方舟配置并视作兼容。

- [方舟模型列表](https://docs.volcengine.com/docs/ark/model-list?lang=zh)
- [方舟图片 API](https://docs.volcengine.com/docs/ark/image-generation-api?lang=zh)
- [方舟视频教程](https://docs.volcengine.com/docs/ark/video-generation-tutorial?lang=zh)
- [fal 队列 API](https://fal.ai/docs/documentation/model-apis/inference/queue)

## 剪辑时长与生成时长

分镜的 `seconds`（在咕铛时间线中称为 `target_seconds`）决定成片保留的时长，范围为 1 到 15 秒，且须能表示为整数个 24fps 帧。`generation_seconds` 决定向视频模型请求的素材时长，必须符合所选服务的取值范围，已生成的素材在后期可以只截取其中一段。

网页配置的 `media.video.supported_seconds` 列出了已核对的服务支持时长。未设置时保守沿用示例中的 `input.duration`，不假设任意时长均受支持。程序在发起付费生图前会校验全部镜头，实际生成时长也会写入请求与缓存标识。如果素材不足，程序直接停止，不会通过冻结画面强行补齐。

在网页端修改分镜后必须重新确认。视频任务取得服务端编号后可继续轮询查询，状态未知的提交须人工核对账单。方舟图片属于同步接口，不能借助视频任务编号恢复。每个项目的媒体请求上限与并发数由配置文件指定，它们仅控制请求次数，并非费用预算。

展示页只用于播放附带作品，不会调用任何生成服务。咕铛案例的参考图导入与逐镜头制作目前仍通过命令行执行，尚未接入网页端的整片制作按钮。
