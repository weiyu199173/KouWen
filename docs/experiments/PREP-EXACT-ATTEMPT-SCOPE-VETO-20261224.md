# 原 Attempt / Scope 单次只收窄 veto 接缝

锁定 main 8a3ad19dffc8dcdec6f2d7af2d0d03dd484af578 / tree e4c888792b6590351ba4880eae0b544ed310a85c。依据 START-HERE / CORE R2、R5 / TASKS 2.2、2.5 及 [原父/声源接缝实验](PREP-FIXTURE-CONTROL-PARENT-OWNER-20261224.md)。当前产品仍无真实 voice-control parent factory，真实 ContinuousFixtureSession↔ScopeAccess 互斥，真实语音/API入口与高亮不改。此处仅原权限组件可撤否决的窄接点，**永不创建/提供新授权或实际设备入口**。

## 原能力与具体缺口（最新源码）

- desktop/assistant/pet_preview.py:PetPreview.matches/current/retire 已精确保同一 Host app/profile/selection/Delegation/Attempt，旧 task/revision/暂停/退出失败关闭，原 Attempt.stop 是现有一次 veto。scope_command 原私页 offer→prepare→grant/step 都依靠原 task、offer/scope/action/presence proof；原 recipient、owner/foreground、scope/target、实际 input fence、fresh private challenge 与独立读回不变。
- desktop/dsh_visual/pet_scope.py:scope_command,live_locked,operate：现有 Scope 选择 offer 最多30秒，grant 后新的 active_until 是 now+90（point=15），同页面读的 page_until 仅可取更早 active_until。原 live/Stop/presence 检查覆盖实际开 source、抓图、外发、原 native input/readback；但没有未来已获真实父语音授权的绝对截止上限。只靠外部父会话的定时停止会有调度间隙，尤其不能在重新grant、换mode时延后父授权。真实父许可应提供既有 task 的 fail-closed veto，而非以父许可替代私页/实际输入许可。
- desktop/voice/continuous.py:ContinuousSpeechSource.start/stop/current/join/release_known 已是一代对象、pre-token Stop永久拒晚start、固定 deadline 只缩短，Capture.start 也用已绑定 cancelled Event / request_deadline，在原 open/start 前后检查；ContinuousFixtureSession.request_capture 的现有原预绑定 source closure 已证明此顺序。正式新 source/Resume 必须在真实父owner事务先绑定 exact source 实例/占位票，撤回在进入start前 latch同一source；之后原 on_open exact token/deadline/实际 current 才接纳，旧release未知不得开新。**目前不能把这项真实权限和声源启动接进去**：仍缺正式可信父owner与用户实际授权，旧fixture on_retire 不能当临时静音。不要再单独创建测试owner或自动启麦。

## 本次唯一拟修改（首次checkpoint，尚未测试）

在原 PetPreview 提供不外露至任何 HTTP/page/CLI 的 bind_scope_veto(h, exact_task, absolute_deadline)：仅对已原始启动、Awaiting-Permissions、原本地 metadata-only、精确同 app/selection/task/Attempt且无已存在Scope、尚未绑定和当前未停止/未过期的原 voice task 生效；只设置一次可信绝对上限，返回该原 Attempt.stop.set 的单向否决调用（非停止确认，不撤远端效果）。错误对象、同值不同任务、未知/非数/NaN/过期、无权限组件、旧已绑定、已有Scope、停止拒；原未配置此cap路径保持原行为。该方法既不创建 Attempt、Scope、真实父许可、输入许可或页面 proof，也不打开 source。未来真实父 owner 必须在暴露本次私页Scope前成功绑定，否则拒本次；不可借普通未绑定Scope绕过未来父授权（本次未启任何真实父授权）。

原 Scope prepare 截止、原 grant 90/point15 active_until 均只取得更早的 cap；精确保该 Attempt→Scope 的同cap，状态漂移/非法/过期/已Stop 一律不开始下一阶段/不披露旧私有媒体；原 live_locked 贯穿父cap和原 stop veto，原自己仍需独立 fresh private challenge 及逐步同意。Scope 截止/页面超时保持原行为，cap 不随 mode 变更、grant、待命、语音源代际或心跳续期。返回旧 Attempt.stop.set 仅锁存旧 attempt，不选择 successor/task，不宣称系统/模型效果已撤销；原 Host exact Stop 才确认本机委托状态。本次既不接实际声源 start，也不启真实控制模式。

下一提交在原 Host/Scope private command 和既有替身平台（无设备/真实API/实际输入）证实：错 task/无 cap/原 proof不能被跨过、绑定不可延长/不能在已有Scope后改写、setup/grant/active更早期限、STOP竞态；无cap原90和point15、绑定不延长point15；旧 Attempt veto 不碰新revision。只在未来真正父授权准入、原生操作源、真实模型/用户体验另验，不签2.2。

## 冻结、验证及剩余实际接线

合同先独立远端冻结 efa7e46dbb43a0902742e2ebaf02d2e39c7816a0/tree 12bf24da0baef0ebb57eed787e21c1d7a40667e3，最初代码及9个专项在执行前远端 d7a2cbdf7943eb5477254693bc8279d90fa9c0de/tree 118c287f622d2327e62e59cf687fd7d1c5347b54 锁定，按其原 Host/Scope/替身源实际运行9/9。最终窄 refinements：异常原offer截止数值保守拒、原指认无Host锁的 current 也确认同cap（原Event/绝对deadline本地拒绝，没有增加presence等待或重新截图）、父cap180不能延长原offer30/active90真实反例。归档时云端进程恢复超时断线（不是测试运行失败）；3份最终代码和测试已在断线前逐一核实际git blob并保存，以下档案随该精确内容远端冻结，未重开云/用户设备。未改原音源、Host、原生视觉、高亮、模型、3ffa入口或任何授权默认值。

