# 虚空叩问 · 外部文本接口的本地替身验收

**只供开发联调。** 正常运行 `python -m desktop.host` 或其原生候选没有实时外部模型配置，也不出现「本机模拟服务」入口。不要把测试替身当成可填密钥的连接器。这里不会启动 Hermes、OpenClaw、本机模型或麦克风，也不会把桌面内容或真实用户文本交给服务。

要在同一面板自己试固定答复，可使用单独的 [Linux 模拟联调入口](../smoke/MOCK-SESSION.md)。它独立于正常启动、无真实提供商或桌面操作，关闭后清理临时会话。

## 现在可以分别核对什么

| 工程入口 | 实际经过的路径 | 能证明的范围 |
| --- | --- | --- |
| `desktop.assistant.test_external_https` | `Assistant`／`ChatEndpoint` → 固定回环 TLS 假服务 | 私有临时证书、假密钥和合成文本。核对传输边界、首次批准前无请求，以及证书、重定向、工具回包、HTTP 失败和超时的拒绝。 |
| `desktop.assistant.test_openai_wire_tls` | 单次批准、严格文本协议 → 固定回环 TLS 替身 | 检查批准前没有连接、只派工一次、取消后丢弃可解码的晚答；不使用公网 DNS 或真实密钥。不等于把这条路径接入 Host。 |
| `desktop.assistant.test_host_external_https` | 实际回环 `Host` 命令入口 → 冻结预览及审批 → 同一 TLS 替身 | 只交本次批准的文字，不附真实历史、显式记忆或已核对结果；拒绝错误来源、请求 ID 和重放。取消等待后即使替身真的返回较晚的 HTTPS 响应，也不覆盖新的面板状态。 |
| `desktop.assistant.test_hermes_text_fixture` | 实际 `Host` 审批与工作线程 → 进程内 Hermes 协议替身，**不走网络** | 使用独立模拟会话 ID；成功轮次在替身中续接。取消、超时、拒绝协议回包或重启后隔离旧上下文。只接收普通文字，拒绝工具/动作字段、部分答复和错误会话标识。不是实际 Hermes 工具或记忆隔离验证。 |
| `desktop.pet.tests.check_mock_external` | 现有桌宠面板 → 实际本机 `Host` → 进程内通用替身 | 工程注入才可见「预览模拟请求」「确认交给模拟服务」「不发送」「取消等待」；检查显示为普通文字、用户确认和迟到结果不渲染。不是原生窗口、音频或真实提供商验收。 |
| `desktop.pet.tests.check_mock_wire_tls` | 实际桌宠面板和 Host 的模拟模式 → 只在测试内接入的严格回环 TLS 替身 | 本机记忆未进入请求，工具型回复不展示，取消后的晚答不覆盖独立的本机任务回执。不改变正常运行或外网请求。 |

在仓库根运行。TLS 测试需 OpenSSL 生成临时测试证书，不改系统信任。面板另需已安装的 Playwright 和能以沙箱启动的 Chromium；不得用禁用沙箱换取通过。

```sh
python -B -m unittest desktop.assistant.test_external_https desktop.assistant.test_openai_wire_tls desktop.assistant.test_host_external_https desktop.assistant.test_hermes_text_fixture
python -B -m desktop.pet.tests.check_mock_external
python -B -m desktop.pet.tests.check_mock_wire_tls
```

替身只装在明确构造的本机测试 Host 中，没有正常启动选项、不收真实密钥、不公开 API，也不发出桌面操作。取消是取消等待，不保证对面没有收到文字。实际提供商鉴权、费用、OS 权限、工具禁用、真实模型隔离与语音接入仍需各自验收，见 [Hermes 助手基座验证](../../docs/HERMES-ASSISTANT-VALIDATION.md)。
