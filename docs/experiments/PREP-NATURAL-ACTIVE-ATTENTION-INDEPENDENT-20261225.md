# 2.2 / 2.3：同一语音注意力的在途任务与终态，独立定向复核（2026-12-25，UTC+08）

## 冻结范围和实测

基线：`5f7c9c701a3ad9bf928ee45d41cfd2bcd1f58721`，树 `9cc51ee704e3cf51482e7fd7331906fee666553b`。实际测试从该 Git archive 另建私有临时目录，只新增测试。未改生产源码、真实首验候选或授权。此结果是原 Host、真实临时 SQLite、真实私有 loopback HTTP 与自有 HTTPS/TLS 替身、真实原 Web JS/模拟 DOM；麦克风、声学事件及 SDK 私管 exchange 由已有可信合成夹具替代，不是实际声学识别、真 SDK、真窗口/显示/输入、互联网模型、公开 Search 或用户实机验收。未重新安装 SDK 或权重。

原自然会话本次仍是**单根**，采用实际入口默认 5 秒空闲阈值。合成完整口述得到原 Host 接纳，首个实际本机 M tool_use 和 Search 回执均验证；测试在 SDK 私管替身上故意保持该真实任务未终结，5.330 秒内每 50ms 左右实际采集 Host 快照，全部原任务相同、awake/listening=true、idleReturns=0、waiting、无终态、controlAuthorized=false、无私页 platform/Attempt。期间没有新语音。然后第二次真实本机 M 已发至自有 TLS 替身，按现有 3 秒本机夹具超时确实失败，2M attempts/1 validation、1S attempts/1 validation。只有原 Host 接纳终态失败后，原源才正常返回待命，独立 idle 累计仍为 0，0 accepted answer / 1 failure，source 开关 1/1；没有重试。真实三份 Host 快照以 stdin、内存传给原 split-DOM fixture：进度仅简短在途泡、最终一个固定“本次未取得答复……可能已经发送”，详情为当次未核状态、无“已完成”假象，X 零 POST。**1/1，9.059s**。

另按精确基线原已有用例定向复验 **6/6，0.437s**：
- 单根未知 Stop 不续原根、whole Host teardown 不重试与不改写未知终态、正常关闭仍按原任务确切 Stop 一次，共三项。
- 仅实际原已用 input Scope 仍不够、原 linked claim 当前时才有 V5 可信投影；错误 receiver/未确认父权拒；已有视觉 Scope 的 Host 拒绝当前普通连续会话，不能静默升格，共三项。实际测试仍是虚构 profile、替身 backend/父权、原本机 SQLite/Scope/claim；无屏采、输入或真实模型。

未发现上述路径生产软件实红。注意真实用户第二轮诊断没有 DSH 完整语段/实际电脑操控；不能用本证据解释未知具体录音、也不能用本地字幕或文字任务假冒 V5 接管。原真实候选 `3ffa` 与后续真人试验档保持不变。

