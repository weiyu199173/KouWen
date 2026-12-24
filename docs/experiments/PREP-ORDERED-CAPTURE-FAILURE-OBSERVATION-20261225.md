# 真实 ordered 录音退役原因 · 内容无关诊断窄片

## 现场失败与已知未知

本人 2026-12-25 新视觉无Key真人试验准确生产代码 784fee531d1521763c00351757ac3ac81eba4790 / tree31bf5db4595b1690e9f12f549ec72af1a1fac1a2：提前退出2，source_reason/retireReason=capture_failed，1唤醒/1完整本地语段/0 idle，实际有效帧774、voiced227、quiet547、onsets3/segments3/decodeStarted3/decodeAccepted1/incompleteCount0，maxQuiet189/consecutiveQuiet60，gatePending=False/readerStage=ready，source join及release known，真实API/图/原音外发/输入全0。此聚合证明该次本机ordered已打开/资格通过一段时间，而非先前严格44.1k ADC arm零帧拒绝；不能从capture_failed判断驱动、CPU、KWS、硬件或具体故障。未读取/保存真人原音或转写。用户已认可新版文字字号，原完整句显示延迟仍不满足旗舰；独立流式临时字幕下一切片，不在本次改动。

旧实际代码：
- 声源 @desktop/voice/continuous.py 295–419：类型/原scope错误、任意读/处理异常、无明示原因退出均capture_failed。实际 ordered read 使用 SequenceScope，不声称ADC时钟。worker KWS/ASR失败走decode_failed/incomplete；decoder_backlog、frame_stall、callback_failed/rejected、expired、release_unknown已有独立退役枚举，不能混作实际测到原因。
- @desktop/voice/mic.py 270–306：callback不等待原互斥锁；busy、任意status、帧数/字节数错误、16块480ms队列满均同MicrophoneOverflow；意外finished为MicrophoneUnavailable。read_sequence原样拒格式、历史、顺序、字节、转换错。原零帧timeout/expiry、callback中止、关闭、时钟门、数据清退、端点、资源上限均不能放宽。

## 只做观测

在原已拒绝的分支附固定枚举：callback_reader_busy、callback_input_overflow（仅实际input_overflow标志明确True）、callback_status、callback_frame_count、callback_byte_count、callback_queue_full、driver_finished；其余实际sequence门为 sequence_format_or_history／sequence_order／sequence_byte_count／sequence_conversion；源实际frame/scope类型矛盾为 reader_frame_contract。原异常类/原给用户的安全消息不变、原callback锁不等待、原队列/FIR不更动、原禁止错误帧成为静音与所有停止/释放条件不变、无自动重试。不是说这些全是已发生的真人原因；多条件原先短路次序保持，仅能报告实际观察的分类。

Continuous只采信实际原MicError携带且固定白名单的枚举（不解析异常文本），或在原读返回后丢失当前性、无异常的退役边界只读实际Capture已有故障观察（矛盾则无证）；未知错误保持unknown，不借事后另一个故障猜原因。只有实际退役原因capture_failed才记录captureFailureKind，普通用户关闭/其它原因null；原release_known另核、不冒称恢复。自然真实/本机诊断的既有终止聚合再限定白名单/retireReason一致，不输出底层原status、异常文本、路径、设备名称、声纹、时间点、PCM或转写，不开设备、不发网、不持久新用户语音。

## 这次实际软件回归

精确基线784fee...，新原创软件测试用真实Capture callback与Continuous ordered reader，虚构PortAudio源/device与合成零帧。先实际新6/6，0.182s：连续真实软件帧后分别触发原status input_overflow/其它status、frame count、bytes、原mutex竞争/原队列满、设备finished及已读帧但最后current丢失、格式/history、sequence order/length、convert、frame contract、未知异常与另故障同时发生（拒误猜）、明确withdrawn不分类、白名单/释放。每场只实际测试替身开关各一次且释放已知，不触真实设备/原音。联合原有原始路径：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.voice.test_capture_failure_observation desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_continuous desktop.voice.test_passive_capture_fault desktop.voice.test_passive_release desktop.voice.test_passive_voice_stop_scope desktop.assistant.test_natural_termination_diagnostics -q
```

实际 93项，91通过、2原公开ASR模型依赖未提供的可选跳过，16.636s；包括真软件原Capture/时钟/原Stop/释放、真实虚构SQLite及自有本机TLS摘要，0外网/真人麦/实际模型/GUI/原音/用户数据。新6已包含在93，不能重复累加。故障真实根因仍未知；可待本人下一次独立无Key选择启麦时才获得固定原因字段，不盲重试或调阈值，不把诊断定性成产品修复。早前真实ADC失败也未据此解决。
