# DSH 自主提出看屏/操作需求：原接缝审计（2026-12-24）

基线 `a45c244eb96f4403e71802e0024e4da8840f728e`；独立准备分支 `prep/dsh-desktop-scope-proposal-20261224`。本轮不动真实 3ffa659 首验，不开设备/真实模型，不改正式状态。当前代码审计：

- `packages/xk-agent/agent.ts` 的原 `withSession` 使用锁版 @deepseek-ai/dsh-sdk-client 0.3.0-rc.4 + sdk-minimal + desktop.patch；独立有界 public Search 与官方 Team 已真实本机替身验证可通过可信 patch 添加 Cordis 工具及 `llm/stream` / `tools/pre-execute`，并以一根 session、请求预算、假接收器限制。普通 profile 已禁 Fs/Bash等、历史/包库存外发与自动重试。官方工具注册可复用 `ctx.tools.register(defineTool(...))`；当前公开上游说明 [tool authoring](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/cookbook/adding-a-tool.md)，master 不等于锁版，实际锁包另以实测复核。
- `desktop/host.py::_ask_dsh_locked` 原 task/delegation CAS、owner、当前任务/修订、私管 admission、真完整 reply。旧版本与撤回先 retire；Host._reset_dsh_task 同时 retire 原 PetPreview。普通真实 native text-only Host 明确排除 ScopeAccess；Linux 原生 CLI 同样明确拒绝 scope_access，原持续语音 ordered_pcm 是聊天/文字来源，不冒称声画时钟或操控授权。
- `desktop/assistant/pet_preview.py` 原 `matches/view/command` 已核 exact 当前任务/rev/owner、私有 offer、进程内 ScopeAccess（若显式配备），只在人的原 prepare/start 后调用 `run_linked`。默认 _platform=None，任何模型词或建议都不产生 scope；无 provide 的 linked runner止于权限边界。**模型提出需求本身绝不创建 Attempt、grant、图像、设备、输入或外发请求。** 当前没有验收的真实语音父权限组合，用户自己的真实首验仍纯文字/可选 Search。

最小接缝：实际原主 DSH 的一个可选官方 tool `request_desktop_scope({need:'observe'|'operate'})`，完整自然目标原样、是否调用由模型决定，允许零调用纯文字。need 只表达欲核对范围，不含重写目标、任意命令、坐标、URL、图、接收方或票。真实锁 SDK 自有 127 synthetic model 先验证零/一调用、真实工具执行与完整 root terminal；仅 exact in-process fixture 的独立私管 metadata 投影，原 Host 显示同根等待本人核对；不触发 prepare/start 或 ScopeAccess/实际执行。真实父许可缺口另行实现及验收，不把 fake 回环译为已听/已查屏/已操作。下一步先保全 SDK 实际组件，独立复审，再接原 Host（如条件满足）；构造任意自然语句的替身选择而无业务词规则。

## 实施与精确锁包凭证

独立假回环 source：进程内 `DshGateway('offline-fixture', fixture_port=<QA owned 127 receiver>, scope_request_fixture=True)` 和原 `Host(app,dsh=...)`，不能同时 native text-only、真实 key、Team、公开 Search、ScopeAccess、其它模型/执行器/视觉/语音设备。无 CLI 新入口。原 scope/private page 仍保有自己的许可事务；模型请求绝不成为该许可。Host 仅在原 task/delegation/profile/project/selection/私管 request id/本机同一轮真实完整文本结果后发布 `dshScopeRequest={taskId,revision,turn,need,status:'requested_not_authorized'}`，原详情说明尚未授权、读屏或执行；模型内容类似“request_desktop_scope operate”的文字自述不算。新轮、改口、Stop、选择变化及时退休。配置缺 _platform 所以自动状态仍原 `ready`，没有自动 prepare/start、Attempt、Scope 或任何 native action；只有测试者明确的原私页元数据操作才能走到原 `awaiting_permissions`（并非取得父许可），本轮真实父 grant/真实私页设备组合仍未接。

