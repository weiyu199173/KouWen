# 已有成熟能力与叩问实际限制：整改审计（2026-12-26）

本次为源码只读核查和实施顺序建议，不改变 CORE、TASKS、7×8 验收或默认发布状态。

**精确基线：**

- 既有联合树：`392b59b024577d341b5cdca7433a4d140825b0ec` / tree `2fa1f36d6094ac7195bd83732635b3ca94d1eb3c`。除另注明外，下文叩问源码行号以此冻结版本为准。
- 单击麦克风：独立 `b8510bf274e67d1adbed86105d85cb4d63d3c5c0`，已纳入最新联合候选。
- 最新正式运行候选：`14e14cec17ef31ca45c9348cb84e1b508cbdb2bb` / tree `c16154008601c60543b15fafbd33226dc857e1f7`。官方已配置视觉 API-key 复用和一键麦克风，保持原普通独立 Root、M0 记忆、任务与其他能力。22 个变更文件已逐一核对；相关软件回归、真实物理 Unix 替身以及启动 readiness 有证据，但本审计不据此声称真人视觉、语音、长期任务完整通过。
- DSH 官源码固定 [0.4.0-alpha.2 / 22f5e5ba](https://github.com/deepseek-ai/deepseek-harness/tree/22f5e5ba5fe4990824a6d5101e75d752763d9ac0)；Freefall 固定 [a85dec96](https://github.com/walidboulanouar/freefall/tree/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a)。全部上游能力按固定源核对，不把原型、其他平台或编译通过当作实际接通。
- 叩问是唯一独立助手身份、记忆、任务/权限协调者；DSH 完整工作台和原生 Agent/Automation 是默认执行能力，Freefall 是独立感知/控制能力。不是每轮对话都新建 DSH Session，也不新造第二 Agent、调度器或记忆权威。本轮仍普通云端模式先行，Live 另版本。

## 一、能直接消除的重复限制（先做，非削弱授权）

| 观察 | 精确位置及真实现状 | 改进／效益与约束 |
|---|---|---|
| 重复开麦确认 | 392b `desktop/qa/native_official_companion_text.py:351–371,597–602`：启动弹软件语音确认，仍需再点击麦。14e14 `desktop/qa/native_official_companion_text.py:112–122,590–595` 已变成配置 readiness；`desktop/assistant/official_ordinary_voice.py:53–71,101–139` 私有原生 click 才打开，HTTP 直开不能假冒，旧关闭通路保留。 | **源码已修**。先联合实际验收，不再添加启动弹窗；原生窗口、当前 revision、真实官音频收件方及 OS 权限不能跳过。 |
| 重复视觉确认／手填凭据 | 14e14 `desktop/qa/native_official_companion_text.py:368–371,562–571`、`packages/dsh-ordinary/root-visual-carrier.mjs:37–58` 已复用官方配置的确切 API-key 路由且不把密钥传出官进程。手工输入只显式 legacy 选项。但是 `desktop/dsh_visual/root_visual.py:200–235` 仍启动模态+勾选，实际视觉任务 `125–146` 再确认、选窗、系统许可。 | 仅配置能力及 readiness 不应弹任务审批：启动不截屏、不上传、不触发输入；合并真实视觉任务的收件方/权限范围提示和该任务审批为一处，仍经过 OS Portal 和实际归属选择。若账户路由/视觉模型未受支持，诚实不可用，不自动改用其他凭据/服务。 |
| 旧 chat preset | 392b `desktop/qa/native_official_companion_text.py:519–523` 中独立 Root 已是 `default`；`packages/dsh-ordinary/index.mjs:65–67` 对 default 不强传 agentPreset，`113–125` 使用真正选出的 preset；旧非 Root 普通 fallback 仍是 chat（同文件197），不能误报正式 Root 仍固定 chat。官方 [SessionController commands.ts:151–170](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/commands.ts#L151-L170) 接受选定 preset。 | 正常入口默认使用用户原官默认/preset/工作区，取消遗留普通 fallback 的测试性 chat（旧实验模式可保回退）。实际用户明确选择其他 preset 仍遵守。不能强设工具白名单或修改原官权限。验收官 Session 保存原配置，正常问答不建额外 DSH 会话。 |
| 短输入和短简报协议 | 392b `desktop/qa/native_official_companion_text.py:226–237` 输入约2000字符/8000字节；`delegation.py:93–96` goal 2000字符；`official_ordinary_link.py:64–83,154–170` 输入8000字节、简报16384字节；官执行器实际答复不是截断：`packages/dsh-ordinary/index.mjs:69–75` 只截本地简报。Root `root_intent.py:34–39,103–105` 请求/结果承载有界。 | 删除旧小输入的测试式业务限制，升级**双方明确协议承载**与分页/显示，不把简报截断误说成官输出被限。保留物理长度/解析界、防巨型恶意响应；不为完整答案新增一次模型调用。实际官工作台保原全文。 |

**普通模型预算不是现存人为 1024/off 限制。** 392b `packages/dsh-ordinary/independent-root-model.mjs:70–77,90–120` 直接选现有官 `agentDefaultModel.currentSelection()` + `ctx.llm.prepareCall()`，沿用真实模型、推理、adapter config；未注入固定 maxTokens/effort。官任务 `desktop/assistant/official_ordinary_link.py:113–135` 的45秒是本地 IPC 对接期限，成功对接后等终态不设人工任务时长，不能误删安全握手；官 [LLM streaming:900](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/llm-streaming.md#L900) 解释配置省略时由有效 adapter 默认决定。旧一次测试入口的固定模型、次数、token 等不应进入现普通产品。**独立视觉模型仍有第一版固定预算，见下文。**

## 二、上游已成熟、当前仍未实际接通的能力（不能只删断言）

### 1. 当前任务、并行工作与中途改口：最优先

- 392b `desktop/assistant/delegation.py:114–118,165–183` SQLite 原任务只有 foreground slot=1；`independent_root.py:94–95,153–158,233–247,272–297` 仅在当前空闲/原任务已完成后进下一工作，单 foreground work。官桥 `packages/dsh-ordinary/index.mjs:202,233–237,280–290` 单 active、一个共享 Unix 接入、忙时拒收下一任务。真实产品会出现正在工作就不能再交新任务、改口只得到失败或需等待旧任务结束。
- `root_intent.py:18–30,138–144` 虽可提出 revise/stop_candidate，但 `independent_root.py:429–460` 只执行 reply/clarify/memory/schedule/delegate/continue/independent/web/visual；未执行 revise/自然语言停止。桥 `official_ordinary_link.py:64–83` 与官插件 `index.mjs:33` 固定 revision=1，`index.mjs:126,132–146,215–225` 等 idle 后发队列且严格拒后续本轮用户消息；不能直接把当前拒绝删掉。
- 上游已经具备 [SessionPromptRequest mode queue/steer:303–307](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/types.ts#L303-L307)，[原 controller prompt/updateQueue/resumeQueue/cancel:317–380](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/index.ts#L317-L380)，[官 Agent send/followup/steer/inject:149–185](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/core.md#L149-L185)，[commands.ts:406,478–542](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/commands.ts#L406-L542) 实际队列变更/steer。
- **整改：** 叩问原唯一 task owner 改为多任务记录、每项独立权限/route/current CAS，foreground 焦点与后台任务分离，真实原官 Agent/Session/task/revision/receipt 关联。明确继续、补充、改口用原 steer 或精确队列变更；仅独立新目标新任务。普通 Root 对话随时可进，不需要等待既有远端任务。明确自然 Stop 映射到对应 task/子树，不以模型文字冒已停；已派不明效果只核对不重试。
- **不是每句话新 Session：** 392b `official_ordinary_link.py:27,92–100,138–170` 和 `index.mjs:93–134,260–272` 已有同 task/revision 真实已知完成后复用同官 Session，独立目标才创建。局限是只认一个活跃前驱，重启后的 `_last_official`/lastContinuation 是进程内，未复接已认证的精确持久关联。用原 `task_history.official_session_association:358+` 与 `official_desktop_navigation.py:96–149` 私有解析基础，查实际 owner、workspace、epoch、task、session、原官 cold state；不可把旧历史 association 或任意 SessionId 当恢复授权。
- 验收：同时两个独立真实工作、Root 随时直接回答、说改口在原 Agent 已运行时真实更新，队列编辑、有归属的 Stop、启动恢复只核历史/状态不擅自重发。

### 2. 完整对话上下文、任务结果和可选模型

- 392b `desktop/assistant/session.py:75–81` 实际只保 recent 最后4条（2轮），每段截400字；`independent_root.py:165–181` 只读这张表且最多选当前一个 task；`root_intent.py:107–118` 仅 task goal/state，不含真实已做/失败/旧任务结果或子树，用户追问「刚做了什么」容易被迫重新派工。普通 Root 本身必须独立于 DSH Session，这是设计，不应该为扩大上下文把所有普通交流变成官会话。
- 上游已具官工作会话 [Session event log + deriveMessages](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/core.md#L493)，[SessionController 冷历史读取](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/index.ts#L383-L386)，[带来源的原 compaction:5–19](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/compaction.md#L5-L19)，[官方 workspace/Session 搜索](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/session-search.md#L271)。Compaction 是可选的 Agent Session 能力，不是直接无 Session Root 自动拥有的功能。
- 整改：沿用原 KouWen 唯一档案扩大可配置普通对话/项目上下文、按模型实际 context capacity 做保留/裁剪，按需读取原官 task/Session 的已有真实结果及最少相关内容，不重复存官全部 transcript，不自动注入全部旧资料，也不另起隐藏模型。同一 context 绑定当前 epoch；用户明确清除/更正后旧内容不得复活。上游搜索可复用只读已获权相关查询，注意 [session-search-sqlite README:41–56](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/session-search/session-search-sqlite/README.md#L41-L56) 默认索引 thinking、后台 warmup，不能直接全量导入私密历史或增加常驻负载。
- 现主模型真正复用官默认模型，**主动路由/用户指定专家模型**尚未接：`RootProposal` 没有可信模型选择字段。官方 [SessionController.selectModel:262–270](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/api/session-controller/src/index.ts#L262-L270) 可设置 Session-local actual configured route；正常遵从官方目录/实际可选 metadata。以用户明确授权的已配置模型/任务需要作透明选择，不由模型自行选凭据、强制廉价模型或隐藏 budget。
- 验收：10轮以上长文本/重启后按原权限找到先前结果、普通 Root 不建官 Session；配置改变后真实模型/推理一致；遗忘内容不会在历史上下文自动复活。

### 3. 原 DSH 子Agent、工具和真实任务结算/进度

- 392b `packages/dsh-ordinary/index.mjs:120–125,266–269` 不人为选择工具列表，只对本 session 归属、current workspace、撤回加 guard；标准官方配置的原子 Agent/工具、parent/child 执行权在官层。独立 cognitive 调用 `independent-root-model.mjs:92–93` tools=[] 是刻意隔离（只提议），不能误称 DSH 没工具。不把普通 Root 隐式变第二执行引擎。
- 真实缺口：`index.mjs:149–168` 跳过 assistant-stream，第一次匹配 turn/end + 本 Agent idle 即结算；没有等待树成员、父 Agent 后续总结或严格子树 Stop。`official_ordinary_link.py:142–170` 只投影有限阶段/答复。官 [原 SDK server:485–489](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/sdk/server/src/server.ts#L485-L489) 反复等待 agent.whenIdle、记录 seq、waitForTreeWork、再验证 root 稳定；[subagent service:index.ts:340,415](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/subagent/subagent/src/index.ts#L340) 有等待真子树和 drainDescendants， [README:76,134–140](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/subagent/subagent/README.md#L134-L140) 区分原 spawn/fork、外部执行、结算/父通知，支持各自真实配置。
- 整改：复用官原树/工具/进度事件，等已认领树真实结算且 root/seq 稳定，再报告实际完成；支持子级状态和父后续回合的真实映射，按对应原根停止整树但不停止其他独立任务。真实 official-stream/progress 允许用户看见简洁正在做什么，不能把 partial/tool start/早期 turn/end 当完成。Root 流式模型的 JSON 建议仍须完整解析才能产生动作；只把有证据的可见文本/状态提前显示，不显示私有 reasoning 或执行半句。
- 验收：真正由官方标准能力启动子Agent并产生父总结，根在子工作未终止时不假待命；其中一支 Stop 后其他独立任务不受影响。

### 4. 公开联网能力有，但独立 Root 目前只是一次轻查询

- 392b `packages/dsh-ordinary/independent-root-web.mjs:21–34,46–61` 单 query、最多10来源、正文简报8192字符，只接 `ctx.web.search`；`independent-root-model.mjs:81` 复杂查证改派 DSH。10来源接近官默认，并非模型只能联网10次。官 [web.md:15,132–134,213,233](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/web.md#L15) 原 web_search 消费者支持多查询和独立 web.fetch；readiness 是本地凭据配置观察，并非网络成功（选择失败也可能 true）。
- 整改：轻查复用现官 search/fetch 并允许明确任务必要的多查询，保来源、真实返回、撤销和最小查询，不把私密历史伪作公开查询，不接受 private URL 或凭据/危险跳转。复杂工作依然直接由已有官工具执行。无需新增 web API/账号。
- 验收：从真实返回来源读取详情并核对，而不只是把搜索摘要当答案，随后普通对话仍不新建/覆盖独立任务。

### 5. 官方 Automation 完整调度：当前实现只一次文字

- 392b `root_intent.py:29–30,148–155` 只接受绝对时刻；`independent-root-model.mjs:80` 明确拒递归/监测，而非上游缺功能。`official_schedule_authority.py:102–118,141–171` 仅 kind=at、显式截止和禁止跨重启，`203–233` 单次 delivery；`native_schedule_approval.py:20–27` 仅一次文字/可编辑授权截止，退出撤权。官专用 preset `packages/dsh-dot-schedule/index.mjs:125–153,167–197` 一次创建/一次观察，工具 guard 默认拒未批准；owner carrier 目前也不授额外工具。故「每天监看/每周报告/后台复工」还不是真人可用全部功能。
- 官 [Schedule docs:5,35–45](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/schedule.md#L35-L45) 已实现 after、at、every、daily、weekly、cron、rrule 七种时序；[88–98](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/schedule.md#L88-L98) 有现 session、new_once、new 三目标；[127–142](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/schedule.md#L127-L142) 原 durable delivery receipt、每任务间隔、实际 coalescing；[edit:277–289](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/subsystems/schedule.md#L277-L289) expectedUpdatedAt 真 CAS。原 schedule source `packages/schedule/schedule/src/index.ts:452–471,644`。
- 整改：直接复用官 Schedule evaluator、persisted records、workbench，以及 create/view/history/edit。扩展叩问现有单一授权 ledger：明确时间规则、时区、目标选择、允许的执行/工具、截止/撤权及是否跨重启。每次真正官 occurrence/messageId 只消费一次，原官最新-only catch-up 不把漏跑全部重放；本机显式跨重启授权要求选定 profile、实际官 task/route/owner 重新核验，不默认续权。Stop 本地先撤权，再按同官 id/version 主动取消当前实际 run、暂停后续，unknown 不冒实际取消成功。支持用户明确原权限内工具，但不能把文字任务授权冒全电脑权限。不另造定时器、cron 实现或第二调度库。
- 验收：七种规则/三种目标的原真实官软件 contract + 当前同一 owner；真实新增长期任务、复用/新建目标正确，跨进程恢复仅已授权，准确停止和 missed trigger 不重复。后台与前台互不阻塞，明确一次确认整个规则而不是每次发生重复询问。

### 6. 电脑视觉控制：现在是真实候选的窄边界，不是完整 Freefall

- 392b `desktop/dsh_visual/gnome_live.py:5–7,48–59,185–220` 只允许 selected one actor、1次低风险点击、最多2视觉调用、授权+选择+操作全程短45秒边界；最新14e14 `desktop/dsh_visual/root_visual.py:125–146` 授权后开始44秒，系统授权/选窗/指针就位也计入；只点击，无多轮键入/滚动/拖拽。该限制源于首次安全闭环不要冒作旗舰功能。
- 14e14 `desktop/dsh_visual/official_vision.py:61–68` 与 `packages/dsh-ordinary/root-visual-carrier.mjs:23–25,63–91` 视觉确实固定 DeepSeek Flash、reasoning none、1024输出 token、2调用及1280×960内联；与正常文本 Root 原配置**不一致**。这是当前真实接收方/内联请求 envelope 安全首片，不是“所有模型配置都已自由”。同 carrier37–58 仅官方 api-key 绑定的确切 endpoint，不支持 account 或任意第三方模型视觉，不能改收件方后复用旧同意。
- Freefall 固定 [Linux input.rs:3–78](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/input.rs#L3-L78) 已有 X11/Wayland drive 的移动/按钮/滚轮/键/Unicode；Linux background 依赖 AT-SPI 语义元素（不符合纯视觉时不能偷换）。[portal_dbus.rs:224–239](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/portal_dbus.rs#L224-L239) 可能请求键盘+指针及恢复；座席 API 非原子窗口锁。 [frames.rs:24–30,253–263](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/frames.rs#L253-L263) 原 RawFrame 无明确 source time/order、wait_frame 有缓存就立即返回；[pw.rs:78–92](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/clients/linux/src/pw.rs#L78-L92) Drop 发退出信号非已知 join。已有锁源码/库编译可以复用，不能把原 CLI 的宽许可、默认恢复或缓存帧当叩问实际选窗归属/独立核验。DSH 官 [development.md Computer Use helper](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/docs/development.md#cua-helper-build) 明确 Linux 无该 helper target，删叩问权限不会凭空变出官 Linux 控制。
- 整改：复用 Freefall 成熟 capture/coordinate/input driver/motion 及适用的规划/反馈机制，保叩问本机唯一 task、实际 native ownership/版本、动态感知及动作后独立新帧。先分离人选窗等待期和任务执行/传输期限；在已批准范围内支持多步低风险可逆点击、输入、滚动、拖拽，无需每步弹重复确认；高风险、跨作用域、身份归属变化另核。采用原已选择且明确支持视觉的实际模型/配置，显式允许不同能力模型，去掉固定1024/off和2调用的首验控制；不因为官 adapter 默认 durable Files 就自动外送/持久存屏图。实际独立视觉内联 route 仍应保接收方、最小帧、Stop、释放已知及新帧独立 readback。
- 不应一律取消资源预算：Freefall [config.py:179–183,202–214,354–360](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/src/freefall/config.py#L179-L183) 本身有用户可配置 turn/时间/token，默认6轮、Drive10轮、120秒、600 tokens，用户设定优先；[brain loop:3889–3896](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/src/freefall/brain/loop.py#L3889-L3896) 有 Stop 和超时。区别是取消试验的固定 1click/2call/45s，不改成所有权限和成本无限。
- 验收：两个此前未预置的真实界面完成多步不同操作、可见状态/真实独立新画面核验；只读/引导零输入，临界时撤回/手工干预和资源释放可核实；用户选定模型支持时真正按配置运行。

### 7. 普通云语音：当前完整句才发，不是 Freefall 低延迟/改口完整路径

- 392b `desktop/voice/continuous.py:662–663` 固定666×30ms≈20秒、静音50帧≈1.5秒；`923–936` 仅 complete PCM、无 partial；`desktop/assistant/official_ordinary_voice.py:188–190,221–224` 每个精确语段一次官方 ASR，40秒签名识别通路截止。已无每批次固定240秒/次数/语音须最后的旧限制；b851/14e 的一键原生打开后可连续自然语句，实际改口仍需前述真实 task/steer。当前长 utterance、尾静音/认知等待有可感知瓶颈。
- Freefall 实际 [voice.py:4–8,75–83,127–146,217–235](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/src/freefall/audio/voice.py#L127-L146) 每秒累计 prefix 识别，明确意图后可启动、final 纠正；[early.py:1–29](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/src/freefall/audio/early.py#L1-L29) 在尾静音期间提前转写，有新声音撤销，云端默认 auto 不开启以避免重复计费。注意 [README:127,179,327,531](https://github.com/walidboulanouar/freefall/blob/a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a/README.md#L127) Linux AppImage 原是 CLI preview，macOS 正式普通是 push-to-talk；不能把 macOS 或 native Live 场景描述成 Linux 普通现成实时语音。普通官方 ASR 是整段请求，不是原生实时音频 stream。
- 整改：在原签名 speech 流、原权限和本机轻量 VAD 内改善端点/停顿自适应、长句完整收束与顺序，实际计分 ASR 各阶段；可选云 prefix/early 撤稿时按明确已同意的原始语音收件方/多请求开销，严格旧证据过时即撤。暂稿仅用于迅速显示、可撤准备、明确纠正，未完整的语义不成为不可逆任务；真实完整任务和中途改变由现官 steer/queue 串到同一 owner，不自动重复上传/派发。不新装重本地模型；普通与后续 Live 保持分开。
- 验收：短句、自然长句/中间停顿、半句改口、旁人说话/误识、明确关闭/停止/重新打开、网络迟到，原音真实外发只在授权期间，旧输出不能执行旧目标。真实说话结束→第一反馈→ASR final→任务受理分别量，不拿本地 benchmark 或 fake STT 冒真延迟。

### 8. 本机显式长期记忆：同库已通，但测试式容量和检索尚窄

- 392b `desktop/assistant/session.py:653–657` 仅64条、每条400字符；`official_memory.py:23–25,93+` 旧 M0 命令配套上限，读取只给有限唯一 literal match，过大旧记录可能不可用；`root_memory.py:15–25,176–205` 新原 Root 显式保存/查找/更正/忘记都经同一现有本机 notes，当前读/写 CAS、来源/未知保留、重复项不误写，且 recall 不自动进入云端 recent。该真实软件通路不是无限长期记忆、自动学习或语义检索。
- 整改：原同一 notes/metadata 唯一权威，取消64条/400字符试验式业务天花板，改实际可配置本地容量、合理的单条/协议有界、分页/索引及单条记录 CAS；长文本可保存且原 provenance/锁/删除/导出原则保留。只匹配和披露本次相关最少资料，多匹配提示选择；可引用原官已有工作历史作为明确来源，不把官工作历史复制成第二记忆或默认外发全部资料。用户没有请求全库隐式记忆注入，任何扩大分享必须透明。
- 验收：超过64条、长中文/Unicode、原库无迁失、可明确检索正确条目、重复/ABA/改口/更正/forget 后源与上下文一致；原文件替换、Stop、未知写入回执拒绝重放。自动经验学习需来源、明确用户事实优先和可检查，再单独接真实可复用经验/skill；不要把普通对话都保存。

## 三、哪些保留（这些不是冗余测试限制）

1. 确切当前用户选择的原档案/工作区/收件方、模型实际能力、已配置凭据只在原授权服务内部；不重复填写，不默认扫描文件、读取密钥、截图/录音或发送私有资料。
2. 每次任务/修订/官 Session/实际语音序号与本机 owner 的真实绑定；明确 Stop 从本地先撤权，unknown effect/release 不能报已完成或自动重试，旧/重复/外部消息不能复用票据。
3. 系统原生 Portal、设备和窗口/进程归属、用户手动接管、实际释放、独立新帧核验。正常低风险明确范围可自动连续，不为每个动作重复产品级弹窗；风险升级、跨范围或外部收件方变化才真正需要核对。
4. 有界协议、配置的模型预算与成本、用户选择的工作期限；区分真实动作的保护、传输超时和首验人工预算。合理提高/分页，不取消内容解析、资源控制、当前权属和撤回。
5. 同一完整官方工作台，叩问轻气泡仅简报，原真实事件和结果驱动动画；不制造假数据/假成功，不新建第二个工作台、执行脑或调度器。

## 四、执行先后与联合验收

- **立即小调整（与后续主线并行）：** 默认配置真实复用、去重复语音/视觉启动软件弹窗、取消普通入口的人为小文字长度/误把简报作全文；普通 provider 保原配置。已有一键麦、官视觉 auth 候选不回退。
- **第一主线：** 原 Task 多根当前权属＋官 queue/steer/cancel/子树结算＋真实可见阶段，结合较长的可配置 root 历史和有权读取原官 Session 结果，实际修自然 Stop/改口/并行；不把独立 Root 变成 DSH 身份。
- **第二并行线：** 复用官 Automation 全七类/三目标/重启显式权属，以及原语音 endpoint/partial 可撤与原记忆容量/精准检索，直接现有组件和同一持久档案。
- **视觉并行线：** Freefall 实际驱动/动态多步、选窗和座席 scope、实际官方视觉路由/配置、权属/新帧/资源释放，不再仅首次单步体验。
- 软件负例先在独立分支真实验证；统一候选保留版本回退和原配置，不一小项一重启。真人联合只在明确选择的设备/权限/目标范围内验完整流，不在该文档或无验证候选冒推进正式阶段。

本单只记录固定源事实、能力差距和整改优先级，不宣称尚未完成的真实体验，不执行 API、不启设备、不修改上游/主线。
