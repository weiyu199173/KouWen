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
