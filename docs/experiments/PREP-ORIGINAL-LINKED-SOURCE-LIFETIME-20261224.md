# 原 input Scope 的实际 linked source 生命周期见证（绝非父授权）

锁 main f781dbe8a6389bec0831fdbc78875c6cca337b57/tree d7a058ffeb5c737abec582fe6e3085b79175ccbb，按 CORE R2/R5 / TASKS 2.2、2.5–2.7、[原Scope仅收窄](PREP-EXACT-ATTEMPT-SCOPE-VETO-20261224.md)及待整体验收。原本机3ffa真人首验及V5视觉不改。此次先审真实父授权源，不造第三方运行时、授权、模拟owner、改CLI或开启真实设备/API。

## 实际父许可仍缺：不把不同的原用户动作混为一谈

f781 的 Host.configure_voice 与 voice_capture 带 original captureRevision：本机按当前版本显式开麦、Capture 先绑 _PassiveRequest/取消/绝对期限，普通 passive ASR 只交原可核对的草稿/精确受信本地 Stop；不授权执行语义、看屏、外发或任务跨根许可，唤醒仅 attention。ContinuousFixtureSession 构造仍拒真实 ScopeAccess，control 限127/test/native_text_only，natural voice/Team新路均在明确文字/fixture边界；实际真实natural首验3ffa只文字与明确通用Search，无电脑权限。旧 SupervisedSession/VoiceController.supervise 是 timeline 工程路径：短3秒心跳、仅固定全屏CALC语法与原approve，不是 DSH/任意陌生应用/旗舰父授权，不能冒称已有。

原 PetPreview/ScopeAccess 是实际私页能力天花板而非用户父许可。原 dsh_scope_grant（task/rev/offer/scope、真实受控目标和recipient、期限、fresh page）只签该次操作范围；input 每笔再原step确认，不能向本地微音、另根、以后恢复或跨重启许可升级。绑定父绝对cap函数仅收窄该次原Scope，不是授权。真实 Host 内没有本人明确的“开启本次语音电脑操控”风险确认事务，也无同父真实grant→source start前票→exact task scope→全关同时撤权的真实可信owner。因此**不接实际父grant或声源start**。后续需要在原小球已确认风险/当前真实接收方、范围/期限/Stop的明确本人动作中形成受信本机父事实，严格独立于普通聊天麦、唤醒、模型文字；一次源先绑定实际start票与同父撤回/原期限，再由已有pre-token stop/Capture cancelled/request_deadline确保晚start拒，确认源on_open/current才接纳。全关原真实父及操作veto优先，临时静音不退役原操作，Step/高风险/外发等现有正式门仍保。未验不发布或启用。

## 目前可安全收敛的原真实生命周期缺口

原 desktop/dsh_visual/linked.py:run_linked 在进入 provide source后才调用真实 visual_progress.begin_linked（原SQLite claim/fence），已有 startup 钩子恰在原claim完成后。原 record(status) 在 provide context exit 前发生；原 Scope.used/accepted 更早，因此二者不能证明实际source已进入或close。原 desktop/dsh_visual/pet_scope.py:operate.source 已持有实际screen_lease 与 closing(platform.open())，但目前无原可信read-only source寿命见证给未来原生投影。它也是可独立改而不挪动权限的实际瓶颈。

本候选只做：
- 原已提交的 begin_linked effect_gate 的只读同app/task对象、run/serial/link identity accessor，来自现有事务闭包而非再查询DB，不产生权限/输入。现有 matches_linked_stamp 等当前性/Stop/receipt gate保持不变。
- 原 input Scope 的实际 run_linked startup 绑定同scope/task/原BoundScreen/原fence identity的只读内部寿命对象，scope和screen才可用exact弱引用核对；非已claim、local/send/point、旧/错对象、metadata缺失不出现。scope详情/HTTP/日志无新字段或媒体。在生命周期入口仅追加真实内存metadata，不产生新的DB gate、source、权限或等待；旧claim只能核旧scope，不可证明新owner。
- 实际 source exit 开始即标closing；只有原body正常、原raw closing 与原外层screen_lease都正常退出才标closed；body/close/lease未知一律unknown（包括外层吞掉内层错误，不能误当正常）。没有source close证据之前账本terminal/Stop不能变成源已释放。正常context exit只证明原软件资源上下文退役，不证明硬件/外部模型/应用效果。闭合证据和窗口归属/pointer/native owner分离；未来高亮必须继续使用原live/fresh/真实父授权与exact native owner。
- 所有 metadata 严格内部、只读、非持久化、无真实高亮入口。事实不是活跃lease，始终复用原实际 current/claim/权限，不能凭被保存的旧快照授权/恢复或复用新source。

第一checkpoint仅本文，下一提交实际原Host私页grant、原run_linked真实SQLite claim但显式mock screen/model不调用、原资源上下文正常/拒/异常及退出先后测试。无真实用户屏/麦/输入/API，不签验收。
