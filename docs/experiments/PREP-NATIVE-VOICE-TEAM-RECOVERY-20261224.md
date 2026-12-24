# 自然语音接入可选官方 DSH Team：未冻结工作恢复记录（2026-12-24）

**状态：本文件只是恢复方案和有限的未冻结运行观察。没有新的 Team 代码交付、没有正式验收、不能据此启用真实 Team 或声称已签4.3。** 用户实际待验的独立 3ffa659 仍只允许一根自然文字委托的至多3轮、可选官方公共 Search；不因本记录扩大真实 Key / 费用 / 工具许可。此前自然多根隔离候选、已合入 main 的官方 Team 真实子会话、语音识别、权限与视觉证据均未改变。

## 已审实际可复用层

本次未冻结工作从公开 main efbb17c8ff6b01de9fba9c63352d58efc1038cf5（tree 97e6422779ac0016fc3d6a90b22561fe5332da33）开始；后续 main 21ef4e41acd256cc91af44759da8b1cf55a5ff0f 合入独立高亮/状态条/Scope 组件，未改变本次语言/Team代码基线，恢复时仍必须检查最新 main。现有 SDK 固定 0.3.0-rc.4；新云预备使用 Node 24.24.0 与原锁文件 667 个包，未安装全局依赖。

- `packages/xk-agent/team-session.mjs` 的 **prepareTeamSession + runTeamRoot** 已是真正原官方 SDK Team 会话，共用官方 admission plugin 和原 `desktop.patch.yml`、`team-capability.patch.yml`。订阅真实 session tree、绑定本轮 SDK prompt 收件 ID、观察 durable root/child/team task 事件、真实 session/wait、最终父级公开文字与转结束顺序。不能用模拟子任务或模型自述代替。
- `packages/xk-agent/team-admission.mjs` 只许可官方内生 `subagent, team_task_create, team_task_get, team_task_list, team_task_update`。实际根与进程内子会话在同一全局 llm/stream admission 同步预留；每流模型 deepseek-flash、512 输出请求上限、off，拒未知工具/身体、图/文件/context、其他 provider，不是实际金额保证或通用操作系统沙箱。
- 现有旧 `desktop/qa/native_dsh_team_loopback.py` 与 `experiments/native-team/{run,bridge}.mjs` 是固定虚构任务、2子2任务的严格验证用入口。真实 `team-worker.mjs` 配 `TeamCloudConsent` 是一条明确已确认文字、费用范围的单轮真实入口。两者都不能直接视为自然语音的通用路由；旧两子验收、真实授权、原 Team 完成校验不能放宽。
- 现有 `ContinuousFixtureSession`、`DshGateway` 明确把真实/旧固定 Team 和语音自然文字路径隔离；当前 Team projection 的严格本机完成要求2子2任务，真实需至少1子1任务。需要**独立显式假服务模式**，而不是改成语音关键词路由、强行创建子智能体或用另一个 Host / Agent。

## 已拟、曾本机接线的最小独立切片（源码未远端冻结）

1. 新可信 source 枚举 **`dsh_voice_team_fixture`**，只能用二个专属已由测试在 127.0.0.1 拥有的模型替身服务器和保留假密钥。新独立 `NaturalTeamFixtureAccess(receivers=(owned_server1,owned_server2), deadline=...)` 仅进程内能力，不接受浏览器字段，不进入任何默认或真实 CLI；exact type/owned server/地址/时限、本轮同 taskId/revision/turn/request ID/current 核验，每轮绑定一次。首 rev1、次同根 rev2，**本slice不支持多根**。两轮各预留10 stream/1子会话/1账本任务/32内部工具调用，整个批次保守不退款、合计≤20 stream/≤2子/≤2 task；旧scope未退或未知不准下一次绑定。SDK 官方 admission 保留，同时 fixture 接收器独立 `attempt(owned_receiver)` 核同一个 current/admitted 票、实际收件≤10/本轮、≤20/整批，旧端口及旧票否决。此额度不是费用或真实网络请求保证。
2. `DshGateway(..., natural_team_access=exact_access)` 只能 fake-only、native text-only、与 real Team/legacy fixture/ordinary natural text/Search 明确互斥。使用原 `_exchange`/同task/revision/turn/原私管和一次 admit；仅配置新隔离 worker。新 worker 建议 `packages/xk-agent/experiments/native-team/voice-worker.mjs`：仅接受私有环境 `XK_DSH_VOICE_TEAM_FIXTURE={fixturePort,streamBudget:10}` 加 `offline-fixture`，严格无 real flag/普通 Search/设备/任意URL，确切一轮 envelope，调用既有 `prepareTeamSession(...source:'dsh_voice_team_fixture',consent:'fictional',...)` 和 `runTeamRoot`，原 loopback guard 仅POST本专用端点。返回正文前必须真实整树终态和私有 home 正常清理。原自有 Linux worker session + waitid WNOWAIT 保留 leader / 核整个自有 session inactivity 的已验自然文字退出门用于新模式，不能只查直系子进程退出；关闭旧收件、EOF/Stop/veto，已送达不能回撤的边界不变。
3. 明确 `ContinuousFixtureSession(...natural_team=True)` 只有 exact 上述 gateway/mode chat/evidence ordered_pcm/已许可同一有序语音源；严格融合唤醒、无需固定用户句式或分类器、不默认加任何工具/真实服务。保留 原 raw complete goal、同一 root 改口 JSON、起声立刻阻断、真实终态后待命、Stop当前任务、关闭语音撤回该源；仅一根至多2完整语段（不把早前单根真实首验扩成多根或 Team）。可共用 `natural_voice = natural_dsh or natural_team` 状态/纯文字字幕/完成回调/命令门，不能让原文字 `natural_dsh` 的 Search access/outcome 或多根权限继承到 Team。新 fixture mode 只有 mic/attention/exact task Stop，typed/任意scope/视觉权限/其他HTTP操作一律拒。第三次完整目标不要发模型，不加预算。
4. 自适应完成规则**仅**上述新信任 source：真实模型可直接文字答、无需协作（0子0任务）；或者自主选择内部协作（这片至多1子1任务）。新 source 的 actual `subagent.started/finished`、actual Team DAG/task/revision/owner 生命周期继续走原 `createTreeProjection`。根必须等全部实际已建立节点/任务结束（无节点时必须完整实际文字而非谎报任何子）；新 source 的 review 要求实际父级 public text、无同块工具调用，所有已登记子/任务均 settled/completed，final root text 和已知终态顺序在最后工作之后，实际树 wait + root turn/end completed。不能因为0个子在首模型step时“vacuous all finished”虚造审阅，也不能在review后再接纳/隐去子/任务活动；异常/遗漏/未完/非法拓扑一律 incomplete。例如单子任务 actual pending rev1 -> claim/in_progress rev2 -> completed rev3，以及 actual child created -> working -> settled；root最终内容不代表外部事实/电脑操作。未被选中的 Team 完全不创建子或任务。
5. 同原 Host/任务列表/共享≤3气泡/UI历史，不能另造状态机。Host snapshot exact可信配置位 `dshNaturalTeamFixture`，只在新 fake-only source 由原Gateway产生；私管归一 `team_observation.normalize_team(...,source='dsh_voice_team_fixture')` 和 `task_history` ticket 固定同 source，历史 read 对本机 receiver 已验证持久 tree 的 source 分开核，避免一条新记录致旧全历史消失。JS `task-briefing.teamFact` / history 重建和原 `pet.js` 只认该显式 source 和 exact task/rev/turn。0子0任务终态标题为普通「DSH 文字答复已返回」，明确未创建子/任务；1子1任务显示真实子树。旧 `dsh_local_fixture` 仍必须2子2任务，旧 `deepseek_team` 仍按原规则。历史旧revision中相同 child-1/task-1 不得与新revision串，旧固定不会被自动替换，X只关闭通知不发命令、不授权、不删任务。

