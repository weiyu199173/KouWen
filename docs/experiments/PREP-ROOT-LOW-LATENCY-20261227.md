# 独立根普通路由：使用已配置同模型官方低延迟档
基于 6588aae92a818740dd9c0563b10e3e2866114a2a 的格式修正候选。
 
锁定官 alpha.2 packages/llm/llm/src/call-config.ts 712e4ff2a2737f22415f24989cd4a35bde5757ae 和 index.ts d214f8d32d557effa104ff76647cc609cf2a0514：prepareCall(config, signal, configure) 的第三个同步回调只从此次实际 adapter 捕获的模型元数据选 generation 控制；原官随后校验支持的 reasoningEffort，保持原 provider/model 和 config 一次绑定。有且仅有一次原正常模型请求准备；无新模型、无额外模型元数据/网络查询、不改变用户真实 DSH 任务会话配置。格式错误修正仍原独立的可信一次修正规则。
 
真正官 DeepSeek packages/llm/llm-deepseek/src/model-info.ts (0c7ee7ba63d1c00dd655bc511357a22c18e32305) 明示 off 适于无需推理的简单任务，low 适于日常或延迟敏感任务，high 为默认平衡，max 为困难质量优先。本候选仅在同次实际返回的可选 ID 中选择 off/none/minimal/low；原选择已低或适配器未明确支持适当低档时保持原选。不强制未知 provider 支持，不隐藏原配置错误。保原 maxTokens/temperature/stop，不改变原 DSH 全工作台/任务模型和复杂工作能力。现全桌面视觉模型已有独立固定 fast (deepseek-flash, reasoning_effort=none, JSON)，不改。
 
旧定向高档实际差异软件红；新 Node23/23（包含一次 configure、单stream、同provider/model、原high不变、真实列表不支持时不猜档、格式权责及原并行签名）。原官 API 源码确证；新增实际 LlmRuntime 夹具 root-fast-effort-official-fixture.mjs <原锁图目录> 可在原12包正式 alpha.2 锁图验证，当前云锁图已不可用，未重复下载，夹具仅语法核查；未调用真实模型、实际用户设备或测真实延迟。不得把降低档位当作真实体验验收。
