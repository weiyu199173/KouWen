# 本人启麦、明确核对、仅本机建立同一任务：联合纵切准备

当前独立准备，不更改正式 CLI、CORE 或整个阶段验收。代码 `68b7e858397f29c487e96b853c4ff4551f47cc8a`、tree `3e809d13bc369e1099fccfeb442de359d38f8ff0`；只供 A 的专属实际虚构测试窗/受控视觉批次接入。实际真人麦克风只有用户本人点击明确启麦后才打开，用户本机核对后才建立任务。未经单独明确当次范围、真实预算、出站/动作许可，不会调用真实服务、发送图像或操作电脑。此模块本身根本不含外发、模型、动作或屏采实现。

## 前一次完整双图纵切实际失败（保留）

冻结代码 `1d7b3eca6b9c2d9c47103e26383d15f9ffb6730f`，tree `8591ee58281042640f7c1768b1cdd8449a39520a`。独立真私有 Xvfb 首轮失败，安全拒绝：
- 实际自有 native point=1/backing grab=1/被接受 speaking 或 current 帧=0；公开样音 55 帧，actual ASR final 尚未返回，原页等待双图确定按钮超时，phase=point_missing。
- source starts=1/closed=true，errors=[]；只原第一虚构文字回环 Messages=1，无 Files、无视觉 Messages、无 input，真实麦与真实模型均0。私有进程退出并清理。不是二图或完整委托通过。
- 首个图取得路径：`owned_xvfb_window.py:197–221` 实际小窗 240×148 的 XComposite backing 图、35520 次逐像素 XGetPixel；`owned_point_owner.py:72–79,135–147` 持视觉锁等待 capture，在完成后刷新 native 120ms witness；约 index50 进入第一 speaking 图采集。无细分拒因，不能凭55帧或grab=1断言实际联合失败一定源于图像耗时。其它时钟、source veto、private page fresh challenge 等同样可能。
- 经许可唯一额外**无负载**测量：同窗实际 pixel 45.282042ms、原 ForegroundScreen._capture 57.356076ms，120ms veto 未触发；1grab/0input/0HTTP/无真麦模型。不能从无负载结果推断联合负载的哪个门失败。未再次执行完整测试，未放宽任何时限/owner/focus/clock/私页要求。

用户随后选择优先直接语音明确固定虚构目标，真实视觉判断最多先前/独立读回两次，仅新 scope 自有窗当前图，**不先强迫双图指认，不声称双图已验收，也不把历史图或原始语音交给服务**。正式阶段需求不因此降低。较早真锁ASR/指针/图源时钟验证仍是独立证据，不混为本次真人语义或真视觉验收。

## LocalVoiceRootGate 接缝

`desktop/qa/local_voice_goal.py` 只接受可信启动器的原 `Host`、精确专属 owned-window/input-only scope、不使用 point_then_input、已预热的原 `LocalASR`、唯一已明确的虚构 goal 及本机 batch.bind 回调（严格返回 True）。初始化只配置原 `VoiceController`，不会 import sounddevice、探测、开启麦克风，不走原普通连续唤醒路径。
- `gate.command(payload)` 拦原 `voice_capture`、`take_voice_draft`、`text`、`dsh_revise`，bool 是本次明确接收/拒绝，**False 不得 fallback 到原 DSH Gateway**；其它原控制返回 None 交 Host。真实专属启动器仍须禁用无关 provider/普通发文，暂停/停止/窗口或owner离开走原撤权。
- 只有原真实用户按钮启动一次（exact captureRevision）从 `VoiceController.start_dictation` 到原 12s bounded Capture、timed scope、original VAD、final local decoder。未知 driver release 不能生成稿、不能自动重开。原词句只在原可信本机草稿区显示，由实际使用者点击“填入听写”；helper 验确切 Host draft object/ID、同 source/controller、录音真实 release/worker 结束以及 review 期限，原 Host.take_voice_draft 一次消费。
- 用户可以本机编辑实际识别文字到本轮唯一固定目标；不得谎称识别原声与编辑后目标等同。专属原生 UI 保留原take ACK本页 exact `voiceDraftId` 到本人明确提交，离开/关闭/重载/失联/项目或源变化/提交清除；即使此前真实取过稿，缺或错 ID 的普通typed text也拒。原普通UI不扩权。
- 唯一有效 `text` = 本轮 fixed goal（或原 DSH 前缀+固定目标）、exact `voiceDraftId`、已实际取稿且未消费、90s本机核对窗口、同 app/project/selection/无当前任务，才在原 Host lock 复用 `delegation.start`（project_stamp/真实 Host liveness probe），创建真实本地 root/rev；不走 `_ask_dsh_locked`、不造 LocalReply/假 DSH文字成功，不调用模型。清除原ASR草稿，只有本人明确核对的固定虚构目标进入本机委托。
- `bind(app,task)` 是唯一 dedicated batch identity 绑定 callback，`gate.bound(app,task)` 是精确进程内同 app/task/rev/project/selection 的廉价撤权 veto，不是额度、提交或输入许可。绑定失败、DB不明、切任务等拒后续，不重试。真实视觉 scope 必须另明确许可、fresh page/target checks、有限真实 receiver 和全批预算。
- `gate.cancel()` 立即撤回/丢草稿、request_stop、返回原 controller worker；后续退出原 `Host.begin_shutdown(wait_for_voice=True)` 取真实驱动释放状态，不能把无回执宣称关麦成功。此取消用于真实撤回/离开/关闭等，不用于只关简报气泡。

## 已验与未验

`python -B -m unittest desktop.qa.test_local_voice_goal`：5/5 通过，真实原 `Host`、实际 `VoiceController`、原 Capture+timed read/close、真实 local SQLite delegation 和 Host snapshot；只替身 PortAudio/decoder，没有真人麦/用户语音/外发/模型。
1. 初次普通 typed 拒，真实原一段本机稿与确认目标不同、实际 close=1 后才能取稿；取稿后缺/错 token、其他目标拒；正确固定目标+同稿ID只创建一个真实原 task/rev/current，no local_reply/no 假 replySource/zero gateway.ask。再次取稿/submit/开启及其它task/app拒。
2. 原稿已取但撤回，不能建立任务。
3. 已取稿过期，拒绝。
4. driver实际替身close报错，原 release_unknown，decode/draft/task 全0、不重开。
5. 本机事务建立但专属 batch identity 绑定失败，撤回该根，禁重试。
本轮真实麦、实际用户发话与原 native UI 真按钮、本机实际图文远端推断/OS输入/独立核验尚未完成。下一步由 A 接原生专属UI和全批 guard，B/用户实际联调；禁把上述脚本测试算作真实模型结果。
