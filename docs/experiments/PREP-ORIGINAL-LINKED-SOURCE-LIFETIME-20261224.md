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

## 精确测试证据与恢复点

- 代码冻结 `c017512de98080c1326a72f97c2ebabbe31c719b` / tree `9ec2e90c55d4a4ea5ebb2598fc869ad47de3f5cb`（父 90ae6b54）。实际独立云运行 `python -B -m unittest desktop.dsh_visual.test_linked_source_lifetime -v`，5/5通过（7.513 s）：原Host真实私页prepare/grant/watch、原run_linked/真实SQLite claim/fence、原输入Scope/BoundScreen对象及实际screen_lease/open/closing软件上下文。独立夹具持住退出Event，证实账本 `needs_user` 先于原source context释放；source依次claimed(false)→closing(None)→closed(true)。正常raw退出但外租约仍持有时不报closed；原close异常即使被外层吞掉、原外lease退出异常、原body异常均unknown。错/copy/successor的原exact task、scope、screen及fence核验拒；原local观察不产input claim见证。原模型决策、grab/send、实际API全0。
- 既有真实软件关卡回归85/85（19.132 s）：
  ```sh
  python -B -m unittest desktop.test_visual_progress desktop.dsh_visual.test_delegation desktop.dsh_visual.test_scope_lifetime_veto desktop.native.test_takeover_scope_projection desktop.native.test_fixture_control_parent_owner desktop.dsh_visual.test_pet_scope.PetScope.test_local_reads_original_frame_no_network_no_model_claim_no_input desktop.dsh_visual.test_pet_scope.PetScope.test_lost_page_after_grant_never_opens_capture_or_sends desktop.dsh_visual.test_point_sources.PointHost.test_original_host_dedicated_adc_and_known_board_return_local_before_after -q
  ```
  合计已证5+85=90；本文提交不修改任何受测代码。
- 补原私页cancel与真实源释放的专项未完成：第一次选择器误写类名 `LinkedSourceLifetime`，未运行；改为实际 `LinkedSourceLifetimeTests` 后执行至真实 `dsh_preview_cancel` 已成功、Scope.stop=true、原源仍claimed；body返回及lease进入退出时源为closing；解除lease后`completed()`的第一个等待（源为closed/unknown）完成，但第二个等待夹具错误地要求退休Scope.phase变终态。原 `PetPreview.command` 的精确cancel实际是Scope.retire()并标**Attempt.status=cancelled**，退休Scope.phase可保留accepted且不再发布。只纠正测试断言（不动生产），末次重跑云连接恢复超时45秒，没有结果；不纳入上述90项，不因未知重启或触用户机器。后续在原测试类里追加以下未验反例即可（直接基于已验代码，不更改旧 `completed()`）：
  ```python
  def test_original_private_cancel_is_not_source_close(self):
      self.arrange()
      self.assert_claim()
      self.assertEqual(self.call("dsh_preview_cancel"), {})
      self.assertEqual(self.attempt.status, "cancelled")
      self.assertTrue(self.scope.stop.is_set())
      self.assertEqual(self.view().phase, "claimed")
      self.assertIs(self.view().context_closed, False)
      self.closing()
      self.allow_lease.set()
      self.wait(lambda: self.view() is not None and
                       self.view().phase in ("closed", "unknown"))
      self.assertEqual(self.view().phase, "closed")
      self.assertIs(self.view().context_closed, True)
      self.assertTrue(self.scope.stop.is_set())
      self.model.decide_observed.assert_not_called()
      self.io.send.assert_not_called()
      self.io.grab.assert_not_called()
      self.assertEqual(self.api.seen, [])
  ```
- 恢复/保守回退：可仅去掉原这两个生产文件的只读见证增量及新增专项，不回退其他主线；后续真owner需将原父风险确认事实、同源start前票、仍真实的工作区/窗口归属、原Scope及当前linked stamp共同重核，现场验实际设备释放、顶栏显示/停止/临时静音/恢复。此证据不是父许可、不是源仍为当前前台、不是实际硬件释放，也没有证明操作效果或独立读回任务完成；不创建新授权/额外设备、默认入口/界面/3ffa/V5均不改，不签阶段验收。
