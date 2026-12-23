# DSH 官方 Team：同一整树模型与工具准入接缝

2026-12-24（UTC+08），阶段 4.3/4.4 的独立限定准备；不改变 [任务表](../../TASKS.md)、CORE/R7、默认权限或真实服务准入。基线已获批合入 main `a1b2f3faf594769fe80ff298db1c1892ce9aaee9`，原宠/Host/Team真实本机回环及实机证据见 [原接线](PREP-NATIVE-DSH-TEAM-HOST-20261224.md)。本次生产媒体、执行、普通文字入口及原19层视觉不动。

## 实际复用，不另建运行时

锁版官方 `dsh-llm/src/index.ts` 的 `llm/stream` waterfall 包在普通及 prepared adapter stream 之前（该版本约1170行，并见995–1013）；`dsh-tools/src/events.ts` 官方 `tools/pre-execute` scope-filtered waterfall；`dsh-subagent/src/index.ts` 官方 `subagent/start/end` 携带真实 direct-parent 与运行代际；官方 sdk-minimal patch 可加载指定本地插件。根与进程内子共用 Cordis 全局hook，因此使用这些接口而不是替换 SDK/provider fetch、另造任务执行器、通过UI计时猜预算。

`packages/xk-agent/team-admission.mjs` 按单根 SDK 实例、可信本机源、同 Host 实际任务/修订/轮和显式根 Session 绑定不可变 grant；模式目前只允许 `dsh_local_fixture`，任何真实源/不识别来源拒绝。仅独立虚构 Team worker 追加私有0700临时目录内 patch；在真正 SDK prompt 之前核插件已注册 hook 的固定准备证据，否则不投递。每笔准入同步核 clock/AbortSignal、同一根或官方确证 direct child 的实际活代、固定 deepseek-official/deepseek-flash、512/off、准确五种内部 Team 工具、无未知媒体/附件/工具历史，保守限制请求正文序列化字节；同步 reserve，再调用 official next，平行子不得共享一个许可。不退款、不延长时效，关闭与反向时钟拒后续。实际 `llm/stream` 权数是**模型流前**保守上限，而非所有 HTTP 数目或硬费用限额。

工具 hook 对名称、真实会话归属及总尝试数核验，子不能自行 spawn/create；总子活化身份2，合法子结束后不再接受它的模型请求，外部或错误 lineage 关闭本轮准入。演练为了复现旧版官方同时活跃限制允许最多3次 spawn 尝试，第三次仍由官方真实拒绝，只有实际两 child，非永久产品能力。生产真实模型若开放，拟显式最多2次 spawn 尝试，总数上限及费用范围须向本人清楚披露。原本 `maxActiveSubagents` 只限制同时活跃数，`maxTokens` 只限制每次生成，`maxTasks` 不是终生创建数，不能取代整棵树的预算。

报告只记录计数/一个私有 nonce，不记录用户目标/模型正文/工具参数/真实密钥或内部 Session 标识；对外证据丢 nonce。SDK 的 get-models 等非 model-stream 请求不由该 hook 覆盖；真实 provider 的 adapter 内部尝试、其他传输、实际 billed tokens 与最终金额、全部进程隔离及远端关闭不以本证据推断。当前生产 gate fail-closed，而不是把假接收器换真 URL。

## 最终云实际回环

实际原 Host 的同一次明确虚构输入、真实私有管道、锁版官方 SDK 及仅127.0.0.1的假 Messages 收件器（原窗口调用仅云测试代替）；normal/failure/hold 原三场及新 budget 场景：

| 场景 | 官方同步保留model streams | 实际虚构POST | 后续核准拒绝 | 实际 child starts | 根结果 |
|---|---:|---:|---:|---:|---|
| 正常 | 14 | 14 | 0 | 2 | true tree wait + root review / fixture-complete |
| 限制8 | 8 | 8 | 4 | 2 | tree wait，预算拒不冒成功，incomplete |
| 一子实际503 | 13 | 13 | 0 | 2 | tree wait，无父汇总 / incomplete |
| 两真实子在途时原 Host Stop | 8 | 8 | 0 | 2 | 两真实连接关闭，无整树完成/父汇总 |

每场直接子[0]、一个用户轮；所有真实模型、媒体、系统执行均0，非OS网络沙箱。模型hook纯专项6/6（非法真实源、错根/子、结束后拒、错误路由/额度/图片/文件/工具/历史、全局预算与不可续、取消/过期）；原Host锁版SDK场景5/5（含不造额外能力/普通入口拒绝）。

原样保留两轮诊断：扩展报告前三字段对不上导致4场报告为空，实际原Host的各终态断言已经执行；修报告后正常场一次安全保护性失败（observing，直接子1，未冒成功；其原因未最终定位），单点实际同环境正常14/14通过。将合成接收端等待第三次调用的“HTTP请求已到”改为真实官方 `ACTIVATION_LIMIT_REACHED` 持久事件才释放原两个孩子，这是确定的可检验容量否决屏障，不改变官方工具、真实授权、SDK预算或生产请求。最后完整一轮5/5如表；不将先前保护性失败抹去。

复现仅在已准备项目锁包及本机虚构接收器，勿设置真实key：

```sh
node --test packages/xk-agent/team-admission.test.mjs
python3 -B -m unittest -v desktop.native.test_linux_dsh_team
node packages/xk-agent/experiments/native-team/run.mjs --budget
```

## 正式能力尚待的可复用接线

下一阶段真实 Team 必须同一原 Host 的本地显式能力授权（本次用户任务、修订、当前档案、允许的接收方/成本/期限/工具及停止语义），不让聊天/模型/网页/旧会话创建 permit；真实 key 单独本地安全输入，scope 与 budget 注入固定官方 profile，真实根/子全部使用本次 grant，任意新任务、改口、撤回、超时、换档案均失效。实际端点路径需独立核对同时包括可能的模型目录 GET 与 SDK 适配器内部的 HTTP 路径；官方 hook 的真实根子共享模型流与本机工具预算现已实证，不代表真实服务的全部传输、账单或预算语义。额外实际API/费用、工具与设备权限仍须本人明确批准。真服务及正式 Team 入口本轮仍未开放，真实环境、成本、全生命周期预算/授权 UX、多项目和长期持久任务不签。按 TASKS 并行其他核心模块，待此门实际证据齐全后收口。