- 真锁 `@deepseek-ai/dsh-tools@0.3.0-rc.4` 的 `src/contracts.ts`（ToolExecutionInput/ToolExecution/ToolRunContext/ToolExecutionSuccess）、`events.ts`（tools/result 是冻结 normalized outcome）、`schema.ts:559`（defineTool 实际 typed schema/execute）确认根 `agent.session.id`、exact `rootCallId===callId`、pipeline 的 symbol token/definition/工具原始参数/信号/无嵌套或远程 host；唯一实际官方 registry tool 由原主 DSH 可选。全局 gate 原子预留一工具/至多两模型流512/off/固定内容字节、仅文字/此工具、假 127，第二流只在真正同call normalized result 成功后。代码重用原 QA loopback fetch/TCP 限制（非 OS 沙箱）、原无自动重试代理配置；假模型选择依据测试 scenario 而非产品词匹配。
- 真锁 `dsh-tools/src/batch.ts:247-272` 明确 durable tool/call 原 JSON/ID 与 tool/result message.toolCallId/isError/content；`dsh-sdk-client/src/api.ts:190-220,377` 首 prompt matched receipt、同根事件、finalResponse 为最后一条 assistant 的所有 text 原顺序拼接；`dsh-sdk-jsonrpc-server/src/server.ts:363` prompt 使用 followup；`dsh-agent-loop/src/agent.ts:173,290` 与 `inbox.ts:196-204,290-310` 区分 enqueue 与真实 claim 删除。原入口以完整原话/原本机改口 payload 进入同一 SDK 会话；不单独分类、无第二 Agent。私管在该SDK关闭后才写收到的完整结果；Python复核 owner/current/本机请求ID/修订，原有 owned worker group 确证退出后才返回 typed metadata（隔离假范围），不返 raw SDK IDs/token/arguments/reasoning。

## 实际结果与恢复点

远端候选 runtime+tests `cf748d57ff5aa204efe1b3c9ad08efd12314ad15` tree `aa2cd9b3a79a7ca60cdea0d837d5e90dff4e2023`；最后纯类型声明 `fe42d0792f63fbe3c117afd5ad5eddfe20306827` tree `26e6f442fd101f3835956ed8b160478624f1ed1b`（runtime字节未改）。Node24.24.0，锁 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，云重建后一轮公开依赖 npm ci 667（51s），没有真实 Key 或真实模型调用。

关键 blobs：
- SDK gate/proposal tool `39564121f79ccac09b2bcb08019de83f1b9e7e49`
- 原 agent.ts `7411b02358bb8955769fead108f7a52e2b05e5c4`、pet.ts `2bda632a97ab14af86dc01a3eabaddffd189cf3d`
- Python私管 gateway `7ce8b880bbb2cf00a638395db1b99684111f672b`、Host `1c346519f4cfcfe1f5a33a877637ecd6ec44671a`
- Producer test `2fbfe14dad7e89c427c5b5554f79705598cec82a`、original Host test `cb4317bb7b6fed2587ea2146455a01588f1db6a3`
- 新类型 `8246212a7b8992ff0e135319ea4b979ed656dc08`；原已存在public-search helper声明补缺 `cee0d036747de59fd906031159155bdc0a753957`（非旧runtime改动）。

