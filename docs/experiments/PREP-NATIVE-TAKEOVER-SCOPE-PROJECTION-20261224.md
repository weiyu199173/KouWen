# 真实接管提示的原 Scope 生命周期投影（独立准备）

## 基线与范围

锁可信 main 25408dad25c3b7b04d18e75d9b7c71ce2bee96fb / tree 1e1a7a78649e752ac2ac35dad719a9cedb524dff。原受认可黑洞边缘材质、顶部左临时静音／恢复及右Stop、独立小状态条组件最终 2b48cb0e2892d1a60c4b0fffb16ea4795a4fb5da/tree426f99040fd1259cda95fb20cc7f59689b55e555；本独立分支第一小提交只摘入该候选原10份新增文件，视觉/组件/历史测试和旧档案各 blob 不改。第二小提交仅增 read-only projection、专项与本档案；没有修改 Host、语音、Scope 或原生视觉组件，没有启动真实窗、麦克风、屏幕、输入或模型 API，无默认调用。符合 CORE R2/R5 的 07:07–07:12 用户确认；TASKS 2.2/2.3/2.5/2.6 的准备，不作验收改色。

## 实际原代码缺口

- PetPreview.Attempt 在 desktop/assistant/pet_preview.py 绑定同一 Delegation、app/profile、selection、Scope 与 stop。原 Scope（desktop/dsh_visual/pet_scope.py:134–172）有 mode、surface、destination、used、active_until、page_until 等，但 scope_command 的 grant（308–310）先标 scoped/accepted/used，再启动 worker；这绝不等于已经实际操作。
- operate.source（390–423）先独立私页 fresh challenge，再获原 screen_lease、打开原设备、再核原授权 Surface；原 run_linked（desktop/dsh_visual/linked.py）在 provide() 内先成功 visual_progress.begin_linked 得到 actual effect fence、单次 durable claim 与真实已有 readback 的归属，才创建模型并联原步骤。不能用 Scope accepted、普通文字答复、展示/预览、只读看屏、单个历史账本或合成 demo 作为接管提示依据。原 control.loop 的实际 stage 仅 waiting_model / waiting_after_observation / reviewing / reading_back；并无独立 native dispatch-enter 事件。当前 adapter 仅如实投影等待及待核对暂停，不从回执/定时器虚构“正在操作”；将来真实 native apply 已获各步许可时才加实际 dispatch phase。
- 当前 main 真连续语音入口是 native DSH **chat-only**，没有同一个正式 voice-control parent grant / 可临时关闭声源但保留已接纳任务 / 真实 native screen ownership 联动。ScopeAccess 的 endpoint/provider 仍为显式窄配置，不是默认真实用户设备能力；DeepSeekReceiver 类型只是可用真实接收方的必要条件，并不能自行证明真实模型或用户权限。LoopbackReceiver 是隔离夹具，禁止作为真实接管高亮。此前获认可的高亮仍是隔离视觉证据，未实态接通。

## 独立契约

desktop/native/takeover_scope_projection.py 的 TakeoverScopeProjection 只允许原 linked runner 在现有 source 已成功进入、实际 visual claim 成立后，在本机可信内存绑定真实 Attempt/Scope/Delegation/BoundScreen/ForegroundScreen 和原 actual effect gate。要求 mode=input、used 真、原task.source=voice、真实接收方类型非 Loopback、原 Scope 及父许可仍有效；不从此创建能力/接收方或续租。通过既有 live_locked 与只读 visual_progress.witness 比对原 profile、project、task/rev、原 claim 的 run/serial（真实 operation turn）、同一 surface/effect fence、未停止及未过期；SQLite timeout=0、Host lock 非阻塞，presentation 不获得 write fence、不额外截图/发模型/读音或输入。绑定源/目标的 source_current 回调须由将来真正 native owner 提供实时、非阻塞、独立可核查的原目标和工作区归属；无或未知一律不出状态，不把测试替身当实际证据。

ControlParentView 是未来真实控制 owner 的受信在进程事实合同（没有生产 factory）：同 parent grant 的 opaque owner、app、selection、actual task+scope、display owner及同Surface、真实声源 capture epoch、parent monotonic version、独立期限、操作活动/结束、Stop可达、实际麦状态及释放。普通文本语音、浏览器、模型、历史记录绝不能构造真实 grant。read_state() 只返回 2b48 原 TakeoverState；它的 serial 随父状态/操作阶段变化且旧 serial 不复用；作用域期限取原固定期限及父期限更早者，page freshness另以原门实时核对。不从心跳续 scope；不允许父期限延长。真实源/owner/页面/撤权条件缺失立即失去旧投影与点击，不在同一旧视图上 leave-return 复活；未知锁/源也保守隐藏。原小球 Stop 路径独立，此投影的退场不自动撤权、停止或授予操作。正式对 native 提示流畅度（包括短锁争用的保守隐藏）仍需实际设计与验证，不以合成通过证明用户真能看见。

finish() 仅在原 exact claim 已实际终态、原 Scope 已结束/退休、真实 source 关闭被 owner 确证，且同父授权的 real operation ended witness 明确存在时，允许结束阶段 read_notice()；仅 Stop **请求**、仅 Scope.phase、仅终态账本或仅父声称结束都不足。结束表示操作生命周期退场，并非每次输入/业务目标已验证。独立条只在同父授权、确切 ended task、实际静音/未知释放等必要状态显示，正常待命/已录音隐藏；未核实旧麦释放不得恢复，取新源代际必须实际 owner 接续，绝不自动开麦。任务 Stop 保留父许可；完全退出才撤本次语音授权；当前 main 尚不能以原 withdraw 冒充临时静音。read_state/read_notice 和 validates() 仅用于2b48的受信呈现/实际本机手势请求，严格旧序号、同task及左/右动作，任何 actual Host dispatch 都必须在自己的真实事务中重新核验身份/授权/期限/源代次后调用既有 Stop 或独立真实静音/恢复事务。此模块故意没有 dispatch、无本机事件注入、无新增窗口或后台自动入口。