复现（基线原代码 + 本档随附测试；Python 3.12.16 / Node 24.24.0 / 本机 OpenSSL）：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v desktop.qa.test_natural_active_attention_independent
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v desktop.assistant.test_natural_unknown_stop_independent.SingleStopIndependent.test_single_unconfirmed_stop_must_not_resume_same_root desktop.assistant.test_natural_unknown_stop_exit_independent.UnknownStopExitIndependent.test_teardown_after_explicit_unknown_does_not_rewrite_old_task desktop.assistant.test_natural_unknown_stop_exit_independent.UnknownStopExitIndependent.test_normal_active_teardown_still_stops_own_actual_task_once desktop.native.test_takeover_scope_projection.ActualLocalScope.test_used_scope_not_enough_without_actual_claim desktop.native.test_takeover_scope_projection.ActualLocalScope.test_no_text_only_fixture_or_unapproved_parent_projection desktop.native.test_takeover_scope_projection.ActualLocalScope.test_original_continuous_session_still_refuses_visual_scope_host
```

## 本人 02:28 最新需求与明确缺口：跨独立任务生命周期，不是多次串行换根、也不是改口

本人要求同次唤醒，A 仍在办理时可另下独立任务 B；A 或 B 一项完结不休眠，直到此会话所有活动委托均真实终态或明确停止。只有真正改口才修订其原根。文字/后台任务不触发真实操控高亮，仍有真实获准操作时才显示原 V5 接管。

逐源检查，当前不具备此能力，不能把本节第一项在途单根成功当作多任务验收：

1. `desktop/assistant/delegation.py` 的 `dsh_delegation` 持久行是 `slot INTEGER PRIMARY KEY CHECK(slot=1)`；`start` 明确 atomically retire prior foreground、`INSERT OR REPLACE ... VALUES(1,...)`，同时关闭前一 `_dsh_live_creator`。 `current_in/state/current/revise/pause/revoke` 全以此唯一行、profile identity、project stamp、revision 及 owner witness 判定。把另一个 root 放入 slot=1 会退旧，不是并发。独立的既有 task_history 只是观察档，不可当执行登记。
2. `desktop/host.py` 以单一 `_dsh_task/_dsh_profile/_local_reply/_native_text_brief/_task_history_ticket` 等字段及 `_task_matches` 保护当前 exact root。`_bind_dsh_onset` 对当时根立即 pause/detach/reset，`_natural_predecessor_locked` 只有旧根真终态/确切 Stop 后才允许新根。不能仅去掉“前一根已结束”门或换成字典就声称安全。
3. `desktop/assistant/continuous_voice.py` 的 `_task/_turn/_completed_natural` 亦单指针；普通自然模式将下一完整目标委托到 `revise=previous`；新起声先置旧 turn veto，`natural_completed` / `_natural_standby` 针对单根。_unoccupied_attention_locked 与 idle 目前在途单根正确，但没有“会话所有活动根”的真实集合。
4. `desktop/assistant/natural_dsh.py` 的 `_active/_last/seal_root/reserve_local` 以及 `public_search_wire` 的可信绑定序列, `DshGateway` 的独占本次 worker/当前 request/scope/旧 group drain 是明确设计的单活动资格。现 true-multi 候选只允许真实终态/Stop 后 **新唤醒**的继任，绝非同时运行。共享三完整发言、6M/3S 及 deadline 是单批实验硬预算，不能因增加独立任务数重置或以另一进程绕过。
5. 已有官方 DSH Team 的真实 root 下 child/task DAG、共同终态/父子停，属于**一项复杂委托**的分工；不能把新用户委托吞成旧 Team 子任务，不用第二 Agent/执行主体。原 `desktop/scheduler` 本地观察/调度能力与官方 DSH Schedule 的已冻临时 HOME 实证，均未将自然语音接为多活动 root/真正并发生命周期。`visual_progress` 的 linked claim/current/checkpoint 也是明确单前台 slot，正是只允许一个获准当前输入 owner 的安全边界。V5 从 `TakeoverScopeProjection` 实际原 input grant、实时父权、BoundScreen/ForegroundScreen 与独立 linked claim 读回得到，不是从“会话还有一任务”、用户说话、模型文字或历史恢复来点亮。

## 最小可行推进（设计，不是此次实现或新授权）

- 保持同一原 Host／同一人格与已授权 DSH 服务。一次完整语句先作为**独立会话 utterance**，不自动成为旧任务修订。借已许可原 DSH 语义能力建立区分独立新委托、针对某个现有根的明确改口、对话/澄清、确切停止的结构化意图；不按关键词分类，不猜受影响根、不额外静默发模型分类请求。模型只能提出对当前已展示候选任务的语义关系；可信 Host 对 scope、exact profile/selection/project、会话 generation、root ID/revision、当前 owner 与允许范围重新校验，歧义时澄清。真实工具和操作必须仍受权限/预算，模型意图不能授予权限。起声依旧可以即时 veto 尚未提交的旧语段和可能危险的输入；不能把所有已接受独立只读任务随新语段永久撤销。受影响尚未确定时安全暂停潜在输入，不从含糊话恢复旧副作用。
- 先做**排队但独立有根的真实最小纵片**（同 Host/原 DSH 原调度接缝，非假进行动画）：A 在途时 B 明确作为独立根被接纳、真实显示待办，原 A 未被 revise/retire；受限 worker 可先串行，A 真结束 B 由同一原真实队列准入，无第二次唤醒、无额外预算。因为现单槽包含前台执行权，不能先用 `delegation.start` 假造 B 以致 A 被淘汰；需要独立根登记/移交事务，以同一原 Host 管理的活动集合和持久 owner/任务状态作为真实依据。尚无可靠注册及调度实现，不提前交付。若后续真正要求同时运行，再正式扩展单槽 schema/Host current/历史与 request-scoped worker 所有权（完整迁移、旧读者 fail closed）；沿原 DSH SDK 的已证 Team/调度组件能力、避免第二调度器。每根实际子树、独立 receipt、deadline/Stop、费用归一且活动根不因另一个根结束退出。
- 注意力与执行许可分离。会话活动集合精确绑定已接纳的 root+revision/任务树/队列状态；只有集合经真实核实为空才可转待命。一个完成/失败不能误清同会话其它活动根。未知或无法证实闭环必须醒目标“未核实/待人工核对”，不能当成功或自动重试；需要安全撤权/关源则显式“未知已本机隔离”，不为了常亮违越源期限。终态回执与真正 idle timer 各自独立。Stop 当前定位根与其后代，含糊指令需澄清；同会话其他独立已许可根不受伤。关闭语音撤本次声源及相关权限，不伤无关文字/其他会话；顶部 Stop 仍绑定唯一活跃真实操控 root，临时静音不结束已获准操作且不自动开麦。
- 仍保唯一真前台 Scope/输入仲裁，待机/文字/后台/独立队列无控制高亮，另一个任务完成不影响仍合法活跃的真实输入 owner。现 V5 无真父权/真实 Surface 接入，不能通过这次需求绕过。保持原 3 固定气泡/独立任务列表，按 exact task+revision+turn 显示在途/排队/停止/未知，点击详情、X不控制执行。
- 首轮必须独立受控真实软件验收：同次一次声源许可 A 真在途、B 独立入队、A settled only 时仍 awake、B 真独立 root rev1 非 A revision、B 真完成后才 standby；另 A/B 其中一根确切改口仅自己 rev+1，Stop A 时 B 保持、旧回执/旧票不跨根、未知不续发、关闭不误杀其他会话、预算全局守恒与实际每根计数。测试原 Host/SQLite/官方 SDK、公开合成声源及 owned TLS；没有实证不宣称语义理解、后台并发或真人体验。之后才由本人另行批准有限真实模型/模型工具/操控范围，进行非脚本自由语音测试。当前没有批准扩大真实候选或次数。

本次仅测试与设计档；不新建运行时/生产权限、SDK 下载、真实服务、设备或用户资料操作。