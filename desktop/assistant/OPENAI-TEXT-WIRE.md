# 虚空叩问 · 外部文字编码候选（纯数据验收）

这不是已接入的服务，也不改变正常应用行为。取 [OpenAI Chat Completions API 文档](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) 的默认 HTTP 非流式样例作为一个窄的合成测试格式：`gpt-6.2-sol`、`chat.completion`、单个 `assistant`、`stop`。样例中的字句、标识和用量数字已换为合成数据。该模型标识只用于这份审计候选，并非产品默认、实际可用性验证或账户权限承诺。

- **请求**：来自 `AcceptedText` 的同一段用户批准文字原样保留，只生成一个 `user` message。不附历史、助手记忆、系统提示、桌面数据、语音、屏幕、文件、线程标识或认证信息。只用固定 `https://api.openai.com/v1/chat/completions` 和唯一已审查的模型标识；单条非流式回复，最多 256 个 completion tokens，请求标准服务等级并设 `store:false`。这不是零留存、零缓存或零计费的保证。
- **响应**：只接受 HTTP 200、`application/json`（可带 UTF-8 charset）和最多 65,536 字节 UTF-8 的完整 JSON。解析拒绝重复键、NaN、无穷值和小数，允许的数值字段只有有界整数。只接受一个完成的 `assistant` 字符串，正文上限 4,096 字符和 12,288 UTF-8 字节；仅去掉首尾空白，返回的仍是普通文字。含 HTML、Markdown、工具样式或命令样式的字符串也只作字面展示，不渲染为 HTML/富文本、不激活链接或进命令路由。
- **刻意不支持**：模型快照/别名变化、兼容服务、自定义端点、截断、服务器错误、流式、多个 choice、结构化 content、实际 refusal、非空 annotations/logprobs、工具/函数/音频字段（包括空或 null）、未审核的键和非标准服务等级。只允许空 annotations、null refusal/logprobs 和已命名的有限使用量数字；用量不返回给应用。已弃用的 fingerprint、metadata、moderation 也不在当前白名单。将来如果官方包络变化，应先补合成测试和审查，不做自动宽松回退。
- **与真正接线的区别**：编码不验证同意对象身份、不认领派工、不发送也不重试。未来可信 Host 必须在同一锁内核对配置与同意并认领一次，传输另做目的地、TLS、HTTP framing、超时及密钥生命周期验证，收到结果再认领一次才落 UI 状态。不能把成功解码当成用户同意或真实送达。这里没有 socket、密钥读取、Hermes 网关、生产入口或真实提供商连接。

在仓库根运行纯本机合成验收：

```sh
python -B -m unittest desktop.assistant.test_openai_text_wire desktop.assistant.test_external_text_policy
```
