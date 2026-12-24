# 同一操控委托与语音源代际：最小受控联验准备

基线：main 6847e470c7e06ea5f0aa600d50c04a66e5f61ef4 / tree 4856e6ed16c91b721f2fa907a443a1e4661f28c3。依据 START-HERE / CORE R2/R5 / TASKS 2.2、2.3、2.5–2.7 与 [现有接管投影](PREP-NATIVE-TAKEOVER-SCOPE-PROJECTION-20261224.md)。本分支只准备测试合同，不创建生产父授权、默认入口、真实高亮、外设或 API，也不启动第二 Host / Agent。

## 原事实与关键缺口

- `desktop/assistant/continuous_voice.py:ContinuousFixtureSession.__init__` 明确拒绝 `host._pet_preview._platform is not None`；现有 control 模式只允许原本地隔离 DshGateway/text-only/capture fixture，natural_dsh 正式语音仍是 chat-only。不得绕过这项当前互斥门以制造真实操控父许可或让本地语音识别触发真实高亮。已有 `test_continuous_voice.py` 覆盖原 exact Stop/关闭区别、语音沉默不结束已接纳任务；无需重写。
- `desktop/voice/continuous.py:ContinuousSpeechSource` 是原真实一次源。已有 `stop("temporary_mute")` 立即令同 token 的旧音段失效，独立 `join` 与 `release_known is True` 才能证明释放；一次源不能重新 start；真实 source token/epoch、新声段代际与可选旧解码 veto 已有测试。其 `standby(token)` 只清注意力/旧段，不关闭仍有效的麦克风。
- 现有 ContinuousFixtureSession.on_retire 调 _retire_locked，撤语音控制并在其 worker finally _stop_owned 当前原任务。**绝不能**直接复用整 Session 的 withdraw/on_retire 处理临时静音，否则会把已接纳的独立实际操作也结束。Host._dsh_stop_locked 则按 exact 当前 Delegation 原事务撤回同任务与原 PetPreview，不是整个父会话的退出；当前 fixture task_stopped 保留其 standby/授权。
- `desktop/native/takeover_scope_projection.py` 只在原实际 used input Scope、exact linked durable claim、唯一实际 BoundScreen/source owner 与外部真实父授权事实俱全时提供 `TakeoverState`。其 `source_current/source_closed` 特指 **操作画面/窗口 source**，不是麦克风；不能把麦克风安静、语音源 retired 或聊天终态当真实操控开始/退场。原 claim 当前/停止/终态、停止锁存及只读绑定证据已经过独审。本轮无生产父 grant factory，测试中的 ControlParentView 是显式替身，非用户授权、非真实高亮。

## 未来最小可信接缝（不是已部署功能）

必须由同一原 Host 的真实语音操控 owner 管理真实父授权，不由 renderer、ASR、模型或历史创建。把两条寿命分开而仍绑定 exact owner/app/project/selection/Delegation/Scope/workarea：
1. 操作 lease 在已经通过独立准入、真实 claim 和实际窗口 source 存在时存续；普通语音停顿不会使它失效。原 Stop 永远独立、可用。完整改口/撤回照原任务权限和旧输入 veto 路径，不因静音或晚 ASR 复活旧操作。
2. 声音 epoch 独立。接受同版本临时静音的真实 gesture 后先标 muting 并撤旧声段，区分预期 `temporary_mute` 退休与真正故障/关闭/撤授权；实际 call 原 source.stop，再在锁外以 join + literal release_known 核实际释放。未知不启新 source；已获准当前操作及高亮原 scope 保持，此时 Stop 仍可用。仅同当前父范围内显式 Resume、旧释放已知、未到期时建立全新 Capture/source；不得复用 token 或延长原父期限、不得自动开麦。新 source.on_open 实际精确证明后才记 recording。
3. Stop 只对 exact 当前任务请求原 Host Stop；收到 veto 即隐藏旧操作 top。当且仅当原 terminal durable claim、原 Scope 退休、操作视觉 source 确认关闭且同父授权真实结束，才准独立状态条投影。如果 Stop 时麦是静音，保持静音且无自动恢复；原父授权继续待命。完全关闭语音控制相反：立即撤父授权、旧语段和原同任务操作准入，原 Stop/关闭释放保留，绝不能显示 Resume 或接入晚回执。
4. 真实 owner 必须在原实际行动事务下重核 parent version/voice epoch/action serial/task revision/实际输入 fence 和期限。不得把测试替身或 ControlParentView 的构造变成权限界面。用户真实开麦、真实目标采集及模型准入需另适当授权。

## 待执行的唯一新增交叉专项

在现有 `ActualLocalScope` 原 Host/原 grant/真实 SQLite linked claim 测试内（设备及父授权明确替身、视觉 worker 不启动、DeepSeekReceiver.model 必须未调用），接原严格 timed ContinuousSpeechSource + 现有替身 PortAudio Driver。
- 现有真实 claim 的内存 projection，安静 PCM 不结束任务；实际声源 temporary_mute 后立即旧 token 无效、确认 join/release 后才出现可恢复状态，原 scope/claim/task 不变。显式新源 epoch 复用同父但不续期，旧按钮/旧 token 失败；完全关闭则撤父授权和当次任务，不能由旧恢复动作继续。
- 在真实原 claim 仍 live 的静音期，原 Host exact Stop（错误对象拒）只退休本次 scope/claim；核原终态、明确替身视觉 source 关闭、父授权仍待命。静音条只有当事实齐全才呈现，不自动重新开麦/发输入。读回未知始终未核实。
- 直接将现有 ContinuousFixtureSession 接带 ScopeAccess 的 Host 应拒，不打开声源/真实设备/请求。此测试不假设现有 Session 已为正式控制而实现父 grant。

首次远端 checkpoint：仅本文合同，以上交叉测试尚未执行、未签验收，真实父grant、实际设备、原生窗、高亮层序及用户体验仍未接/未验。下一提交仅测试/验证记录，不改生产代码；回退删除该独立准备文件即可。
