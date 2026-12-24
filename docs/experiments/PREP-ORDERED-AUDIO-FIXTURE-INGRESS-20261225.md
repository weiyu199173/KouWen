# 已接收PCM次序边界的有界接缝（仅虚构测试）

## 目标与边界

用户明确希望外部模型实时理解语音/画面，普通 DeepSeek 单 Key 路线先行、将来可切换 Live；保留原 DSH 唯一任务主控、原小球和授权/撤回。此片只验证如何消费原本机轻量采集的已接收 PCM，不是供应方集成、不改变默认识别、不接麦克风/画面/模型/网络。受信接缝未注册任何 HTTP、CLI、设备、工具或生产 caller；`fixture_only=True` 只是内部虚构测试调用约定，不是实际发送许可证。

实源基准 `766953a4f43688d12d9e34d3c75e85359360fa30`/tree `9c22106a98523e810103893600123fce7296ea02`（已合主线 `d1d0a7204e964c2b289b111eb1baef000b7a72bc`）。相对该基仅改 `desktop/voice/{mic.py,continuous.py}`，增加 `ordered_audio_fixture.py` 和原软件入口测试。保留原 `Capture`、原读线程、原同一序列转换/故障/最终语段和原默认识别，未增加采集线程或解码器。

## 调用合同

- 原 `Capture.sequence_boundary(scope)` 仅用非阻塞原锁读取已接收回调的次序，要求同一实际 live `SequenceScope`；不读取 `stream.time`、不设备探测。无资格/争用返回 None。当前锁争用性能未经真实设备测量。
- `ContinuousSpeechSource.open_fixture_audio(token, owner, deadline, fixture_only=True)` 只在原 ordered source/epoch 当前、原真实 attention 已接受、唤醒 quiet gate 过后、且本 epoch 未开过时返回一条内部 lane。弱 `acoustic_followup` 不准开（原 attention 本身不等于可发音频的授权）；强 agreement 必须在原 callback 成功后，手动 attention 仍只复用原受信内部调用。截止不得超过原声源；不能借第二条 lane 继续失败流。
- `FrameTicket` 精确对象：`source,epoch,scope,sequence,utterance`（同语段序号或静音 None），不含 PCM，不输出 source/scope 的 repr。8 帧含待领取帧，共最多 240ms（480 个 16k PCM16 样本/30ms/960 bytes）。入口用原实际 SequenceFrame/FIR 支持范围；切点以前的已接收帧及跨已接收边界的 FIR 输入支持均不提供。后续不连续、非法形状、满队列、源变化、过期、未知均一次性清退，绝不跳过音频后接着使用旧逻辑流。
- 可信虚构接收者 `lane.take(owner)` 得精确 ticket；`lane.claim(owner,ticket)` 同一已持票仅领取一次；`lane.current(owner,ticket)` 可在受控虚构传送之前和之后核同票/当前源，已领取票只到下一个 take 前可查，不能重新领取。A 的虚构 AudioChunk/Activity 需另绑定实际回执、PCM、原 source/epoch/ordinal 及任务/revision，不得仅凭 `current(ticket)` 当作语义或设备授权；即使同 epoch 新起声发生，已接收的票不证明上一语段仍可驱动任务。`lane.retire(owner)` 单向撤回、清内存，且原 standby/临时关麦/退出/source fault 自身会否决旧票。已被受信消费者领取的 bytes 不能靠本地清队列倒收，故真实外发未知仍须另门，不重试、不冒回滚。
- 仅原生 16k mono PCM16LE 结果，不为任何供应方制定重采样/协议（例如以后 Live 可能不同音频率）。普通分段 ASR 的整段/暂稿累积需另限时/限字节，并与精确原语段/当前权限关联；本片自身没有真实端点。

## 最重要的未验

`SequenceScope`/`FrameTicket` 是 callback 收件顺序，**不是物理 ADC 开始时刻**：驱动可能晚送唤醒前实际采样，甚至按回调次序合法到达。即使 FIR 的已收次序支持完全在 floor 后，也不能保证物理音频全部在唤醒/授权后。不存在“待命前音已物理隔离”的实机证据。不得把本片接真网络；后续需同一可信硬件 ADC 支持证明（原严格点时钟检查不降级），或独立全新采集源与确定驱动释放/新物理边界并实机验证，或由本人明确另批准待命时的云音频处理。当前未批准后二者的真实传送，原严格44.1k真实 arm 两次拒因仍未知。公共 ASR 音频/费用/保留规则也必须按具体接收方另外确认。本片未打开真麦，未测共享桌面、真实识别精度、远端费用、延迟、源断开后真网络清退。

## 实际软件证据

原初版新6项通过；添加已持票期间原 Capture 回调故障立即否决与未知 fail closed 后，以下在云端**原实际软件源**、脚本 PortAudio、虚构本机库/自有 TLS 中运行，exit 0，100发现、98通过、2 原可选公开ASR资产跳过。首单独续取的进程结果未保全，不另计通过，以这次完整回执为准。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
 desktop.voice.test_ordered_audio_fixture desktop.voice.test_capture_failure_observation \
 desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_continuous \
 desktop.voice.test_passive_capture_fault desktop.voice.test_passive_release \
 desktop.voice.test_passive_voice_stop_scope desktop.assistant.test_natural_termination_diagnostics -q
```

新7项包括三率16000/44100/48000原真实软件FIR支持切点、不可伪造或重复领取及原真实关闭、弱wake拒/原强wake测试语义、总队列含持票满即退休、standby/新epoch/关麦拒旧票、过期和故意错序、原Capture故障立即否决、原锁忙/错scope拒绑定。虚构 wake 判词非真人声学唤醒验收，尚无生产调用或任何真实外发。此前真实拒因聚合仍如实保留。
