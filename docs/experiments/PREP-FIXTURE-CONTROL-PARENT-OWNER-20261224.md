# 明确测试专属父 owner 接缝：消费原 voice 与 linked claim 事实

基线 main 585753591ff295d88794d2964139eb8383a4ef30/tree 9c154a9972acaa274ef6c936d5c5582aa405db99。沿用 [既有交叉生命周期22/22](PREP-CONTROL-PARENT-SOURCE-LIFECYCLE-20261224.md) 与原 TakeoverScopeProjection。现有 ContinuousFixtureSession 与视觉 ScopeAccess 互斥不变；真正父语音操控授权、用户实际设备、实际操作及顶栏仍未接。本候选**不造生产 grant**，不改变 CORE、Host/DSH/CLI、原生 renderer 或 V5 资产，不触真实 API/用户电脑，不使用旧真实批次预授权。

第一 checkpoint 仅此说明；拟新增明确 test-only 内部 owner，输入严格测试 Gateway、已实际建立的原 Scope/SQLite linked fence、Mock 视觉后端/实际模型调用已阻断的接收方，以及原一次 timed ContinuousSpeechSource 的真实当前 token/期限。仅测试的真实 Capture 下必须是既有 PortAudio 替身；不从网页、模型、历史或任意外部 callback 造可信许可。不会建立/调用实际设备开麦或 provider，不启动第二 Host/Agent。实际用户授权必须由未来原 Host 的独立owner产生，本模块不可能提供。

1. `read_parent` 仅消费原 exact task/revision/selection/Scope、original linked fence/nonce/serial与当前/终态的只读账本，及独立视窗 owner 的替身 current/closed。旧/错 claim、当前Scope丢失/矛盾/Stop立即无旧active；实际原终态、Scope退休、视觉source确认关闭三者齐全才产生 ended。与当前真实 mic source 的 current/retire reason/join(0)/release_known 区分，父版本只靠这些可见事实变化，不手工捏造每步 mic/end 状态。
2. 显式 fixture mute gesture 必须经现有 TakeoverScopeProjection.validates，随后调用原 source.stop("temporary_mute")，old token 立即失效，但原任务 lease 仍有效。只有实际 source 全部 worker 退出且正面 release_known 才能标 muted；未知/失败不接受 Resume，原 Stop不受阻。Resume 仅产生本地单次占位票，不自行 start 或重用声源；由测试替身外部显式打开新 source 后验证其真实 exact token、未延长原固定 deadline、原 scope 或原 terminal/父许可仍有效才接纳。旧票/旧token/旧source、Stop/撤回间隙、过期或换任务拒绝；旧源迟到 retirement 不得影响新 source。
3. fixture Stop 对 exact 当前任务通过原 Host._dsh_stop_locked；已绑定仍有效录音源可退回原 standby(token)，静音及未核释放保持原状态，不自动开采。Stop取消未绑定的 resume 占位票；只在实际原终态+各原退休证据到齐后允许原独立静音条。完全关闭先关闭 fixture parent/撤旧占位票，再只撤本次 exact 原任务、请求已验证替身 source 退休，不碰 successor。实际 source 意外退休使旧投影立刻拒；明确普通fixture worker生命周期检查（非原source同步I/O callback）再处理原 exact Stop。此候选不新增生产 callback/定时器/后台控制器。
4. 对生产而言，source worker回调必须以无I/O事件与原Host实际授权事务相连，不能把本测试私有属性、mock 类型/fixture owner、projection返回或 renderer ACK 当作生产 grant 或 native input许可。

下一步只新增隔离 owner 及最小原 Host/Scope/SQLite+原声源跨接负例：claim 未建立/错对象、旧票/代次/迟到、真（替身驱动）释放未知、Stop取消pending resume并保父、全关/意外源退休撤当前、不停止 successor。现有22/22保留，不把测试模拟显示当用户视觉。执行结果、未测及回退留下一冻结。