预期独立小变更范围（均曾在临时 worktree 接线，未保存成可读取提交）：新增 `desktop/assistant/natural_team_fixture.py`、`packages/xk-agent/experiments/native-team/voice-worker.mjs`、`desktop/qa/test_native_voice_team_fixture.py`；窄改 `desktop/assistant/{dsh,continuous_voice,team_observation,task_history}.py`、`desktop/host.py`、`desktop/pet/web/{pet,task-briefing}.js`、`packages/xk-agent/{team-admission,team-session,team-projection}.mjs`。先独立冻结最小 admission/producer 和新 fixture capability，再逐层恢复 Host/SQLite/UI；不需要重造之前通过的合成语音或本机首验资源。新增接受范围必须保持只假服务，不提交真实密钥或录音。

## 有限实际运行观察（不可当已冻结的验收）

受信合成有序源事件/原 WakeDecision，**没有真实音频或ASR/KWS测量**；原 Host、原官方SDK和两个自有127模型HTTP替身实际运行，没有真实服务、人员/电脑输入。模型替身脚本仅决定测试场景要直答还是发官方Team工具，并不知道产品的预设业务种类。真实SDK调用工具创建子会话和任务，子运行与账本事件是实际官方机制，不能称真实LLM判断。

- 在当时未冻结改动上，原 Node Team admission/projection/reply 回归 **12/12** 通过；之后原三个JS UI受影响组 **78/78** 通过，另 Python改动可语法编译。没有完整最终合集回归。
- 唯一观测到的集成成功项：`test_child_inflight_onset_changes_revision_no_old_tree_completion ... ok`。原测试真实SDK使rev1一个child/一个task处于in_progress且其模型请求实际被独立接收器hold；超过fixture测试特设1秒idle仍awake/current。下一已授权完整语句使同root rev2，官方实际1child/1task真实创建、领办、完成、子运行settled、根完整wait/review终态；旧端点能力否决，旧结果不成为当前终态；原测试断言两轮reserve20、实际请求不超过20及与接收数一致，无替身收件异常、同语音源退出和原自有worker组核验。**没有已保存的确切实际请求数/完整日志或精确提交树，不能把这一次 ok 提升为可复现最终验收。**
- 同一测试命令接着进入 `test_confirmed_stop_retires_actual_child_while_same_source_waits`，随后云执行器断连且恢复超时。重新连接后整个独立未提交工作树及安装的临时依赖均不存在；commit尝试未执行成功，旧进程回执无法取得。**该次Stop未核实；同Team-capable SDK的0子直接答→1子协作正例、明确第三轮拒绝、旧UI/持久历史与真实请求计数的独立B回归，均未获冻结证据。** 不应再把任何新增Team能力描述成已交付。原已合入main的官方Team隔离证据及3ffa真人首验没有丢失。

下一次恢复先以最新公开main重新检查上列接口；优先复用明确 fake-only 入口与小步可恢复远端 checkpoint。模型替身真实锁SDK复验顺序：0子直答→同根实际1子1任务（父核验后完成）；child流已送/仍在途时真实语音起声改口同根新revision（旧回执不采用）或exact Stop（同源待命）；第三句及跨根/伪造票拒绝，预算不退款；旧两个Team source回归及新真history/raw JS投影、≤3、旧详情/当前详情/X零命令。无需让用户重做已经通过的本地连续识别；其当前3ffa真实单根文字/Search首验不被本工作阻塞。真人/真实Team费用及更广工具能力必须另行明确授权、验收与主控复审。
