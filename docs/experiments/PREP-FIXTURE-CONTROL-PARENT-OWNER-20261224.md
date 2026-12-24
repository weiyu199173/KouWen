# 明确测试专属父 owner 接缝：消费原 voice 与 linked claim 事实

基线 main 585753591ff295d88794d2964139eb8383a4ef30/tree 9c154a9972acaa274ef6c936d5c5582aa405db99。沿用 [既有交叉生命周期22/22](PREP-CONTROL-PARENT-SOURCE-LIFECYCLE-20261224.md) 与原 TakeoverScopeProjection。现有 ContinuousFixtureSession 与视觉 ScopeAccess 互斥不变；真正父语音操控授权、用户实际设备、实际操作及顶栏仍未接。本候选**不造生产 grant**，不改变 CORE、Host/DSH/CLI、原生 renderer 或 V5 资产，不触真实 API/用户电脑，不使用旧真实批次预授权。

第一 checkpoint 仅此说明；拟新增明确 test-only 内部 owner，输入严格测试 Gateway、已实际建立的原 Scope/SQLite linked fence、Mock 视觉后端/实际模型调用已阻断的接收方，以及原一次 timed ContinuousSpeechSource 的真实当前 token/期限。仅测试的真实 Capture 下必须是既有 PortAudio 替身；不从网页、模型、历史或任意外部 callback 造可信许可。不会建立/调用实际设备开麦或 provider，不启动第二 Host/Agent。实际用户授权必须由未来原 Host 的独立owner产生，本模块不可能提供。

1. `read_parent` 仅消费原 exact task/revision/selection/Scope、original linked fence/nonce/serial与当前/终态的只读账本，及独立视窗 owner 的替身 current/closed。旧/错 claim、当前Scope丢失/矛盾/Stop立即无旧active；实际原终态、Scope退休、视觉source确认关闭三者齐全才产生 ended。与当前真实 mic source 的 current/retire reason/join(0)/release_known 区分，父版本只靠这些可见事实变化，不手工捏造每步 mic/end 状态。
2. 显式 fixture mute gesture 必须经现有 TakeoverScopeProjection.validates，随后调用原 source.stop("temporary_mute")，old token 立即失效，但原任务 lease 仍有效。只有实际 source 全部 worker 退出且正面 release_known 才能标 muted；未知/失败不接受 Resume，原 Stop不受阻。Resume 仅产生本地单次占位票，不自行 start 或重用声源；由测试替身外部显式打开新 source 后验证其真实 exact token、未延长原固定 deadline、原 scope 或原 terminal/父许可仍有效才接纳。旧票/旧token/旧source、Stop/撤回间隙、过期或换任务拒绝；旧源迟到 retirement 不得影响新 source。
3. fixture Stop 对 exact 当前任务通过原 Host._dsh_stop_locked；已绑定仍有效录音源可退回原 standby(token)，静音及未核释放保持原状态，不自动开采。Stop取消未绑定的 resume 占位票；只在实际原终态+各原退休证据到齐后允许原独立静音条。完全关闭先关闭 fixture parent/撤旧占位票，再只撤本次 exact 原任务、请求已验证替身 source 退休，不碰 successor。实际 source 意外退休使旧投影立刻拒；明确普通fixture worker生命周期检查（非原source同步I/O callback）再处理原 exact Stop。此候选不新增生产 callback/定时器/后台控制器。
4. 对生产而言，source worker回调必须以无I/O事件与原Host实际授权事务相连，不能把本测试私有属性、mock 类型/fixture owner、projection返回或 renderer ACK 当作生产 grant 或 native input许可。

下一步只新增隔离 owner 及最小原 Host/Scope/SQLite+原声源跨接负例：claim 未建立/错对象、旧票/代次/迟到、真（替身驱动）释放未知、Stop取消pending resume并保父、全关/意外源退休撤当前、不停止 successor。现有22/22保留，不把测试模拟显示当用户视觉。执行结果、未测及回退留下一冻结。

## 实际独立冻结、反例与定向修订

