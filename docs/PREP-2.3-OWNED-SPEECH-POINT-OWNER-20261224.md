# 2.3 同源语音/指认：联合闭环的本机 source owner 接缝（准备）

本轮锁定 main `248de740868ece5dda063f0e3c5f9c26d7cc2d19`；代码候选公开 `1ad9bcaf5c9310a496948c2ca3d816b4b4881a87` / tree `52370a849927bff5f749f5dad23fc9c6ab3d5f12`。不签核 2.3，不替代真实完整委托。上一项源时钟 `8dd250d` 的私有 Xvfb 两项真实验证、首轮拒绝/ABI 修复已有档案，不能当作本次 owner 联合验证。

## 最小职责
- 原实际 `Capture` 已由可信本机 owner 明确取得本会话授权，预热原固定 `LocalASR` 后只 arm 一次带 ADC/FIR 见证的 point scope。该组件不打开麦克风、不发送、不启动模型服务、不控制系统。普通语音/文字/Team 默认路径不扩权。
- `desktop/qa/owned_point_owner.py` 仅接受现有精确 `OwnedBoundary` + 原私有自有 `Window`，建立一个 `BoardSource`、`PointFeed` 给原 Host，`attach()` 必须等原 Host 建立同一 `PointTurn`。不从页面或 ASR 派生权限；本次意图还须可信本机显式 read-only 路由。
- `OwnedPointOwner(boundary, app=...,task=...,capture=...,scope=...,asr=...,owner_current=...)` 的 `owner_current` 和原 `PointTurn.live` 都必须是廉价、不等待私页的精确身份/撤权检查。源 native witness 在 120ms 内只能作额外否决，不能成为批准。
- 音频独立 `audio_step(.03)`；native 独立 `pointer_begin()/pointer_finish(ticket)` 的真实 bounded X-clock event 采集每片 ≤65ms（即使无 motion 刷新实际 witness）。如原生丢失、超时、边界移动、动作/多事件不明确，拒绝；这仍不是普遍的 Linux 全屏指针实现。
- `observe_frame()` 走同一原 `OwnedBoundary.open().ForegroundScreen._capture()`，不用另一个屏幕/像素源，也不留下动作许可 Frame。真实 grab 的 host monotonic bracket 后走原 `BoardSource.observed` / `PointTurn.frame` 私页 fresh challenge；在此可能等待前先释放视觉锁，音频和独立 native 时钟工作不等待。
- 画面选择仍是原始规则：讲话中的单一 speaking frame，有两个合法指针样本夹住；另一个严格晚于讲话结束的 current frame。绝不因转写缺词、多个画面或轨迹模糊补造结果。终态仍是原 private `PointPairReview` 的实际二图确认。
- `resolve(draft, 'read_only_reference', owner_current=...)` 只接受原实际 ASR draft 和明确本机 owner 路由；`source_witness()` 返回本进程不透明 task/revision/capture/utterance/origin/window/surface + exact draft 的证据，不是外发或操作批准。等待核对期间继续及时 drain quiet audio 和 native witness，普通新起声/改口/撤回使原参考失效。
- 实际本机确认后，Host 在锁外让三个采样 worker 立即静止，再 `finish(witness,confirmation=LocalPairConfirmation)`；不能预先关闭旧 review/turn。复核原已经确认的 review，拒未读 PCM（新可选 `Capture.seal_timed(require_empty=True)` 在已有读/队列锁内判；普通 seal 行为不改），结束实际采集并单独得到实际 Capture.close 结果。失败、未知释放、过期、原窗口变或重新起声不保存连续性。
- 成功 finish 仅保存同一个实际Window incarnation 的身份见证：旧 PointTurn、旧音频 scope、原 held frame 全部结束。之后 Host 单独明确申请并取得新 input scope/审批、新独立 action frame + fresh challenge；`window_current(witness,current=...)` 重新验证既有 target 与新 scope，只是 identity veto，不能直接动作或送图；`close()` 最终 retire board 并收麦，不销毁 B 的 Window。第一纵切不声称在新 input scope 期间持续监听/语音 Stop；原 task Stop/撤销/明确改口仍由 Host 保留。

## 本轮证据
`python -B -m unittest desktop.qa.test_owned_point_owner`：6/6，真实原 Capture/PointTurn/ForegroundScreen/PairReview，**测试专用**替身 native sampler、scripted PortAudio 与 decoder（不是实际麦、实际模型或真实OS动作）。 
1. 两个独立源时间夹住 speaking frame + distinct current frame，原实际 local pair view/decide/confirmation，通过 finish，真实 fixture close 一次、旧 port 空、scope 失效，grab=2/no action。继续验证 native generation 失效不可恢复。
2. 错角色确认拒绝、无后续窗口身份见证。
3. 在最后 quiet drain 后插入未读语音帧，原子 seal 拒绝，不丢帧宣称成功。
4. 未知驱动释放不建立 handoff；owner 不自动重试。
5. 原真正 frame path 的私页 presence 替身故意阻塞超过 480ms 原 PCM 队列时限，脚本 21 个 30ms 输入帧，全部被原 Capture 消费，队列=0、fault=None、仍有效；只 1 次 image challenge。
6. native witness 过期立刻失败，scope/board 撤掉，不能重开旧 capture。

真实 public ASR 路径仍用原锁定依赖，运行：
```
XK_POINT_ASR_MODEL=<已核官方公开样音/model目录> PYTHONPATH=<锁定本机依赖>:. python -B -m unittest desktop.dsh_visual.test_point_voice desktop.dsh_visual.test_point_fir_clock desktop.voice.test_mic
```
56 项：54 过，2 个同时要求已认证私有 Xvfb 的真窗例跳过。本轮无真麦、API、自有窗实际系统输入、共用桌面或外部模型调用。

## 联合下一步
A 仅接原 Host 一条同 task/revision/turn 私有管线，B 精确同 owned surface 的独立动作/核验；用户本人明确开启这一次麦克风（不得代点、自动打开、重启、外发录音），普通语音先有真实 release receipt，再靠 Capture 全局 slot 阻止并发。用户实际说话、指认历史与当前、独立新 input scope、本机实际动作/独立读回、同一原气泡必须一起验收。未授权真实 API 仍不得调用。旧版接管光场亦不因只开启指认麦自动显示。若联调出现未核实来源/超时/关闭，留证据并拒绝，不能降安全边界求曲线顺滑。回退本独立代码 commit 和本档案，不动 prior locked X11、ASR、普通 DSH 模块，不改 main/发布。