实际实现：
- desktop/assistant/pet_preview.py 的 Attempt.scope_veto_until 默认 None，bind_scope_veto 仅真正当前 Host、自身 lane、原 source=voice 的 exact Delegation/已启动 metadata-only awaiting_permissions / app / selection / Attempt、原实际 current witness、原offer及外部绝对deadline尚可用、scope尚未创建、无旧cap且原stop未立时，单次记录原绝对cap。返回 **原 attempt.stop.set**，只否决此已有attempt，不代表完整Host Stop、硬件/远端已停止或外部效果回滚，不能将setter解释成源/输入许可。没有页面、CLI或默认调用。
- desktop/dsh_visual/pet_scope.py 把同一cap复制到Scope，cap更改/未知或不一致则撤并清原私有图/step proof；prepare deadline=min(原review,原30秒offer,cap)、grant active=min(原90 / point15,cap)，已绑定page_until也不会长于实际active；原未绑定的30/90/15正常语义照旧。真实父截止可以晚于原私页offer/active，但绝不延长本来更短者。原私页read/presence/step/proof、已绑定 recipient、foreground/精确task/原effect gate都保留。最终grant原followup后加入同cap及stop最后一核，已锁存旧veto不能在慢ledger返回后启动原worker；之后原live/point current贯穿cap，返回仍不是以后可复用许可。UI未改，remainingMs呈现原真实更早期限，旧90/15定值仍为原模式名义最大值。
- 此方法不是实际父授权本身、不是默认安装模式；未来真实 voice-control owner 在真实父grant存在后先在exact原Attempt取得收窄的veto（失败则不暴露该次操作权限），本人实际取消路径调用该原setter和独立原Host exact task Stop。真实父授权、既有一次源对象、source ticket、不可续截止必须在start前绑定并处理pre-token取消；暂时静音不能设置Attempt.stop，完全撤父与当前任务Stop的原区别不变。现有真实 natural_dsh chat 路径以及 ContinuousFixtureSession↔ScopeAccess 互斥依然未开放，不能从cap成功推出已有真实许可。

最终第一组新10/10 + 16个原正常/负例（原正常两页本机HTTP私页、正常local读图、原初始offer过期/已授权scope期限、原慢followup过期、收件方与目标隔离、旧页面/任务错归属、原Stop、原point scripted-ADC双图/普通话语取消point/普通录音拒绝收养）= **26/26**；独立第二组原19接管资格投影+原6测试owner= **25/25**。最终两组合计51/51，非真实用户操作验收。命令：
    
    python -B -m unittest desktop.dsh_visual.test_scope_lifetime_veto \
      desktop.dsh_visual.test_pet_scope.PetScope.test_local_reads_original_frame_no_network_no_model_claim_no_input \
      desktop.dsh_visual.test_pet_scope.PetScope.test_preparing_a_scope_does_not_extend_initial_review \
      desktop.dsh_visual.test_pet_scope.PetScope.test_granted_local_scope_uses_its_own_lifetime \
      desktop.dsh_visual.test_pet_scope.PetScope.test_expiry_during_final_followup_check_cannot_start_provider \
      desktop.dsh_visual.test_pet_scope.PetScope.test_unstable_foreground_never_offered_for_consent \
      desktop.dsh_visual.test_pet_scope.PetScope.test_revocation_during_first_sample_stops_selection \
      desktop.dsh_visual.test_pet_scope.PetScope.test_original_association_is_not_permission_and_modes_cannot_be_widened \
      desktop.dsh_visual.test_pet_scope.PetScope.test_missing_remote_or_unknown_target_never_opens_capture \
      desktop.dsh_visual.test_pet_scope.PetScope.test_lost_page_after_grant_never_opens_capture_or_sends \
      desktop.dsh_visual.test_scope_access.AccessTests.test_host_ceiling_blocks_input_even_with_receiver \
      desktop.dsh_visual.test_scope_access.AccessTests.test_revision_retires_the_original_offer \
      desktop.dsh_visual.test_scope_access.AccessTests.test_local_association_alone_cannot_retrieve_private_scope \
      desktop.dsh_visual.test_scope_access.AccessTests.test_host_stop_retires_private_scope \
      desktop.dsh_visual.test_point_sources.PointHost.test_original_host_dedicated_adc_and_known_board_return_local_before_after \
      desktop.dsh_visual.test_point_sources.PointHost.test_ordinary_invited_speech_still_pauses_and_drops_all_point_evidence \
      desktop.dsh_visual.test_point_sources.PointHost.test_ordinary_recording_cannot_be_adopted_or_started_by_page -v

    python -B -m unittest desktop.native.test_takeover_scope_projection desktop.native.test_fixture_control_parent_owner -q

新专项均为原真实Host私页command/SQLite current + Scope grant，无真实worker启动/实际设备输入；绑定不创建任何scope/pixels/proof、错对象/非数/NaN/Inf/巨大整数/已过期拒、二次绑包括延长拒、已有Scope拒；真实短cap2秒换mode/grant/实际时间过期、读图/step票不泄露，新grant拒。原实际最终allow_followup期间调用返回的veto，原grant拒且worker启动0。原实际同root新revision后旧setter不影响新attempt。默认输入仍90，长父cap180仍原30/90；真实原PointSlot/PointFeed与替身Capture的无cap15、长cap25仍15、短cap5截断，均不打开原OS抓图/键鼠/实际麦/API。原正常旧页、读回、点验仍以其原证据范围解释。无实际声源启动接线、真实父grant、真实外部API、真实设备、真实操作/用户视觉体验；没有签2.2。回滚仅回退本次两原组件的收窄接缝和新增测试/本文，原私页安全机制及其他生产代码不变。