## 实证

    python -B -m unittest desktop.native.test_takeover_scope_projection desktop.native.test_takeover_controls desktop.native.test_muted_status_strip -v
    node --test desktop/native/test_takeover_halo_material.cjs

最终33/33 Python（11项新真实原 Host/Scope/SQLite 本机生命周期专项 + 原2b48 22项）及11/11 Node 原动态材质。新专项不是预先填 Scope JSON：由原 Host 创建本次虚构 voice Delegation，原 PetPreview prepare/start，原 input Scope prepare/真正 grant，独立真实 visual_progress.begin_linked 提交及原 record；真实原 Scope discard 和实际 Host 同一 task 改口修订使旧态失效。因本机未开放正式控制父授权，明确使用未来 parent/foreground/device 替身，实际 grant worker 不启动：替身屏幕抓取、输入与 DeepSeekReceiver.model 均不被调用。验证 used但没claim、Loopback、未授权parent拒；同一实际 claim turn、旧状态/版本/工作区/目标/私页时限、父期限缩短而不能延长、旧源失效后不能复活、Stop静音可达、release unknown禁恢复、真实原 Scope退休及实际terminal+确认source关闭才交muted strip、已恢复/新任务旧绑定失效。没有本机真实设备、实际KWS/麦、真实视觉或API、真实用户窗、实际Gestures、终端原生overlay层序/帧率或Win/mac验收。

## 接续

主线统一接真实语音控制 parent lease、独立静音释放/新声源 epoch 与 actual Scope workarea owner 后，由原 linked runner 在实际 claim 成功后给到此 adapter；native popup/strip owner 仍需按2b48提供真实 workarea/安全层/真实 gesture 与真实 owner dispatch。在原同一委托的实际输入/读回/终态与原气泡证明后获本人视觉及交互验收，不在任何普通 chat greeting、QA or text task 上自动显示。回滚此独立适配只移除三新文件，原10个组件独立保存，可按其旧证据单独恢复。未合 main、未改已批准视觉、未发布。


## 独立复核修订（旧 df028 分支快进，不改历史）

原冻结 df02801853719ff98898fac8114852bf8497ba2a/tree d12a33aa293d1c32eef251ed6a6a85a1cf3d0d4d 的 11 项新专项原通过，但独立复核 B 的三条实际原 SQLite 反例均重现未通过：原编号 Stop 已更新 veto 而 Scope worker 尚未消费时仍投影 active；原 witness 取到 live 后、返回前实际终态已提交仍投影 active；同源 current/closed 都报真时允许 finish。该旧树不得作为接管状态安全证据。

本次新增原 visual_progress._begin 的唯一窄接缝：只有真实 linked effect_gate 闭包才提供 matches_linked_stamp(app,task,stamp,active=...)，严格本次原 app/task 对象、run nonce/serial/linked project、已读取 stamp 的完整 metadata/receipts，再用原 running/selected/owned 和只读 timeout=0 事务核对。它没有 reserve/effect 调用、无写事务/新权限/实际输入、没有改变原运行/Stop/终态发布路径。active 检查同时复用原 durable veto、原忙写时 stop marker 与 delegation veto；原 claim 在读取后若改变或已退休即拒绝，不把外部 callback 或历史 checkpoint 作为许可。终态只证明 exact 原账本记录，非用户目标已验证。投影的初始及最终呈现均重新核该同 fence 的实际只读见证；结束与独立状态条也持续核原终态以及 same original source。source_current/source_closed 必须分别为 active 的 (True,False) 或 retirement 的 (False,True)；未知、非布尔、异常或矛盾不得用于关闭确认、恢复或继续高亮。

最终专项命令如上 **38/38 Python**（16项原真实 Host/Input Scope/SQLite 生命周期 +22旧控件），新5项覆盖上述三反例、忙写 Stop marker、错原 task/nonce/serial 与伪 fence 无 reserve 读证据，并额外验证 finish 后矛盾源报告旧条不复活。原 visual-progress/project-isolation/continuation/scoped-stop/linked-delegation 回归 **78/78**：

    python -B -m unittest desktop.test_visual_progress desktop.test_visual_project_isolation desktop.test_visual_continuation desktop.test_host_scoped_stop desktop.dsh_visual.test_delegation -v

未改 renderer 或美术代码、不重复其旧 11/11 Node 测试。真实设备、API、正式父 grant / native owner / 声源 epoch / 实际操控窗口仍全未接、未验。这里仅是每次投影当下的重新核查，不是返回后可复用的活动租约或一个永远不会竞争的 GUI 原子时刻。普通合法进度和 receipt 在两次读间改变也会保守拒旧视图；旧 top/strip 不复活，主线真实联动必须以重新创建受信同 owner view 的方式保持可见性，不因用户体验需要而恢复旧点击。原小球 Stop 独立。回退仅撤销此次四份文件的修订可还原历史 df028（其红例尚在，不推荐作为接管判据）；旧10个视觉组件与原 normal Host 权限均未受影响。
