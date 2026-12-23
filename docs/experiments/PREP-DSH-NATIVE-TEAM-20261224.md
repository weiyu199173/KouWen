# 原生 DSH Team / 子智能体最小隔离融合准备 · 2026-12-24

## 恢复点与范围

本次独立候选从当时公开 main `ffcf7673f8e3d947909bd202d001bc9332bacf96` 开始。STAGE 4.3、4.4 及 G2 未验收，2.2 原安全门不变。生产 `agent.ts`、`pet.ts`、Host、浮球、普通启动均未改动；本实验不成为默认或真实模型入口。任务流式简报与此真实任务树是两条不同层级的能力，不能把仅文字的一次模型调用写成两项子任务。CORE 与 TASKS 不改。

用户要用 DSH 官方真实任务与子智能体，不再自造任务/进度数据。版本锁定 `@deepseek-ai/dsh` 与 `@deepseek-ai/dsh-sdk-client` 的 **0.3.0-rc.4**，Node v24.24.0。锁包内具备：
- `dsh-tool-todo`：单 Session 模型自报计划整表，`todo/write`，pending/in_progress/completed；无逐项稳定 ID，不能作共享子任务账本。
- `dsh-agent-team` + `dsh-tool-agent-team`：Lead Session 的共享任务 DAG 与 CAS，官方 `team/task` 记录稳定 team/task id、独立 revision、owner、blockedBy、writeScopes 与任务状态。readiness 不自动启动某个 agent，writeScopes 为协作提示不是权限/文件锁；任务模型标记 completed 不等于外部操作已独立核实。见锁包 `dsh-agent-team/src/types.ts:60-109,174-181`、`task-board.ts:56-81,118-230`、`journal.ts:54-67`。
- `dsh-subagent` + `dsh-subagent-spawn-in-process` + `dsh-tool-subagent`：官方具名新鲜上下文子会话、受管理 activation、额定并发/深度、结果通知及父子归属。spawn 不继承父会话内容（由父明确委派必要文本）；fork 会继承较多历史，本轮不装。官方 control 还有 send_message、list_agents、wait_agent、interrupt_agent/服务 API，尚未装或验，后续按4.3接入，不开放网页/系统/文件/MCP工具。见 `dsh-subagent/src/index.ts:188-202,260-275,408-409`、`dsh-subagent-spawn-in-process/src/index.ts:28-49`、`dsh-tool-subagent/src/index.ts:48-106,340-358`。
- 现产品选择 **sdk-minimal** 的完整独立组合，官方 bundle 的 `cordis.patch.yml` 没挂 subagent/Team/todo；标准 `dsh-base` 有上述模块，且同时装了很多外部能力，不能为启用任务直接换整个 profile。此测试只额外挂 5 个官方插件，原 `desktop.patch.yml` 禁文件、shell、MCP、重试、上传及会话日志等保持。团队 `defaultEnabled:true` 只在这个 QA profile 生效（普通官方默认 false），maxTasks=2、maxActiveSubagents=2、maxDepth=1，子模型路由固定 deepseek-flash/512 token/reasoning off、不暴露模型切换。
- SDK 公开 `subagent.started`（session创建，不保证已执行）、`subagent.finished`（受管理本机子运行结束，非外部操作证明）、所有会话的 `session.event`（含 `team/task`）与 `session.status`。锁版 `dsh-sdk-jsonrpc-server/src/server.ts:223-278`；客户端 `subscribeSessionTree` 在 `dsh-sdk-client/src/client.ts:469-487`。普通 `HarnessSession.run`（api.ts:293-304）会在根 idle 返回，**不是整树完成**，可能漏晚到子事件。实验在发出唯一根 prompt 前先订阅树，低层 `session/wait` 等根及后代全部稳定（server.ts:470-494），再验最终摘要。SDK公开 RPC没有直接 spawn/interrupt 子 agent 方法，需官方模型内部工具或受控 Host 插件服务；用户停止本轮先关当前整个私有 runtime，官方 shutdown:618 已有 drainDescendants。

