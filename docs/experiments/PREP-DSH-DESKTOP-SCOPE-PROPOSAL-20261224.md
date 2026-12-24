# DSH 自主提出看屏/操作需求：原接缝审计（2026-12-24）

基线 `a45c244eb96f4403e71802e0024e4da8840f728e`；独立准备分支 `prep/dsh-desktop-scope-proposal-20261224`。本轮不动真实 3ffa659 首验，不开设备/真实模型，不改正式状态。当前代码审计：

- `packages/xk-agent/agent.ts` 的原 `withSession` 使用锁版 @deepseek-ai/dsh-sdk-client 0.3.0-rc.4 + sdk-minimal + desktop.patch；独立有界 public Search 与官方 Team 已真实本机替身验证可通过可信 patch 添加 Cordis 工具及 `llm/stream` / `tools/pre-execute`，并以一根 session、请求预算、假接收器限制。普通 profile 已禁 Fs/Bash等、历史/包库存外发与自动重试。官方工具注册可复用 `ctx.tools.register(defineTool(...))`；当前公开上游说明 [tool authoring](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/cookbook/adding-a-tool.md)，master 不等于锁版，实际锁包另以实测复核。
- `desktop/host.py::_ask_dsh_locked` 原 task/delegation CAS、owner、当前任务/修订、私管 admission、真完整 reply。旧版本与撤回先 retire；Host._reset_dsh_task 同时 retire 原 PetPreview。普通真实 native text-only Host 明确排除 ScopeAccess；Linux 原生 CLI 同样明确拒绝 scope_access，原持续语音 ordered_pcm 是聊天/文字来源，不冒称声画时钟或操控授权。
- `desktop/assistant/pet_preview.py` 原 `matches/view/command` 已核 exact 当前任务/rev/owner、私有 offer、进程内 ScopeAccess（若显式配备），只在人的原 prepare/start 后调用 `run_linked`。默认 _platform=None，任何模型词或建议都不产生 scope；无 provide 的 linked runner止于权限边界。**模型提出需求本身绝不创建 Attempt、grant、图像、设备、输入或外发请求。** 当前没有验收的真实语音父权限组合，用户自己的真实首验仍纯文字/可选 Search。

最小接缝：实际原主 DSH 的一个可选官方 tool `request_desktop_scope({need:'observe'|'operate'})`，完整自然目标原样、是否调用由模型决定，允许零调用纯文字。need 只表达欲核对范围，不含重写目标、任意命令、坐标、URL、图、接收方或票。真实锁 SDK 自有 127 synthetic model 先验证零/一调用、真实工具执行与完整 root terminal；仅 exact in-process fixture 的独立私管 metadata 投影，原 Host 显示同根等待本人核对；不触发 prepare/start 或 ScopeAccess/实际执行。真实父许可缺口另行实现及验收，不把 fake 回环译为已听/已查屏/已操作。下一步先保全 SDK 实际组件，独立复审，再接原 Host（如条件满足）；构造任意自然语句的替身选择而无业务词规则。
