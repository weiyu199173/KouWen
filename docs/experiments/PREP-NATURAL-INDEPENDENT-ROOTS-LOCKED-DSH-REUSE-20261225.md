# 同次唤醒独立多委托：锁版 DSH 可复用能力与最小真实 FIFO 接缝（只读设计）

## 本次基线与结论

读取真实 main [52156d1](https://github.com/weiyu199173/KouWen/tree/52156d119703660b98eec088ccdc89fb5ce946ca)
（开工时连接器核 main 同 SHA），CORE R2 02:28 新要求、R3/R7、TASKS、
PROJECT-STATUS、原 DSH/Host/SQLite/连续源及 A 的
[在途单根实证及独立根缺口](https://github.com/weiyu199173/KouWen/blob/527f44f/docs/experiments/PREP-NATURAL-ACTIVE-ATTENTION-INDEPENDENT-20261225.md)。
**这里不是新增代码、许可或测试通过。** 当前单根、明示前根结束后新唤醒才继任的
有限多根、Team 同根分工和真正同次唤醒多根并行是四个不同场景。

推荐原 Host、原 DSH 运行时基座、**两个独立根的受信真实 FIFO**：A 已实际执行，
B 被真正独立登记为待执行（不是 A 的修订/子任务/执行成功），A 结束后 B
从同一仍有效的语音会话/全局额度真正准入，B 结束之后才可能待命。
本阶段仍一条 active 执行 lane、一条真实输入 owner；不承诺同时调用模型、
排队期间任意交错修订、真实语义理解、语音本人或设备操作。禁止为此删除现有
单槽门、把第二个根伪装为 Team child，或启动另一套 Agent/调度服务。
下面的官方源码事实比通用 SDK 举例更严格，特别是锁版取消边界。

## 1. 首选：锁版官方 Session/Agent 协议，不替换当前基座

### 实际核读的版本与来源

本次在云只读内存取得官方 registry 的 **原 package-lock 精确 rc.4 源码 tar**，
未安装、未执行 JS/运行时，逐 tar SHA512 与
52156 的 package-lock（blob 70f0f3ab544ae7f0355858633250fa0a1ca78281）
相等，package.json license 均为 MIT。其中 package 内 `src/` 直接核读。
官方资料入口 [SDK Client](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/sdk/client)、
[SDK Server](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/sdk/server)、
[Agent](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/core/agent)
随 upstream master 变动，仅作索引；以下接口结论来自锁版而非 master。

| registry 精确包（均 0.3.0-rc.4） | 实际 tar SHA256（辅助复核） | package-lock SHA512（base64，已比对） |
| --- | --- | --- |
| [dsh-sdk-client](https://registry.npmjs.org/@deepseek-ai/dsh-sdk-client/-/dsh-sdk-client-0.3.0-rc.4.tgz) | b762374041da25524d736024ceb3f488a2a66a080d1ac1cc74478a8187c4730c | oW/46fbZEbFu1zypCjonI2CVk+8z6/G3xc2w11mZgfKj3dtZbxdAd2x/Ca1OCrRzRP7zdvCQ2F+S6/HW8MP8aw== |
| [dsh-sdk-jsonrpc-server](https://registry.npmjs.org/@deepseek-ai/dsh-sdk-jsonrpc-server/-/dsh-sdk-jsonrpc-server-0.3.0-rc.4.tgz) | 54345bdb606e83575efa9f9c57ad13e650bf29edec4052aba241d57cc77d2520 | FGn9dLNtiLBuFFghYfJwDvToSrh7ttvEqiZHohG2jCSE4cpep0AghyxxdHCXYelUrnYk82DbrmQ0NjE1F/wIGw== |
| [dsh-sdk-protocol](https://registry.npmjs.org/@deepseek-ai/dsh-sdk-protocol/-/dsh-sdk-protocol-0.3.0-rc.4.tgz) | df99748b9773cd0119f19b90af3322e1d9544a25194202c4f129c22c8e7858a5 | COTFZ9CgVRGyJdM6z94okty0e1Rlyt4lJC9NsGX7WE6mUBkWXXSk/9AZ5Z3fvj8WrrqlU/c44Nhx2W88RrgtMQ== |
| [dsh-agent](https://registry.npmjs.org/@deepseek-ai/dsh-agent/-/dsh-agent-0.3.0-rc.4.tgz) | 447c96f41087388da5325ce19c75ce4209122acd0d77dc25ed530dd55d043ca2 | Qlhtl2cExNJfN+Zd5HMtHHkknbQzrNDr0G9rwip3ZfLrfw2q4w6RWg5iFp6Dn0+gdY1Y/OGU4VnWxFwGi1/tug== |
| [dsh-subagent](https://registry.npmjs.org/@deepseek-ai/dsh-subagent/-/dsh-subagent-0.3.0-rc.4.tgz) | ffd555fe4baa50b2bcfcc44fcc5102de13ca305285eec61977ec658cb3dfd9b1 | VvDoZMTH4tRUr8i1TXzyvcLwtz+shXrTuDOPlOdCkvrPYRBMfHak6ydCQ6DIrgxXN14Fq4P8CtOTHeBeWUlSAw== |
| [dsh-tool-session-control](https://registry.npmjs.org/@deepseek-ai/dsh-tool-session-control/-/dsh-tool-session-control-0.3.0-rc.4.tgz) | 040eb3d2183c7f3d48b4bcd4a4b66815f87418e056e25e7dec47fff7f0291d99 | Ejk6YSMLDI7AxBrhqchkEZeEjm9ktqGOTNAzrZzuVh0vwZUozxFakqz4PRBzmkNsvmxKME0QzClGiJ0qqw6/oQ== |

可复核方法：读取 `packages/xk-agent/package-lock.json` 的对应
`node_modules/@deepseek-ai/<name>` 项，按 locked resolved 取 tar bytes，
SHA512 base64 与 integrity 严比，再用 tarfile/只读 archive 查 `package/src/...`
及 package.json。不运行 npm lifecycle、不安装 node_modules、不调用模型。
本次无源码复制进项目、无许可变化。

### 官方 Session 实际能做什么

- `dsh-sdk-client/src/api.ts:100–120`：`harness.session(id)` 只是 lazy handle，
  本身不创建 runtime Session 或让任务开始；`resumeSession(id)` 才明确恢复已保存
  的 Session（不直接 prompt）。不同未知 sessionId 经实际 prompt 在同一 runtime
  建不同根。`src/client.ts:358–366` 的 `client.prompt(sessionId, blocks)`
  返回消息 ID；锁 `dsh-sdk-jsonrpc-server/src/server.ts:152–153, 363–383,
  706–724, 768–776` 实际是 sessions、sessionCreations 两张 Map，
  getOrCreate 以 sessionId 复用同一创建 promise，`agent.followup(message)`
  进其自身 Inbox，返回 messageId。多根不是 Team children；服务的通知有 sessionId，
  官方已有同 runtime 的独立 Session 机制。
- precise receipt：SDK `src/api.ts:180–224, 365–387` 以匹配的 durable
  `agent/inbox/spliced` 插入 messageId 开始观察，取随后同根已提交事件中最后公开
  assistant 文字与 turn/end。`RunOptions.onNotification` 文档明确 interval 可混有
  同 Session 其他输入；`run`（264–304）走 queryInput 的原语法、正常 prompt 分支
  见同根 status=idle 即返回，不是把末文字因果分配给任意新消息，不是全树完成。
  保持现原 user goal 前缀/输入边界，**不把自由口述变成 SDK 原生 slash 命令入口**。
  同一根同一活动期不得并发提交两个未区分因果的 prompt；
  不得因 subscription 断开或 timeout 当作远端撤销/自动重新 prompt。
- `subscribeSessionTree(id)`（client.ts 476–487、519–545）是客户端根据真实
  `subagent.started` 维护 lineage 的过滤，不是权限隔离或完成证明；
  允许同 runtime 并列根各有订阅，仍需 Host 验
  exact root/rev/turn/messageId/序号、已授权真实工具、旧通知拒绝。
  `server.ts:477–494` 的 `session/wait` 等此 root `whenIdle()`、
  已有子树 `waitForTreeWork(agent)`、复核 session seq 和当前 agent 与 failure；
  不等待整个 runtime，也不能将 idle 当业务效果成功。官方 Team 的已证子树
  DAG/账本/实际终态判断继续复用（本库 PROJECT-STATUS 4.3 的固定回环；
  一项复杂委托，不是另一个独立根）。
- **锁版重大限制：无 per-session stop RPC。** 真实
  `dsh-sdk-protocol/src/types.ts:216–224` 请求表与
  `server.ts:649–701` dispatcher 只有 initialize、session/prompt、
  session/query、session/resume、session/wait、working-directory get/set、
  shutdown；没有 session/cancel、session/dispose、session/close。
  `client.ts:428–442` 明确请求 timeout 放弃本地等待而非停止服务端工作；
  关闭 subscription 只是读侧脱离。 `client.close` (489–516) 的 shutdown
  与最终进程回收、`server.ts:617–636` 对全部 records
  drainDescendants 并 dispose 所有 handles，是整 runtime 清退。
  **不能用 Promise.all(session.run(...)) + harness.close() 充当独立根止损。**

### 未来真实并行需要的窄 host-owned stop seam

实际官方内部能力已存在，不必重写 Agent loop：

- `dsh-agent/src/runtime-types.ts:205–221` exact Agent.cancel 默认清自己的
  已排队/steering 工作并取消当前 activity；无 active activity 的 cancel
  不会给未来 activity 建永久 veto；whenIdle 跟随整个 agent activity、
  不标识具体消息结算。先由 Host 用不可复活的 exact root/rev/cap/owner veto
  阻新授权/旧回执/新输入。保持原共享 Stop 未确认不重试或改写完成。
- `dsh-agent/src/index.ts:180–195` registry create/resume 返回
  `AgentHandle{agent, dispose()}`；创建者持有 disposer capability，
  停循环、等待退出、注销 Agent/Session、清 scope；`ctx.agents.get(id)`
  只给裸 Agent，不给这个 disposer。SDK server 当前私有 SessionRecord 才持 handle。
- `dsh-subagent/src/index.ts:442–446` 已有
  `drainDescendants(parents: readonly Agent[])`；
  `manager.ts:306–319` 只对 registry 的 exact live root 增 closingRoots，
  封新子、撤该 root 的 pending materialization、dispose 其 resident 子集。
  `manager.ts:1245–1286` 子 handle cancel(parent) / whenIdle / dispose，
  外部子 abort / dispose，teardown failure 另保。它不负责独立兄弟根；
  missing/foreign root 被过滤不能作为成功回执。开始前后须独立核
  exact runtime root、实际所有者、当前 active agent 和真实本机/外部子清退；
  `drainDescendants` 后不能假设旧 SDK root 能重新开放子任务。
  其 `waitForTreeWork` 272–303 亦仅根选定的 descendants 活动观察，
  不能替代父最终事后验证。
- 若后续真正共享一个 runtime 多根并行，再在**已有 SDK server 的真实 owner
  record**建最窄受信私管近端入口：绑定 Host 原 exact task/rev/request/session
  generation 与其实际 AgentHandle，独立撤本地权限，针对该 root 调用上述
  官方 cancel、封子树/等待真实 idle、drain、dispose 的正确顺序并验证。
  未证/超时保持未知、不得自动复活重试；同时运行的另一独立 root 不中断，
  全 runtime shutdown 仅用于真正整会话/进程退出。不是现在已有的 SDK RPC
  或产品操作 API，不暴露给模型/renderer，不直接填高层 stop route；
  复用前须实际锁 SDK 双根+子树本机 TLS、并发与异常清退测试。
- 锁 `dsh-tool-session-control/src/index.ts:69–71,109–127` 真实模型工具
  `session_send_message` 为 independent host，通过 sessionController.resolveAgent
  可命中另一 Session 再 steer。官方 [tool catalog](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/tool-catalog.md)
  描述跨 Session 能力；它不是本机 root/项目授权检查，不能为多任务把这个
  全局工具打开，不将其他任务 context、身份或许可交给模型。

## 2. 官方 Schedule：仅以后授权的时间触发，不是今日同唤醒立即队列

锁 `@deepseek-ai/dsh-schedule@0.3.0-rc.4` 的 package-lock 是 MIT /
SHA512 `M1Zu+VTZA0ZZH/8ax5LrB4N3W6/RKP69FaDbc6rBFurRX+8UTdzi7PgfpHGHAjyG1eUt0Jwu5G+oDHiwUGFcLQ==`；
本轮再取其官方源码 tar 遇 URLError，**未重新核到 tar**，不以 master 冒充锁版。
上一轮项目确切锁版的真实软件回环
[223442d](https://github.com/weiyu199173/KouWen/blob/223442d9eb488f3ddab197e791ca6382ba6a00ed/docs/experiments/PREP-DSH-OFFICIAL-SCHEDULE-20261224.md)
已实际三个 SDK 启动、同一临时 HOME、两个 127 POST，ScheduleService
create/edit/history/旧 CAS 冲突、暂停/删除、错过多期合并及唯一 durable
inbox receipt。官方 [Schedule 文档](https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/schedule/schedule)
支持不同 Session target；交付回执不是完成，且恢复可能唤醒旧 inbox。
复用其已证时间触发/持久观察与 CAS 思想，待业务真正获准后台定时再接原 Host；
**不要把当前即时独立 B 当成自动 schedule job、恢复旧权利、创建第二调度器或
开启 dsh-tool-schedule**。初期无自动历史 resume。

## 3. NOCA：只借已经评估的单物理资源 fence，不借其 planner/服务

固定 [NVIDIA NOCA 0807956](https://github.com/NVIDIA/NOCA/tree/0807956d52a0da2664259973ceb5d1e9122dd00f)
（controller Apache-2.0，[LICENSE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/LICENSE)）。
本轮重新精确只读：
- [physical_input.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/physical_input.py)
  blob b09837912690507dd88adac77bd0e344053f4dbe，660–710 acquisition
  在同 `desktop_resource_key` active 或 cleanup_unknown 时不能取得新 token，
  后者直接拒；cancel/deadline 再核。1030–1058 release 先撤 owner 但 held keys/
  buttons 或 native dispatch 未清使 cleanup_unknown=true，再有界实际 cleanup。
- [core/scheduler.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/scheduler.py)
  blob 3022c5680a2af32920c93772f3ebd61630fcf388，198 描述单进程资源仲裁，
  368–463 acquire 根据 principal/run、exact cancellation_id、claim 注册、
  deadline、队列容量和实际 grant，不以任务排队数量取得键鼠。
  [coordinator.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/services/coordinator.py)
  381–399 / 597–669 对同计划明确 acquire/release resource & physical token。
  与本库现有 [NOCA 评估](../NOCA-REUSE-ASSESSMENT-20261224.md) 一致。
只复用这些设计/负例：多个任务的只读处理和注意力不等于多个全局输入 owner；
旧输入未知、焦点不明、父权失效、新意图可能冲突时输入 lane 立即停，
真实 release 之前不得交接（其他不冲突的已获准后台目标可保留）。
保持原 true Scope/linked claim/前后像素/原平台授权及高亮，不能以 NOCA scheduler
替换原 Host/DSH、OpenShell/VM 或自动打开全局工具；本次未复制 Apache 源码。

## 最小第一阶段：来自同一真实 Host 的受信 FIFO 登记/activation CAS

对照 52156：
`desktop/assistant/delegation.py:115,138,161–191,289–355` 的
`slot=1`、原 `start` 创建 Owner/taskId 后 INSERT OR REPLACE、旧
`_dsh_live_creator` close，pause/revise/revoke 只该 slot。
`desktop/host.py` `_bind_dsh_onset` 及 `_ask_dsh_locked` 使用 exact
`_dsh_task/_local_reply/_native_text_brief`；原
`continuous_voice.py` `on_onset/_natural_standby/_idle_return` 针对单根；
`natural_dsh.py` active ticket + `seal_root`，现
`PublicSearchRelay._turn` 依据可信 bound ordinal/root_first_ordinal；
`packages/xk-agent/pet.ts:41–69,78–111` 原 workerScope 固定 task/revision，
`agent.ts:145–162,178–211` 一个小范围 DSH harness、exact terminal 和完整 close。
原 DshGateway 清退旧 group 才允许继任。不是把这些全变 map 或删一个阻塞即可。

第一阶段只实现/验收 **A/B 两独立根、明示可信新目标、串行 active**：

1. 语音 utterance 的本地 current/ordinal 证据仅用于完成且有效语段接受；
   已合法受理独立只读根 A 的任务/worker fence 与下一 utterance 分开，
   B 普通新意图不能使 A 接受回执失效。真正改口/Stop 对应 exact taskId
   与 revision/旧票、profile/open identity、project/selection epoch，
   歧义先澄清，不跨根默认 revise。操作/输入另须原立即安全暂停，
   不放松旧视觉/原生当前性。第一轮可用可信合成**用户显式不同意图**测试
   注册/ownership，不宣称真人语义识别；正式入口需同获准 DSH 的结构化
   语义建议、现权限与预算中验证其目标，不新增静默分类模型调用或业务词表。
   唤醒本身不耗模型轮或获得权限。
2. B 本机接受时用 Host 创建的独立稳定 root 身份、revision1、同会话/档案/
   项目/owner generation、quota slot、状态 queued 的真实登记；局部待办
   元数据可持久观察（不默认持久原音/原始语段；所需本次目标按已确认本机政策
   持有，不能由重启历史恢复许可）。**不能现在调用原 delegation.start**
   或让 B 仅占一个 task_history 观察行而声称已执行。
   继续保留 slot1 一条真实执行 lane；将来内部 `activate_queued` 在真实
   SQLite writer 事务核 B 精确登记/原档案 inode、项目 stamp、session owner
   generation、队列 ticket、额度/期限、现 slot 上原 A 确切核实终态/Stop
   与原 group 已确认退场。以 B 已登记的可信 root ID 建同 B 的 execution
   Owner（原 start 默认自己 mint ID，不能让外部提供任意ID）；原前台 CAS
   不降低。一次消费 B 的激活票才调用原受限私有 DSH worker；
   read-only UI 显示 queued 非 running，不从气泡/X取得权利。
   若 CAS/旧 owner 被替换/锁忙/前一结果未知/组清退不明，B 不发 wire，
   原状态如实待核/受阻；不假失败即成功或自动重新尝试。旧 reader/重启无
   trusted generation 不自动激活。
3. **接受位置与激活位置是不同证据，不能混用。** 同一次批次全局仍 3 个
   已接受完整轮、6M/3S、每轮2M/1S；B 入队也保守耗一个本机接受位置，
   即使以后撤回/未激活也不退款。先证 A1 -> B1 FIFO 顺序，原 worker
   仍一次一 root/rev，后继受信 proof 只能来自队列 owner 的确切已接受
   登记与原 CAS，不能伪造“用户新唤醒”绕现 single-root/successor gate。
   当前 scope bound_ordinal 算术属于既有连续 revision，**并不支持**
   A1 acceptance#1/B1 queued acceptance#2/A2 correction acceptance#3，
   却实际 wire A1→A2→B1 的交错。后续若做交错，要在同原 cap 内正式分离
   不退款的 accepted reservation ordinal 与单 activation/relay 顺序，
   每次激活仍以原 Host exact root/rev/opaque slot 一对一关联、验证最新可用
   revision、拒旧/重复/跳序，保同批唯一总额和现冻结模式语义。
   第一阶段遇尚未实现的跨队列改口/指定 Stop/重排意图须明确未支持或
   澄清并 fail closed（安全输入停止仍能立即使用），不把原
   root_first_ordinal+revision 差硬改为任意跳号。不在当前真实候选启用。
4. 会话 attention 看真实已接受同会话 roots 的完整 pending/active 集：
   A 结束只更新 A 的确切终态并尝试真实 B handoff；只要 B queued/running
   会话不自然待命，只有全部各自真实收尾、没有未知活动任务才回本地待命。
   如果未知必须安全撤本地 authority/源或期限到，明确未知/待人工核对，
   不为了持续动画违越期限。保持原真实控制高亮只读当前实际 input claim、
   本地听觉/文字后台任务不点亮屏缘。X仅通知关闭，详情/Stop须 exact root，
   原≤3可见固定泡规则不变。

### 最小独立验收（未运行，实施后才做）

- 使用原真实 Host SQLite、锁版 SDK 的私有本机 TLS/JSON-RPC 受控fixture
  和可信合成语音标记；保持一个 source 许可与一次 wake，A 实际 receiver
  被 hold，B 完整不同意图真实登记 rootB rev1 queued、A 仍 rootA rev1
  未被 pause/revise/退役，B 尚未实际 receiver，accepted2（预算共享）。
- 释放 A 的真实完整回执并验证 A root，原 group 真退出后 exact CAS 激活
  B（原登记 ID 不换、B 使用其自身会话/消息 receipt 和允许的模型/工具）。
  A settled 时仍 awake；核真实B最终回执之后才 standby，全始终同一 source
  generation；不同根详情、可见≤3、X无POST、正常 one active worker，
  队列不制造假进度或模型调用。
- 负例：A 终态未核/退出未知、旧 A/B 回执/票、B 重复激活、错误root/
  revision/profile/项目A-B-A/旧reader覆盖、埋入私密数据、scope未准、
  额外根/超过预算、过期/本地源撤销、跨队列修订或不明指定 Stop。
  没有实际效果证据时不报完成、旧语段不复活或自动重试，已受理额度不退。
  B 在途不令原前台 Scope 高亮；真实唯一 input owner 仍受所有原门，
  未知 release 拒新；无关独立任务不误清。实际同时运行及交错修订
  另需同 runtime per-root stop seam & 独立回执/资源证据，不能把 FIFO 绿
  签 R7 或产品全部多任务。
- 后续若需真正共享 runtime 并行，必须先有两不同 Session/各自
  exact AgentHandle+root/消息/组真实证据；A+其子树实际在途、B实际在途，
  仅 Stop A 后 A子树真实清退、B继续并核实，以及未知回执、资源相斥、
  共享额度、旧根迟到、scope/profile 替换、分属会话关麦不串等原始反例。
  不存在现成 per-session Stop RPC，所以不能先开启多根并发再以共享
  shutdown 伪独立停止。真实服务和本人自由交互仍另获明确许可。

**此交付仅只读源对照与设计文档**；没有实现上述登记/排队/改口、
SDK patch、实际同时任务、调度、隐私权限或任何测试执行。未下载运行 SDK
依赖、未调用真实模型/服务、未使用用户机/麦/屏/输入。现 3ffa/a55c
冻结历史和原真实有限测试额度不改。回退只移除此独立档案。
