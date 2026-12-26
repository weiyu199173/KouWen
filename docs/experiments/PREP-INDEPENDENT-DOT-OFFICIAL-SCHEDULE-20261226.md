# 独立叩问的长期任务：复用正式 DSH Automation，不增加调度器

基于负责人 2026-12-26 19:14–19:33 最新架构裁决 [b8ec97b](https://github.com/weiyu199173/KouWen/tree/b8ec97b26b958cce650301bb9d2546938a2d770b)：叩问唯一拥有身份、任务、记忆、用户授权；DSH 是可替换的执行/调度能力与原工作台。此片只冻结真实公开接口和最短接缝，不修改 CORE/TASKS、当前普通文字语音、正式包或用户设置，不启动真实调度、图/音/设备、模型、用户机。不把计划当成已实现长期产品。

## 正式已有能力与接口

锁定官方 MIT [0.4.0-alpha.2 22f5e5ba](https://github.com/deepseek-ai/deepseek-harness/tree/22f5e5ba5fe4990824a6d5101e75d752763d9ac0)，非当前云已安装实物：

- [Schedule service](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/schedule/schedule/src/index.ts#L465-L495) blob `0867eb598dc10f3ca6e6cfec884c3b8f02a01dc5`：`ctx.schedule.create(request, actorSessionId?, signal?)`、`view({id})`、`history({id,limit})`、`edit({id,action:'update',patch:{active:false},expectedUpdatedAt},actorSessionId?,signal?)`、`schedule/changed`。官 Automation UI 已有计划、暂停、历史、原会话导航，无需另造。
- [Exact types](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/schedule/schedule/src/types.ts) blob `841c66507e48f31c93869cb19dcefe182f071ae9`：after/at/every/daily/weekly/cron/rrule。叩问把用户已经明确的时区、时间、周期按**官类型**交它校验计算；after 为 `{kind:'after',after_seconds:n}`，周期为 `{kind:'every',every_seconds:n}`，绝对时间可用 RFC3339 `{kind:'at',at:iso}`。首版使用一个同一叩问 Task 专用、明确授权、真实持有的既有 session target，不默认 `new_once`、每次新 Session 或散聊 Session。
- [Runtime](https://github.com/deepseek-ai/deepseek-harness/blob/22f5e5ba5fe4990824a6d5101e75d752763d9ac0/packages/schedule/schedule/src/runtime.ts#L345-L426) blob `50aa20dcebbd2c2b86a7a28f88d70c96b36242a5`：真正 delivery 用 `createUserMessage({content:[...],source:{kind:'schedule'}})` → agent.followup → sessions.flush → Schedule 独立 commit receipt；recoverOutstandingExecution 找相同 messageId 的待收件、实际 Session 唤醒。Session inbox flush 与计划 receipt 是**两次提交、至少一次**，不能据 delivery、active/ended、Agent idle 或 timer ACK 报完成。源/手动/定时共有官准入。
- **新增关键细节** index.ts L802–825：计划 change notice 也用 `source.kind==='schedule'`，但只是 inject 下一步展示，不是本次 delivery。禁止凭 kind 或模型文字授予能力；必须官方实际 history/lastDelivery.messageId、专用原 Session/task、确切 occurrence 与持久入站回执，排除 notice、其他计划、手工输入、恢复旧任务。
- B 已冻结 [4ebce72](https://github.com/weiyu199173/KouWen/tree/4ebce72ae29c83f558a8e9879888b0c95a4ebd78) `packages/xk-agent/experiments/native-schedule/observe-current.mjs` blob `e12359e8edc263cb72f48a3888ae654200d36833`：直接复用 `observeBoundSchedule({owner,proof,scope,service,getLiveSession,scopeCurrent,authorizePause})` 的两次 exact view + 一条 history + live Session 事件、同一 CAS 暂停；始终 `goalVerified:false`。实际 AgentLoop alpha.1 事件证据的 Schedule service 是明确形态替身。更早官 rc4 三次真实重启持久调度见既有 PREP-DSH-OFFICIAL-SCHEDULE-20261224.md。当前云 alpha.2 cognition runtime 未装 dsh-schedule/storage 新包；未重复下载、未运行真实官调度。

## 最薄正式接缝及现在不能先开通的原因

官 create FIFO 内立即以 `status:'active'` 持久化、requestDrive()，ID 官随机。无 caller-idempotency key、paused-create 或外部 owner-prepare hook；AbortSignal 只在持久化之前检查，取消不能回滚在途提交。直接让普通配对 Agent 调 schedule_create，配对插件未存在／DSH 重启后可被官方恢复并启模型，违背独立叩问本地 Stop/跨重启许可。因此普通标准 preset 的全部 schedule tools 不能直接视作叩问长期权限。

1. 模型只提出计划，非 timer 许可。本人明确长期目标、范围、接收能力、时间/时区、执行还是提醒、费用/风险、是否跨重启继续，原 Host 才创建独立 Dot 主 Task。长期关联与单一 foreground 工作分离，沿原 SQLite/profile owner/任务 revision 加最小执行链接：本地 Task、已批准快照、专用实际 Session、官计划 ID/updatedAt、每次实际 delivery 的状态及未知锁。**不是新计时/重试/调度循环**；具体持久任务表由原 RootOwner/账本负责人统一。原 local reminders 不再重复同一官 timer。
2. 原官方 preset/guard 必须随专用 Session 每次激活都加载且默认拒，包括 DSH 单独启动、无叩问 pairing env、崩溃恢复。先提交本端准备/当前授权，实际证明 guard 拒未确认 delivery、旧/混杂/越界工具。当前普通临时 apply 中的活owner尚不能证明此事。没有常驻/恢复准入，create 保未开放，不先创建 active 计划再希望立即暂停。
3. 相同真实 guard Session 就绪、授权和 preparing 记录先提交后，接原服务的最薄调用如下（仅接口示例，未装/未运行）：

```js
const created = await ctx.schedule.create({
  title: approveSnapshot.title,
  prompt: approveSnapshot.prompt,
  timing: approveSnapshot.timing, // official types, not JS timer
  target: {kind:'session', sessionId: sameDedicatedOfficialSession.id},
}, sameDedicatedOfficialSession.id, ownerAbortSignal)
```

   直接核返回真实 id/target/approved title+prompt/actual timing record/createdAt/updatedAt/status 与本地 preparing Task，保存 exact association 后读回。响应丢失、late、owner变、关联写未知：不可重试 create，不按目录名/最新记录猜；专用 guard 仍拒未来执行，由本人在正式 Automation 对账可能已经创建项。不向模型广播全部计划或其他私人历史。
4. 每次真正 delivery 仍由官 runtime 投递。叩问验证 exact lastDelivery/history.messageId/targetSessionId/occurrence、原 live Task/rev/授权和本次尚未消费的持久回执，才允许对应真实官执行。schedule/changed 与现有观察器是事件/查询接缝，不自行按时间醒来。先实际证明“Session inbox 有消息但官 schedule receipt 尚未 commit”的窗口默认拒真实工作；需要时在**已核官 receipt 后**由原 owner 一次释放原待办收件，不把可能已执行的不明输入再次 prompt。重启未有持久许可不自动执行；有明确持久约定仍重验当前目标/预算/接收方，任何新计划/重启不继承实际设备 grant。
5. 直接复用 4eb observeBoundSchedule，主 Task 表示计划已创建、等待、投递、正在执行、结果待核、停止/未知。官 executionActive、消息已投递、idle 均非完成；真实子智能体按原 root+child tree 的对应本次 occurrence 观察和独立核验，不等待全局会话。每次 occurrence 的真实结果与长期 plan 活跃状态分开。原 Stop **先**撤本地执行权并禁晚复活；未来计划走同 id/version 官方 CAS pause（4eb 当前只允许非运行 future pause，运行中进原专用当前轮 Stop 并核实，然后暂停未来；本地已先拒新投递）。unknown 诚实显示，绝不删除其他计划或整个工作区。完成后由原官 Automation 显示真实同 Session 历史，小球只三泡简报。

## 本轮证据与下一完整验收

此为可直接交给 A/B 的官方服务/任务接线合同，不提交另一 scheduler、虚拟已创建脚本或默认工具。当前独立 root 自由键/麦、直接答复和官委托先最快接通，不把长期授权/桌面控制冒通过。下一批同一次验收：真实 alpha.2 Schedule 与持久门；明确批准无副作用单次及周期、自有原任务、真实创建与 delivery、模型/任务回执、同计划同 Task Stop、重启/收件前后断点/不明提交。当前无适用真实 Schedule runtime 和用户明确许可，保待验。Win/mac/Linux 输入、数据外发、Live 不从计划授权隐式继承。
