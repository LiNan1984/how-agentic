# 文字模型配置

实验 6-1 至 6-4 仅依赖 Python 3.12 及以上的标准库，无需安装第三方依赖。实际创作与问答通过你配置的模型 API 完成，不调用图像或视频服务。

所用服务需要兼容 Chat Completions 接口，其中实验 6-1 和 6-4 还要求支持 JSON 对象输出。实验 6-2 和 6-3 使用普通文本接口交换意见，并要求模型按提示以 JSON 格式返回可导出的剪辑方案。请在本机终端配置环境变量，切勿将密钥写入代码或实验材料：

```powershell
$env:LLM_BASE_URL = 'https://your-provider.example/v1'
$env:LLM_MODEL_ID = '控制台提供的准确模型 ID'
$chapter06Secret = Read-Host 'API Key' -AsSecureString
$chapter06Credential = [System.Net.NetworkCredential]::new('', $chapter06Secret)
$env:LLM_API_KEY = $chapter06Credential.Password
```

随后进入所选实验目录运行 `python run.py --run`。省略 `--run` 参数时，程序仅展示材料与调用范围，不返回预制模型答案。在 Linux 或 macOS 终端中设置同名环境变量即可。

每次请求默认设置 `max_tokens=1600`，通过流式方式接收回复，且无自动重试。程序只有在收到完整文本、`stop` 与流式结束标记后才继续推进实验，仅收到用量或截断回答时会立即停止。此标准库客户端直接连接所配置的接口，不自动跟随重定向。

可通过同名环境变量调整连接方式，通常保留默认值即可：

| 环境变量 | 默认值 | 含义 |
| --- | --- | --- |
| `LLM_STREAM` | `1` | 使用流式回复，服务仅支持普通 JSON 时设为 `0` |
| `LLM_CONNECT_TIMEOUT` | `15` | 建立连接的等待秒数 |
| `LLM_READ_TIMEOUT` | `120` | 等待响应头或后续数据的空闲秒数 |
| `LLM_TOTAL_TIMEOUT` | `300` | 单次请求的总时限，心跳数据不会延长该时限 |

失败时请先查看 `calls/` 中的 `error_code`、`phase`、`http_status` 和 `content_type`，区分连接、正文读取与结果解析问题，不要直接反复重新运行。不同服务未必按同一口径执行输出限制，实际用量可能超过设定值，具体费用仍应以服务商账单为准。每个输出目录仅用于单次运行，接口失败、格式错误与部分产物都会原样保留，不自动补充运行直至成功。API 返回的用量记录在调用日志中，未返回用量的请求记为未知。调用次数相同并不代表 token 消耗或费用相同。

要求返回 JSON 的步骤必须输出单个 JSON 对象。程序也接受仅包裹该对象的一层 Markdown 代码块，但如果混入额外说明或多个对象仍会停止执行，不会自行猜测或改写答案。

## 本机证书问题

如果请求在连接阶段报 `SSLCertVerificationError`，请先检查本机的信任证书配置。也可以安装可信 CA 证书包，并为当前终端指定证书路径：

```powershell
python -m pip install certifi==2026.10.23
$env:SSL_CERT_FILE = python -m certifi
```

这仅属于环境配置，不会改变模型请求内容，无需关闭 TLS 校验。配置完成后请使用新的输出目录重新运行，保留先前的失败记录。

实验记录保存任务材料、公开回复与模型用量，不保存认证头。对外分享前，请确认记录中未包含个人隐私内容。实验结束后，可以清除当前终端中的凭据：

```powershell
Remove-Item Env:LLM_API_KEY
```
