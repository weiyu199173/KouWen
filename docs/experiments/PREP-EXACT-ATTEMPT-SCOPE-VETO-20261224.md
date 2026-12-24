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