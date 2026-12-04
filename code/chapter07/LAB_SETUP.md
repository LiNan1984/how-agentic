# 独立实验的模型配置

三个编号目录下的 `run.py` 均可独立运行，不依赖网页服务、Docker 或第三方 Python 库。环境要求 Python 3.12 及以上版本，模型接口需支持 Chat Completions 的原生工具调用与 JSON 对象输出。

## 在同一个终端配置

运行前需要设置三个环境变量：`LLM_BASE_URL`（服务商提供的 API 根地址，通常包含 `/v1`）、`LLM_MODEL_ID` 和 `LLM_API_KEY`。请勿将密钥写入命令示例、源码或结果文件。

在 Windows PowerShell 中可以通过隐藏输入方式读取密钥：

```powershell
$env:LLM_BASE_URL = Read-Host 'API 根地址'
$env:LLM_MODEL_ID = Read-Host '模型 ID'
$labSecret = Read-Host 'API Key' -AsSecureString
$labCredential = [System.Net.NetworkCredential]::new('', $labSecret)
$env:LLM_API_KEY = $labCredential.Password
Remove-Variable labCredential, labSecret
```

配置完成后，在同一个终端进入 `chapter07` 目录执行实验命令。网页端填写的密钥仅保存在游戏服务进程内存中，不会自动传递给其他终端。实验结束后，可执行 `Remove-Item Env:LLM_API_KEY` 清除当前终端中的密钥变量。

在 macOS 或 Linux 系统中，请于当前终端设置同名环境变量，采用终端的隐藏输入方式读取密钥，不要将其写入共享脚本或代码仓库。

## 工作目录与调用范围

每个实验应使用独立的 `--workspace` 目录，推荐使用 `results/my-skill`、`results/my-checker`、`results/my-versions`。这些目录不会改动小镇旅程，也不会读取网页服务内存中的密钥。

- 执行任务、对比方案或切换版本时，程序会在 `operations/` 下保存本次操作快照。实验 7-1 的 `review` 直接回放随书案例，实验 7-3 的 `show` 读取当前版本，两者均可在本地直接查看。
- 工作副本允许手动编辑，执行时程序会冻结保存实际使用的版本。当目标路径已有同名副本时，新产物会写入 `drafts/`，不会覆盖你的修改。
- 单个工作目录累计最多发起 60 次 HTTP 请求，单次任务最多 6 次请求。失败调用同样计入额度，不自动重试或重置。
- 模型与服务地址在首次调用时冻结，若需更换配置请新建工作目录，切勿删除账本以绕过上限。
- 每次对照任务均在全新会话中运行。请求失败与未完成交付都会保留，排查后可显式重新运行，新操作不会覆盖旧记录。
- `.lab.lock` 用于防止并发写入同一工作目录。若进程意外终止，请先确认锁文件中记录的 PID 确已退出，再手动移除锁文件。

`calls/` 是整个工作目录共用的请求账本，`operations/*/usage.json` 为单次操作的增量，两者不可重复相加。导入旧小镇旅程不会将旧费用复制到新账本中。未返回用量的请求单独标为未知，不能按免费或零用量处理。

## 哪些步骤调用模型

| 实验 | 调用模型 | 不调用模型 |
|---|---|---|
| 7-1 | 无旅程的 `collect`、`distill`、`compare` | `review`、带 journey 的 `collect` |
| 7-2 | `generate`、`use` | `check` |
| 7-3 | `propose`、`compare`、`use` | `prepare`、`adopt`、`switch`、`show` |

未配置凭据时，真实调用会直接失败并保留失败记录，程序不会自动回退为静态答案。
