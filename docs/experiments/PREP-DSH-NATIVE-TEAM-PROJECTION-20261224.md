# DSH 原生 Team → 原桌宠只读任务/简报投影 · 2026-12-24

父基线 [ce15349](https://github.com/weiyu199173/KouWen/commit/ce15349ea8ac546d8165e0cf17348459da2780dd)，官方锁版 SDK 0.3.0-rc.4 + 原 sdk-minimal/desktop 禁权 patch + 已验5个隔离内部 Team/子智能体插件，不改生产 Host/UI 或 CORE/TASKS。主线另已结束文字进度 25ad5d1；本独立候选只准备真实任务树投影，不签4.3，不以本机虚构接收器冒真实模型/自主电脑操作。

## 接口合同

`createTreeProjection({rootSessionId, owner:{taskId,revision,turn}})`：owner 来自当前 Host（本次纯QA使用虚构本机scope）；rootSessionId 是真实SDK私有root，不能发给 UI。先 `client.subscribeSessionTree(root.id)`，再唯一原生 `client.prompt`，保存真正返回的 messageId；`bindReceipt(messageId)` 后才消费队列。只有root的 `agent/inbox/spliced` 中 inserted.id 精确匹配本次 receipt，才开始观察；只看ID、不读取插入正文。每次 `accept(notification)` 成功就可 `snapshot()`：

- schema=1，source=dsh_local_fixture（不接受真实模型），Host taskId 32hex / revision、turn正安全整数；status=observing|fixture-complete|incomplete|withdrawn-locally，projectionIncomplete 显式标有界投影不全。
- root id=lead, state=awaiting-receipt|received|working|reviewing|settled|unconfirmed|withdrawn-locally。
- children 只2个真实官方直接spawn会话，私有Session身份映射child-1/2；state=created|working|settled|failed，taskIds按实际Team账本关联。SDK subagent.started仅表示Session创建；子 step/start 表示模型步骤开始；subagent.finished官方状态才表示子运行结束/失败，不把子运行返回当系统操作完成。
- teamTasks（最多2）teamTaskId: task-正整数，teamTaskRevision独立正安全整数，与Host revision不混淆；status=pending|in_progress|completed|deleted；ownerId=null/lead/child-1/child-2, blockedBy已知task ids、ready仅pending且依赖均completed。仅root本次官方team/task version2同teamId且CAS连续记录。任务标记完成是Agent Team账本状态，仍需父核对；不读/传官方subject、description、write scopes、工具参数、结果、推理或密钥。
- events sequence 从1连续、最多48，stage为 root_received/root_step/child_created/child_working/child_settled/child_failed/task_pending/task_update/task_working/task_completed/task_deleted/root_review/root_complete/root_incomplete/root_withdrawn；childId或teamTaskId+teamTaskRevision为真实的有界别名和任务身份。title、summary是固定诚实进度话术与泛称子任务编号，不采用任意模型文本。仅失败、真实Team登记完成/删除、父级真正结果或撤回固定，其余临时。现有宠 briefing `projectFacts` 可将同 scope 的 sequence 映射现有 eventSeq；同提交路径只给一父任务行、详情列真子与teamTasks，不把进度卡当任务数。真实几何、3张上限、X仅关闭通知沿用原宠，未接生产。
- 官方 root 普通 idle/turn_end 都不能独立判完成。finish(proof) 必须 Caller 真正 session/wait 成功（server等待根及管理的全部后代）、同root和Host scope、独立核对的最终根文字、root completed turn/end在root最后 assistant/message 之后，且不早于最后子完成，2子成功settled与2 task完成，未投影溢出。fail(proof) 仅本轮整树等待返回但结果不全，withdraw(owner)先撤观察，同私有SDK关闭整棵树；退回后旧事件全拒，账本working/in_progress是先前观察，不应写成现仍执行。后续接UI需要在真实 Host 锁下验证 scope/current，不将本模块用于授权/执行/自动重试。

## 云端真实 SDK 合成收件实测

在前一云工作区（Node v24.24.0）实际运行同一逻辑的三场（命令见上一候选，新增 --fail）：
- 完成：14个本机合成Messages POST、两个真实子Session；7个实际官方DAG事件：A rev1 pending→rev2 in_progress→rev3 completed，B rev1 pending/blockedBy A→rev2 pending/解除依赖→rev3 in_progress→rev4 completed。真实第三子容量拒ACTIVATION_LIMIT_REACHED、旧CAS拒TEAM_TASK_STALE_REVISION；17有序简报含根、两个子及两项任务，最终真 session/wait+父虚构摘要。依赖实际ready从false到true已验证；未独立实际发出阻塞依赖 claim 拒绝反例。
- 取消：8 POST，两个实际子都已领办且后续HTTP挂起，父SDK.close前旧投影拒入，关闭后两连接均实际断开；12简报/最后root_withdrawn固定。未报父完成，已见官方in_progress账本仅先前状态。
- 失败：13 POST，B领办后实际合成HTTP503，官方B child_failed、A任务真实登记完成，整树等待虽结束但父最终未核实，15简报末条root_incomplete固定；无root_complete。原SDK五项内部工具白名单、512/off、depth1、并发2/task2/本机20请求硬限、非正式API/无真实key，JS级loopback guard（非OS权限/金额硬限）不变。
- 真实事件逐项流过投影，反例：错误prompt receipt/错误Host身份/较早或重复官方事件/其他session/停止后迟到/仅root idle、treeWait false/外部原文和Session ID均不能扩权或成为正常正文。首次发现归并 revision 字段误用后已经修正再跑通。
- 云执行环境随后重连清除临时未提交副本；此小提交根据本轮已经执行的源变更和锁定父树重新存档，代码合同/三场逻辑相同，重建树的重新执行尚待下面一提交核实，不能把先前测试称为这次重建树的验证。请先复用该稳定 schema 并保留此恢复事实。回退不采用本独立分支，不接任何真实环境。


## 只读原宠适配小提交

`toBriefingView(snapshot, expectedOwner)` 返回原 brief fact 字段 `kind:'dsh',taskId,revision,turn,eventSeq,status,title,summary,fixed`，以及可选 childId 或 teamTaskId/teamTaskRevision；外部负责原组件队列、连续上升、最多3条及 X。一个 `taskRow` 对应当前父委托，`detail` 是两个真实子/Team任务、ownerId、blockedBy、revision和ready。取消/不全 details.observedOnly=true，历史工作状态不是仍活。此层用固定标签重建标题/摘要，不采信 wire title/summary 或多余正文；拒绝错Host修订/轮次、真实接收方假冒本机、无效revision/重复seq和固定类别窜改。未把阶段历史通知当新子任务。历史事件若仅有TeamTask id/revision，不能从最新 owner 反推旧事件当时的owner；任务详情展示最新可核对归属。

重连前在同一云端，真实SDK正常场从30或31个观察快照实际映射为17有序brief facts/1父任务行/2实际子与task；错scope/source、重复/伪造标题及fixed的专门断言全部过。重连后恢复此mapper逻辑，另用纯V8确定性反例（模拟通知，仅测试合同，并非SDK实证）检查17 facts/一行两子两task，wrong scope、无tree wait拒、隐私marker不泄露、终态重放拒以及收件前本地撤回仍可固定显示。新远端树需要再执行正常、--stop、--fail三个含mapper入口，未声明云重建后 SDK 实测。生产尚未接此适配。

## 已完成重连后的精确冻结树复验

云端恢复后重新 clone 到独立 QA 目录，核 `bd128f334778cf4d1a6edb64f3485cf6736e4ebc` / tree `0fa1434d6bd212b5b85dae65b28051cb387fb071`，工作树干净。Node v24.24.0，实际 `npm ci --ignore-scripts --prefer-offline --no-audit --no-fund --fetch-retries=1 --fetch-timeout=25000` 安装 667 个锁定公开包；package-lock.json SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，不改锁包。随后实际执行：
```sh
cd packages/xk-agent
node --check experiments/native-team/tree-projection.mjs
node --check experiments/native-team/run.mjs
timeout --signal=TERM 35s node experiments/native-team/run.mjs
timeout --signal=TERM 35s node experiments/native-team/run.mjs --stop
timeout --signal=TERM 35s node experiments/native-team/run.mjs --fail
```

| 场景 | 精确冻结树实际结果 |
|---|---|
| 完成 | exit 0；14次本机虚构 POST，2实际官方子，7真 DAG 变更，31个实时脱敏快照→17个 brief facts、1父任务行、2实际child/2 task详情，A rev3/B rev4 completed，官方 session/wait=true 且真实父虚构摘要。B 初始 blockedBy A、ready=false、解除后 ready=true 再领办；未实测主动 claim 阻塞项被拒。ACTIVATION_LIMIT_REACHED 与 TEAM_TASK_STALE_REVISION 真拒。 |
| 取消 | exit 0；8次本机虚构 POST，两个子都已 claim，2个待响应的真实 loopback HTTP 流于 SDK.close 后实际关闭，5真 DAG 变更、19个实时快照→12 facts、1父任务行、detail.observedOnly=true，A rev2/B rev3 in_progress 只为先前状态，rootTreeWait=false、rootReview=false。 |
| 子失败 | exit 0；13次本机虚构 POST、实际B收到503，6真 DAG 变更、30个实时快照→15 facts、1父任务行、detail.observedOnly=true。A settled/完成、B failed/in_progress、整树等待成功返回但 rootReview=false，最终 root_incomplete 固定，未报父成功。 |

三场均执行原 mapper 所有负例（错Host修订/turn、假source、非法Team revision、重复sequence、伪造title重建/fixed拒绝、错误prompt receipt、错会话、无整树wait、旧事件/私密字段不投影），根/子Session ID、receipt、原文、工具参数和保留虚构key均未进入可见数据。复测后 HEAD/tree 与基线一致、工作树干净。此前云重连导致新树验证待定的事项已解除。此提交只补证据，生产不改；不扩大真实模型/设备/输入权限，不签4.3/4.4，原生宠 UI 的实际呈现仍由后续独立候选验证。
