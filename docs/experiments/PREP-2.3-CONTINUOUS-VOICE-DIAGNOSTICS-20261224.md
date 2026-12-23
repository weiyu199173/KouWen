# 连续语音前置：本机输入诊断、复用证据与最短实施线（2026-12-24）

基线：诊断候选 1945bad88ba13ffe09ed6d2a288b796769d48653，非 main；连续入口重新锁定 main 248de740868ece5dda063f0e3c5f9c26d7cc2d19。CORE R2、TASKS 2.3/3.2/3.7 不变；一次取稿/手动确认只用于此次麦克风和语音链路诊断，不是正式持续操控体验。

## 已知与未知

- 首次本人语音、真实视觉单项启动器 1945bad 结束码 2：voice_confirmed=false，voice_release_known=true；视觉请求、输入都为零、无终态；未消耗实际模型判断。不能仅据此判断麦克风硬件、VAD 或 UI 卡在哪。
- 本机独立公开样音经原 Capture/48k FIR/实际 LocalASR、原 Host 本地取稿和准确 token 确认成功；209帧、27字、实际归还、同根委托创建、未向真实模型发送。44.1k 替身在原 timed scope 不支持的格式安全拒绝，打开/关闭各一次；不是用户机器实际采集率。
- 本人授权的另一次短系统录音只返回聚合值，安静段 RMS 高于后段、峰值达32768；无法确定说话时序、噪声、削波成因或项目实际30ms帧。本人用另一程序听写成功。不要据此修改系统音量或原320阈值。
- 诊断代码冻结 66027e9ad89f6e4e8367c5dab8c0c05c11b2b51d (tree 5cd0771697c0864639fb0c972b2246906d2436d2)。可选精确类型 DictationDiagnostics 注入原 VoiceController；None 默认无诊断。只记录固定枚举（打开/定时arm/读帧/封闭/释放/ASR/草稿），有限的30ms帧计数、RMS极值和均值、首尾连续静音/有声计数、削波比例及低变化量；不保存波形、文本、逐帧活动日志，不写磁盘，无新网络/设备查询。高于能量门的持续电平提示并不判定噪声、硬件故障或语义。原准入、4有声帧、320 RMS、900ms终止静音、时限、release fail-closed完全保留。9新增（含官方固定0.wav真实ASR）+51原听写及采集=60/60；云端替身设备、不是真人麦或声学准确率。A另核准无Key诊断入口43000d，实机体验独立复验，不因此开放生产DSH或真实输入。
- 同目标双图联合私有Xvfb候选1d7b 实际测试仅55 PCM/1指针/1抓图/0接受图、无ASR末稿，安全关源、实际输入0，仅首轮本机虚构文字；无负载独立实际抓图45.3ms/原ForegroundScreen57.4ms小于120ms拒绝门。不能由此证明联合失败就是捕获超时。本阶段不降低该门，也不强制无指代的普通口述任务附双图。

## 源码区别与最短接缝

- 原 mic.py Capture 提供进程唯一设备位、30ms、固定480ms队列、16/48k timed ADC/FIR边界、真实释放回执。不能并行开另一只麦或让第二reader读同一Capture；不伪造缺帧静音。禁止把 pointing=False 的语音许可升级为采屏许可。
- 原 controller.py `_start_passive_locked`、`_run` 依唤醒后单次续句出草稿；`supervise` 可延长但仅指定计算器旧授权；不能改名变成泛系统授权。原 `_bind_dsh_onset` 已有起声暂停同现行轮的接缝，却未覆盖一次显式开启后的无须重复唤醒连续输入。
- 原 LocalASR `decode_pcm16` 固定 Zipformer2 CTC；PartialStream 仅临时字幕（不补尾/无final权限），正常完整句才有真正解码。公开样音本机曾完整解码474ms，接近原设备队列480ms；不以同步识别堵住reader。持续reader独立，单有界识别worker，独立源/语段代际和同 task/revision/turn；新起声在读线程短锁立即使旧待执行证据失效。不确定的晚结果不重试、不得继续旧操作。缺/超长/不完整/空句须真实拒绝或澄清。依现门槛，不将局部ASR当确定意图或停止判词。
- 一次显式实时会话风险、权限、时限、接收范围确认，之后正常完整语句自然进入同一小黑洞会话，无重复唤醒/领稿/发送；初版无Key只真实本地最终转写/事件，不冒充理解或控制。A把既有本机委托、revision CAS、Stop/起声撤回及原气泡接通；正式意图理解仍唯一DSH，不另建Agent/硬拼文本动作。明确停止先本机撤权；否定、引用、含糊句不当明确停止。范围扩大、风险或未知不可放行，不为流畅度绕过P1监督。用户可随时明确停/退出，失联/超时归还，以真实结果显示。
- 舒适的半句、自然断句、重叠讲话/TTS回声及同声画指代仍需独立验证；先连续源和同委托，再可选端点比较及原控件。先关闭声源? 实时会话中每句结束不可关掉麦再开；最终停止仍必须关源及报告真实释放。视觉持续采样须初始独立授权、同范围/同声源时钟，只传获准必要画面；不能以旧历史帧为当下输入授权。高亮原批准35ab视觉素材未来只伴随真实获准操作状态，不伴随本机普通草稿。