**保留实红与合法边界诊断：**
1. 首工具实际 SDK 5/5 (`28c75dc6eb76328f6e3b59e0c51e54c82b5f02e4`)，B 随后发现旧纯 durable gate 可错误接受六种假终态：缺首receipt、seq重号、先error终态后completed、completed后又新step/final/end、finalResponse不同实际最终文字、终态后新inbox。旧5/11红，修后纯11/11但真实重跑合法三种均**错误拒**，只有两非法场2/5（`5536dba2a4b29296ff9f00a962a449e7d8a727e8`）；未启动 Host。
2. 唯一两合成正例定向实际记录仅 event types/seq/keys/inserted计数和等值 bool：direct 0..11，observe 0..16。均首seq0真实插入一条user，seq1 turn/start，seq2真实原 inbox.claim 删除已排队的一条（inserted0，非新receipt），seq3 首step/start，seq5 真实user/message；最终文本等值。清临时诊断源码。锁包源据证实 exact next-turn,start0,removedCount1,inserted[],非canceled，非新的插入。最后仅允许该领取，首条single user message与实际user/message同id/原文，单turn/step首尾/seq单增/单completed/无其后新工作，拒任意多次插入；实际工具call/result、原normalized result、最终纯文本精确一致。
3. 最终 `cf748d57` 真 SDK 5/5 7.802s：direct 1 127 POST（文字自述不产生 scopeRequest）；observe 2 和 operate 2 实际官方 tool + normalized result、同根durable call/result与真实complete文本；extra coordinate与未知tool各1实际假POST然后拒，0第二POST、无授权；真实 key/不适用 profile/重复第二轮拒。
4. 同精确 runtime 原 Host+实际SDK+本机 SQLite task 2/2 8.919s。直接文字→同根rev2 observe [1,2] 假 POST，实际原目标/当前目标、public exact task/rev/turn requested_not_authorized，仍旧 `dshPreview.ready`、attemptNone/platformNone、所有实际scope grant拒，Stop清；held observe已执行真正官方**提需求工具**且最终文本未至，原状态无proposal/Attempt；原rev1改口同根rev2 operate [2,2]，真实原worker group reaped，旧回执/旧Stop拒，最终仅本轮请求metadata。无图、无麦、无电脑输入。
5. 第一次 strict tsc --noEmit 报 TS7016（现有public-search-admission.mjs 缺声明及本新模块缺声明），加两份声明后 `fe42d079` tsc exit0；原普通 DSH/同根/Stop + 原 PetScope association/期限 5/5 13.707s。原真实首验代码树/准入范围不改。
 
复现：
```sh
cd packages/xk-agent
node --test desktop-scope-request.test.mjs
./node_modules/.bin/tsc --noEmit
cd ../..
PYTHONPATH=$PWD python3 -B -m unittest desktop.qa.test_dsh_desktop_scope_request -v
```

**独立验收：** `5191d7571ff63ae00cd0a769229086a6965c7d7f` / `docs/experiments/PREP-NATIVE-VISUAL-REQUEST-PARENT-SEAM-INDEPENDENT-20261224.md`（独立档含另一路 parent seam 记录，不能将其当作本片已授真实父许可）。最终精确 gate 14/14 362ms（原6真实反例、合法claim及伪claim/receipt user/turn/step等全部）；测试 blob `724ee15fe859fa1f43a1744b80731f705008a95d`。另原 Host/private SDK 独立实际1/1 4.461s，真实 127 [2,2] operate/held observe。错Origin/key/offer/revision/全部scope操作拒、无自动Attempt；仅明确合成私页点击原 prepare/start 后，真的原 metadata `awaiting_permissions`，然而没有 Scope、platform、设备或新 POST；重复start拒；真实 project A→B→A 使旧Attempt/票退出，第二根 held 最终文字到达前Stop阻断，旧Stop拒、迟到无proposal/preview，真实own group退出，Platform.open/open_screen 实际调用0，接收errors0。原生产源码不自动配置父授权或 scope。
 
结论：有用、可复用的原主 DSH **请求**能力与原 Host 等待核对元数据已由锁 SDK 合成回环实证，并非真实模型能力测试、真实视觉/语音或电脑操作、完成某业务、原生桌面体验或父风险窗口实测。真实 provider、麦克风、屏幕、系统输入均0；没有编写业务模板或让模型授权自身。CORE/TASKS正式验收不签；原3ffa真实首验不动。下一步需与独立父许可事务及真实目标/Scope/视觉回读取证连接；仅模型请求、用户完整目标、待核对UI、乃至本机元数据Attempt均不等于取得真实权限。