## 可运行的最小实证

从本独立分支安装原锁包（无真实凭据，按原项目 Node 版本要求）：
```sh
cd packages/xk-agent
npm ci --ignore-scripts
node experiments/native-team/run.mjs
node experiments/native-team/run.mjs --stop
```

两个入口固定合成目标，使用同一个锁版官方 SDK + runtime，唯一外部请求路径是自有 127.0.0.1 随机端口的合成 Messages 接收器，不接实际模型，使用公开的虚构保留 key。fixture 内明确验证每个实际请求的 5 个内部工具白名单（subagent、team_task_create/get/list/update），模型路由固定，512 max_tokens、thinking disabled、无图/文档、无日志/插件库存扩展。有限合成模型每次返回工具调用/虚构文字，真正执行任务、子会话、消息与 DAG 的是 **官方 DSH**，非伪造 Session 事件。通过独立私有临时 home 与显式环境；测试专用 Node preload 拦截非指定 loopback fetch 与普通 TCP，拒绝正式/任意地址、重定向；不把 JS 层拦截宣称为 OS 隔离（本云环境尝试另建 network namespace 并启 loopback，被 netlink 权限拒绝，未修改系统）。仅测试有限 receiver 最多20 POST、明确时间窗、退出清理。并发/深度、输出 token 各为单独约束，不等于真实总金额/总模型步数上限，真实接入前另做全树预算与停止约束。

实测（2026-12-24，隔离云端 Node 24.24.0）：
- **完成**：13 次局部合成 Messages、2 个不同实际子 Session。官方记录 task-1/task-2，各 `pending rev1 → in_progress rev2（各自真实owner）→ completed rev3`；第三 child 工具真实返回 `ACTIVATION_LIMIT_REACHED`，A 的旧 revision=99 更新真实返回 `TEAM_TASK_STALE_REVISION`，没有对应第三 child 或额外任务变更。两实际子 `subagent.finished status=ok`，父收到子结果后出现预期虚构汇总，官方 `session/wait` 完成。此为本机 fixture 的任务协作实证，不是云端模型自主规划/真实系统行为通过。
- **取消**：7 次合成 Messages，2 个真实子会话已各自 claim 任务 `in_progress rev2`，两子 HTTP 请求实际仍待回应；关闭根 SDK runtime 后，二者各自 pending 连接在本机确实关闭，未观察任务完成、父汇总或整树成功。关闭前停止显示准入，所有已捕获真实事件重放也拒；账本保留此前观察到的未完状态，不伪造已完成/远端撤回。
- `tree-projection.mjs` 只接受当前 root 的真实子创建关系、同节点单调 seq、同 root 真 `team/task` revision；两个真实独立任务、重复/旧事件重放、未知会话拒绝；取消后拒迟到。摘要只输出本机 ordinal、固定状态、task的本树短编号与revision，永不转发模型/工具原文、错误体、Session ID、路径、凭据或推理。它是本轮有限只读适配，不是生产任务历史或全树权限判据。

后续主线接入：在不改变“用户一项委托 / 项目 / 修订 / turn”身份的前提下，把 SDK root 及唯一本机 scope 映射到 Host；child id、parent id、task id/revision、事件 seq 作为只读事实（跨根严禁重用）。真实子级创建、模型步骤开始、任务状态变更、子运行已结束、主智能体复核后最终汇总才产生真实进度。普通进度临时流式简报，完成/中断/真待确认固定，三泡上限与关闭X仅通知。回滚/断连/改口先拒采旧事件及新启动，父撤回优先关闭仅对应私有树并观测实际退出；不能保证外发已撤回。真实模型、真实自主规划、精确子级中断、父子继续消息/恢复、长期历史、前后台资源仲裁、跨重启、动态路由、全树费用及系统权能未验，4.3/4.4/R7 仍不签核。生产默认维持现有 text-only，只有独立审核与用户明确授权才开放真实委托工具。回退不采用本分支，不启动实验；无用户档案迁移。
