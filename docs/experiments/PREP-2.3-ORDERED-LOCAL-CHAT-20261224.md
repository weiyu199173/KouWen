# 显式纯本机语音/文字聊天的独占帧序源（非ADC、非操控）

锁定独立真实定时源 b30dfa7507f06dce4f31f2695308e4436da57e35 + 原44.1时间审计，产品CORE及任务验收条件不改。两次本人实际已开麦但timed_arm_rejected/0帧，已明确release、API/图/输入0；实际原因未知，不能以公开样音推断本人麦或时钟已修。另独立固定诊断270b304f9d0c48bf66f340c51670bd93aeebff99待未来适当授权定位。**本候选是不同的明确较低权限模式，永不自动从失败Timed降级或重开，不放宽实际操控准入。**

- `Capture.arm_sequence(local_text_only=True)` 只在原明确用户许可且已实际开的新Capture上一次使用。唯一reader、真实callback状态、native count/长度、固定设备实际报告率及同原有审计16/44.1/48k有理FIR、原有有界480ms队列；新增接受回调序号，拒绝原队列缺序/重复、丢帧/状态故障、格式/历史变化和旧scope。startup backlog只在用户明确已获准开的流内作一次独立边界清空/重置，物理采集实际时刻仍未证明。无设备 `stream.time` floor读取，不构造ADC，对非数字、零、老/缺ADC不伪造时钟；不推断未报告的物理gap。实际包数及收到的真实静音才参与VAD，不以经过时间补录音。单源连续可辨识语音，而非保证实际样本间未丢任何帧。非定时供单纯本机听写文字/明确授权的纯聊天接收方；不授权视图/指认、操作系统、设备动作、跨模态历史帧/Stop、工具、后台执行或其他模型。
- 不复用旧录音：`arm_timed` 尝试（即使失败）、旧被动读取/arm_followup 后不可进入sequence；sequence尝试（即使不成功）后同Capture不能timed或旧被动读取、再arm sequence。原用户选择模式独立；不试图改默认设备或系统增益、不默认开麦。
- `SequenceScope`/`SequenceFrame` 独立精确类型及opaque source身份。序号仅接受callback顺序，FIR涉及前一原帧时support_first为前一序号；没有start_s/end_s。原 `read_timed`、point_scope、seal_timed、ClockMap必须拒绝此类型，不能用ordinal/monotonic模拟ADC。普通模式无旧图片或目标授权。
- `ContinuousSpeechSource(...,read_mode='ordered_pcm',chat_only=True)` 显式可信构造才能选择此模式（默认仍严格timed）。同一个持续源、单reader、有界final worker、wake词/明确点击、同任务原起声/撤权代际；真实安静边界以后才能产生新起声，开流时旧半句/器件积压不当作新wake。原无KWS纯本机只可点击attention。onset/final仍同签名，但时间实参为精确非数值 `OrderedSpeechMark(scope,sequence)`（末为exclusive），同一scope、同一source/utterance；Host必须严格允许chat比对，首start<=onset<end、pre/FIR至多6帧序号差；不可传给原float ADC协议，不可作为控制、证据/语音指认/图片、输入提交。Current是瞬时源鲜活，不是任务权限。实际理解仍独立真实DSH，不以ASR/词汇决定意图或动作。
- 单use Capture/source：当前任务Stop的实际任务事务由Host终止，源 `standby(token)` 同授权回本地待命、废除旧语段，保持采集。用户再次明确07:07：真正受权操控时小球处于已唤醒、高亮直到任务认定结束（无声并非自动待机）；任务Stop不等于撤总会话。**临时静音**只关闭当前声源（可明确 `stop('temporary_mute')`，真release另核实），不能自动停止已经准入的独立任务或撤其操控授权；但旧pending语段/ASR/context/新的声学指令立即失效。恢复由Host本人点击在仍有效原授权deadline、真实释放后构建全新Capture/source/token/epoch，不能复活旧source、不能续期或偷偷改scope；仍实际执行的任务可通过明确点击恢复attention，不造虚假声学wake。若用户总会话撤权/关闭原生入口/拒权/过期，停止相关采集与执行。原Stop独立可用。这里仅源生命周期及两个接口，不是原顶部按钮、任务操作状态与真实恢复UI的交付证明。已明确预启动stop latch，关麦先于异步start也不能迟到开流。
- 正式Siri持久开放是以后明示范围与实际平台验证；本工程仍保留原<=30s capture上限，而不是伪称已支持无限待命/长任务实际全双工。长期正式源不能自动盲开，关闭真实释放未知禁止恢复。

111项联合回归真通过，包括原连续、原VAD/stop/唤醒词/时钟/采集/听写与8项新序列/静音/竞态正反例。公开0.wav实际锁版LocalASR，44.1k PortAudio替身、不提供ADC（stream.time=0、callback ADC缺失），仅显式低权限源和真实安静、原实际FIR及本地识别得到的末稿逐字等原16k直接ASR，标记仅OrderedSpeechMark。未启动真人设备/真实服务、无系统输入或图。另序列启动前已撤、拒伪scope、无法上下切换（包括read_lock争用时已选择模式）、错序/原status/count/driver格式/历史、真实帧不足拒、临时mute真实关闭此来源并旧token无效。不可据此测本人实际PCM或生产语义完整/真人KWS、视觉、动作或跨设备平台。A/B独立Host原宠、订阅、真实当前任务/授权语义和控制边界验收仍待；本分支只源代码。

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<已核验ASR依赖> XK_POINT_ASR_MODEL=<已核验公开模型> python -m unittest desktop.voice.test_continuous desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_dictation desktop.voice.test_wake desktop.voice.test_kws_policy desktop.voice.test_controller
```

回退本commit只撤序列/新增声源状态，不改原Timed和真实操作准入，不用旧实际麦拒绝作为硬件故障证明。不要再让用户盲测。