首个合同 checkpoint 3b50b49dc2141d5e3ae3a27ac4068bb0e9fd8eff/tree 0f6f309e9ccda1ffe2c4112f062a2dc0c3862552。实现及初始专项先于执行远端冻结 d9c9a9dedeb42a254a96a875c23c1ce3f204bd2e/tree 48406d5c32eb8a64b3824da25d0cc4e885383c6b；云曾断开后恢复，按该公开精确树取回并实跑5/5。新增仅 desktop/qa/fixture_control_parent.py（明确测试 Gateway/Mock、已阻断模型接收方、实际 Capture 的 PortAudio 替身与 timed/current token；不给真实权限、不创建/启动新源）及 desktop/native/test_fixture_control_parent_owner.py（原 ActualLocalScope 框架，不继承重复原测试）。原产品文件没有改动，也没有生产调用。

首轮5/5之外，进一步自查**确证旧冻结一个红例**：现有真实 claim 处于静音，已给恢复占位票，visual owner 实际测试见证失去、旧原投影永久退休，再恢复该见证；旧实现 accept_resume 只重新读 _operation，实际被喂一个另行打开的原替身 source 时返回 True。这会让退休的呈现凭旧票重新接声源，不能作为有效安全证据。根批准仅两个窄修：
- begin_resume 绑定请求的原 top/strip 呈现寿命；最后采用新 source 前重新通过**相同呈现**的现有 read_state/read_notice，仍必须是 resuming、原释放已核实、原真实 claim/同父当前；旧 top 不能借返回后的 visual 或新 strip 恢复，旧 strip 同理。该真实反例已转绿。
- 完全关闭先锁存测试父授权失效/取消票，再原 exact Host Stop/veto，最后才请求已验证替身源退出（即使 Stop 未确认，也仍请求退出）。不会将原 Stop 放在 voice source callback/释放等待后；Stop 返回只代表原 Stop 确认，不代表外部效果、麦硬件或远端已终止。定向测试在源 stop 调用入口直接确认实际原 SQLite withdrawn 已真。

最终25/25（6项新 fixture owner cross-layer + 原19 claim/投影专项）：

    python -B -m unittest desktop.native.test_fixture_control_parent_owner desktop.native.test_takeover_scope_projection -v

真实原控制链记录而非手工逐步设置父状态：无 linked claim/无显式 fixture-only 拒，12安静PCM不结束原 claim，actual Capture 源 temporary_mute/旧token作废/原join+release→muted，明确原请求票/新实际 source epoch，固定原期限，旧token、票、视图、late retirement拒；全关原exact task Stop先发生、两实际替身录音代际各自释放，实际原 Scope/SQLite claim retired。第二场使用**实际 scripted driver close error**，原 Capture 的真实 release_known=False，旧声源不恢复但原视觉 Stop仍有效，独立状态条 unknown/禁恢复。该负例用单独 fixture-owned Capture slot lock，保留未知释放锁存，不解锁或试图恢复任何真实装置。第三场在静音中已有 pending resume，原 exact Stop取消其票，真实原 terminal stopped/interrupted 与明确 mock visual source 关闭后才有新状态条及新请求票；未自动开麦，旧票过期明确拒。第四场实际 source 意外退休先拒旧高亮，再由显式普通测试 worker checkpoint 触发原exact Stop，非在同步source回调中读写库/执行设备。第五场原 Host 实际改口同 root 新revision，旧父关闭旧source、不停止继任任务。第六场为上述已退休视觉 source 的旧票红例修订。原 test_takeover_scope_projection 的 19 项（包括现有 ContinuousFixtureSession↔ScopeAccess 互斥与原任务/麦生命周期测试）都仍绿。

本 owner 是**测试专属**：内部 fixture grant 只是显式测试身份；它消费已打开且实证是 PortAudio 替身的真实原 Capture、原 linked ledger、明确 mock visual current/closed，不是正式父许可的生产来源。没有调用 start、renderer/native window、provider、实际键鼠或实际实体麦。测试外部显式构建/启动私有替身 source，并负责被拒候选的释放；占位票是**接纳新源的本地测试接缝**，还不是源启动的真实权限。真实实现必须由原 Host 正式 owner 的可信源工厂在 start 前绑定同票/同父并在撤回竞态永久锁存未开始的新epoch，采用受信非阻塞 source/effect 生命周期证据，并经真实父grant与真实原生设备/window/API准入另验；不得将这里私有属性、test mock 类型或同步fixture driver 当生产安全实现。无任何真实用户权限、真实高亮、真实语音、真API或输入，不签2.2–2.7。回滚删此两新增测试文件/本档案即可，现有生产与原22/22不动。
