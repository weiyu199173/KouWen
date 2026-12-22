# G08 · Hermes 断线后的答复与续接

基线：`3b82e7f2b865a1ff19ed2caf97320eae94476d5d`，产品主线 B。修改正式 `--hermes` 的桌宠文字入口，不修改文字替身、模型或服务端工具。

**用户变化**：一次回复传输提前断开，即使收到的字节恰好能解析成一条成功的文字答复，也不再把它展示为成功或记下本次返回的会话号。桌宠显示既有的“服务端结果未知，未重试”。下一次用户自己发送时才重新开会话，不重发原问题、不自动执行任何任务。远端是否已处理原请求无法据此判断。

**设计与接入**：现有 `Host.command → _ask_hermes_locked → HermesGateway.ask → Host.snapshot` 无需改接口。在 `desktop/assistant/hermes_gateway.py` 以 HTTP 解析器选定的正文长度为准：超出既有 256 KiB 上限直接拒绝；有长度的响应按实际交付字节数核对再解析 JSON。不比较 Unicode 字符数，不靠 JSON 结束符判断传输已结束。分块传输和无长度、以关闭为边界的回复仍使用标准库的既有读取规则。只读一次，无新增请求。

**复现和验证**：新增 `desktop/assistant/test_hermes_response_delivery.py`。本地 HTTP 服务返回完整 JSON 并声明另有两个正文尾字节，但在它们送达前关闭连接；旧版本错误地发布这条答复。对照覆盖完整定长、完整分块、无长度关连接、零长度，以及分块响应未送完结束标志。一轮最多一次明确发送，失败的会话不沿用，正常会话可追问。只用合成文本、临时 SQLite 和本机回环 HTTP。正式 Host、HTTP 客户端及桌宠状态快照均是真实代码，不需要启动真实 Hermes。

```sh
python3 -B -m unittest -q desktop.assistant.test_hermes_response_delivery desktop.assistant.test_hermes_gateway desktop.assistant.test_hermes_text_fixture desktop.test_host desktop.test_timeline desktop.voice.test_passive_draft_withdrawal
```

相关回归共 64 项通过；四项新增回归重复五次，20/20 通过。首次扩展回归因本地稀疏工作目录缺少已有的 test_hermes_text_fixture.py 未跑全；从基线补回该未改文件后再完整运行，不将缺文件的一次计为通过。

**边界和下步**：没有访问真实网关、模型、工具或用户数据，没有桌面实录或真实设备验证。无长度且以关闭为界的有效 JSON 无法证明服务端是否原本打算继续发送；已完整解析也不代表服务端动作成功。下一步在明确授权的、隔离的真实 Hermes 档案复核网关响应边界和会话续接，不以文字回包当作工具回执。