## 开源拼图实际复用核对

当前锁 sherpa-onnx 2.0.4 + numpy 2.3.5；原模型两文件SHA及许可证记录见 [local_asr.md](../../desktop/voice/local_asr.md)。官方检查点 Apache-2.0，当前 ONNX 归档无LICENSE/NOTICE，未声明打包分发已审。优先直接复用原经核验的识别器与捕获、实际本地连续源，**本次不新增模型权重或依赖**。

1. [DSH 官方实验语音](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/voice-input.md)：锁版实验 bundle 实际默认 auto 有Key优先云ASR，认证 WebRemote 全 WAV/base64 上传、单段转写，复用其受控 provider/worker 生命周期思路；不能直接代替本地连续 timed Capture，也不得引入默认网络音频。现有本地模型足以开始。
2. [Sherpa 官方 Silero VAD](https://k2-fsa.github.io/sherpa/onnx/vad/silero-vad.html)：官方 v5 权重约2.22MB、MIT。已有锁版2.0.4实际导入确认 VadModelConfig/SileroVadModelConfig、VoiceActivityDetector.accept_waveform/is_speech_detected/empty/front/pop/reset/flush；新版 [多流API](https://k2-fsa.github.io/sherpa/onnx/vad/stream-api.html) 是锁版之后，不能直接复制。16k、512样本窗口，原480帧可累积精确剩余并保留ADC/FIR支持区间。不改变现有VAD作为准入门，先影子比较，再锁上游具体模型hash/许可/平台实际实时性能和独立反例。
3. [WebRTC VAD Python 包](https://github.com/wiseman/py-webrtcvad)：支持16k、30ms PCM16直接比较，轻量无权重; 若使用须另锁包文件与原许可证并做独立平台试验。不能单凭能量下降判自然句尾或授权。
4. [Pipecat Smart Turn v3 模型卡](https://huggingface.co/pipecat-ai/smart-turn-v3) BSD-2-Clause、小型CPU INT8端点候选， [官方含中文评估](https://huggingface.co/pipecat-ai/smart-turn-v3/blob/main/benchmarks/smart-turn-v3.0.md)。未来只做保守续句等待判据，不能提早发出有副作用意图，不能把官方bench当目标真人通过。适用性、具体hash/许可/误触发/否定和冲突须与真实同任务证据一起独验。[LiveKit Agents](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/agent_activity.py) 中中断代际/可撤销 worker 思路可复用，不引入第二套代理/录音链。[Freefall](https://github.com/walidboulanouar/freefall) 的连续寻址有参考价值，实际会涉及其全屏+音频provider路径；不能复制成默认持续上传或另立Brain。

本记录仅诊断和实施计划，没有真实麦或新增真实API、没有完成2.3/3.2/3.7。后续C独立源模块由A同原Host接；先本机替身时钟、公开PCM真实ASR、快慢解码/新起声/中断/迟到/失败联合测试；B独验。音频源和实际动作准入仍独立。回退诊断只撤回选配observer三文件，保持原听写和权限；正式会话的新接缝需独立分支恢复记录。
