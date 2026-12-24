# 连续本地语音首字时延：原源码实证与 Freefall 最新版对照（独立验收合同）

2026-12-25 本人真实体验：视觉/文字清晰度可接受，但转写太慢、不达旗舰要求；
本人指出 Freefall 明显更快。先改善**实际聆听中早期可见转写**，不是用缩短静音、
伪造部分词成功、固定命令捷径、增加模型外发或替换原 DSH 来制造快感。
本档基线 [80eee55](https://github.com/weiyu199173/KouWen/tree/80eee55f9a7f75c2896b71d13813a2d5f83855ad)
（开工核 main 一致）；只读合同和一条旧源码真实软件基线，无新生产代码。
C 所负责连续源/捕获诊断/partial 候选另验。本机真人麦、KWS、实时 ASR 速度、
真实服务、视觉/输入/实际 GPU/原窗口体验均未在本档测试。

## 一、真缺口：当前原连续源只在900ms尾静音后开始批量识别

实际源码：
- `desktop/voice/controller.py` blob 2a905a9452c0b131b42033098d3dca7190719ac4
  22–25：MIN_VOICED=4、SILENT_END=19、FOLLOW_SILENT_END=30（30ms×30=900ms
  自动结束确认）、MAX_FRAMES=245。旧非连续听写 controller.py 565–581 已有
  PartialStream 每8个新frame更新显示，但在 reader/capture loop 本身 feed，
  不能直接移植到现 reader/decoder 解耦架构。
- `desktop/voice/continuous.py` blob b8cc5e709099ec86249db78604c1cbfba6e48c42
  _Utterance.feed 41–86 收实际 frame、5帧 pre-roll、完整端点后才切掉 excess
  terminal silence（保留前19静音帧），太短/太长按原状态拒；
  `_read_loop` 295–418 确认源、epoch、新onset及末端才装单 `_Final` pending，
  `_decode_loop` 420–501 现只有完整 decode，一个真实 reader、一个 decoder worker、
  一运行与一pending，不能把预览变成额外完整 pending。首次有序 quiet gate
  也按原30帧，不缩短、不注入静音、不拿缺帧当有效安静。
- `desktop/voice/local_asr.py` blob 35d1fbf19aeb4f7e76096d24e7e3b25bfe52d3a6：
  Sherpa ONNX OnlineRecognizer ZIPformer CTC 2.0.4（既有固定模型SHA、CPU两线程）、
  validate 先加载；decode_pcm16 对原完整 PCM 新建 stream/分块 drain、末尾补
  TAIL_SAMPLES=16000 的**算法零采样**并 input_finished/最终取字。
  这是额外解码工作，不是再等待真实麦克风1秒。已有 PartialStream.feed（末段）
  同一个认别器/非阻塞 owner._lock，每批 contiguous PCM 仅 append/在线 drain，
  不补尾、不 finalize、不作为指令。锁 busy 在 try 外，异常时内部 stream 不一定
  已清；本次任何供帧失败都必须退休整句 preview（绝不跳掉该批继续旧 stream）。
  **另起一个preview线程会使最终decode_pcm16的非阻塞锁直接拒绝，损害正式完整语段，
  因此不是可用加速。**

### 实际旧软件基线（无真人，不是墙钟速度）

从 A 公共 git repo 的 immutable 78cced33 archive 独立临时目录执行以下
最短探针；连接器 compare 78cced→80eee55 仅三文档变动，原
continuous.py/local_asr.py/controller.py/test_continuous.py blob 逐一相同，
后者原 test_continuous.py blob 33d18952908e155802a60ee933ba56e687bdd68e。
真实原 Capture / ordered scope / reader / decoder，原库脚本 PortAudio 替身、
固定虚构解码 callback，不打开任何真实音频设备或 ASR 模型：

```python
from unittest import TestCase,main
from desktop.voice import test_continuous as f
from desktop.voice.controller import FOLLOW_SILENT_END,SILENT_END

class EndpointProbe(TestCase):
    make=f.VoiceSource.make
    start=f.VoiceSource.start
    def test_existing_source_only_decodes_after_terminal_quiet(self):
        consumed=[]
        d,s,e=self.make(read_mode="ordered_pcm",chat_only=True,diagnostics=True,
                         decode=lambda pcm:consumed.append(len(pcm)) or "虚构完整语句")
        tok=self.start(s,e);self.assertTrue(s.attend(tok))
        def add(v,n):
            for _ in range(n):d.push(d.frame(v),missing=True)
            self.assertTrue(f.wait(lambda:s.diagnostic_view()["validFrames"]==d.scheduled))
        add(0,FOLLOW_SILENT_END)
        self.assertEqual(s.diagnostic_view()["quietGatePasses"],1)
        add(0,5);add(3000,12)
        self.assertEqual(s.diagnostic_view()["onsets"],1)
        self.assertEqual(s.diagnostic_view()["decodeStarted"],0)
        self.assertFalse(consumed)
        add(0,FOLLOW_SILENT_END-1)
        self.assertEqual(s.diagnostic_view()["segments"],0)
        self.assertEqual(s.diagnostic_view()["decodeStarted"],0)
        self.assertFalse(consumed)
        add(0,1)
        self.assertTrue(f.wait(lambda:s.diagnostic_view()["decodeAccepted"]==1))
        self.assertEqual(s.diagnostic_view()["segments"],1)
        self.assertEqual(len(consumed),1)
        self.assertEqual(consumed[0],(5+12+SILENT_END)*d.native_frames*2)
        s.stop("expired");self.assertTrue(s.join(2));self.assertTrue(s.release_known)
        self.assertEqual((d.device.names().count("open"),d.device.names().count("close")),(1,1))
main(verbosity=2)
```

实际执行 **1/1, .048s, exit0**。12 voiced frames 后及29尾quiet时 actual
decode starts=0；第30 quiet才正式一次完成 decode，完整PCM=36帧
(5 pre-roll + 12 voiced + 19 tail)，open/close各1。
帧快速注入，不是人讲话录制节奏，.048s 是测试历时不是硬件或识别性能。
已实际确认的是无即时预览且900ms nominal端点门的真实软件原因，
不据此推断本人麦克风/CPU/模型一定慢。

## 二、Freefall 最新官方源码，不是旧67d或性能口号

实际只读 `git ls-remote` 官方 [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall)
main = [5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e](https://github.com/walidboulanouar/freefall/tree/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e)，
比原融合版 67d3757 ahead 17。该精确版 LICENSE blob
87ad63f884afba7ccea1ef3dade5e8a0885d172f，为 Freefall contributors MIT；
如后续真实复制代码须保留版权/许可证并逐项核依赖许可。
本轮未复制代码、安装或运行 Freefall，下面为固定 blob 实际读源对照。

### Voice/VAD/early/interrupt

| 固定实际源码 | 对照实际机制 | 与本项目取舍 |
| --- | --- | --- |
| [audio/voice.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/voice.py) blob f89911e6da63ea1ab8dd072ee59a105f9b40491d，79、116–216 | 默认约1秒一次 growing PCM 整段重转 snapshot；单pending，结束立刻置accept_partials false 并取消未发布，检查结果即使取消仍返回的竞态；但可直接对部分稿执行 addressed/intention complete 评分、满足4-words/.7门即on_intent启动任务 | 复用 optional preview 的有界调度、即时失效和显示意义；本项目已有在线CTC流，无需对不断增大的PCM整段重转。**不复制部分稿触发任务/模型decider、英文词数阈/概率替授权或累计含正文events日志**。只准真实完整末语段提交。 |
| [audio/early.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/early.py) blob ee61115a31750778a7957a37c8364e3e2f66e286，82–181；[local_speech.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/local_speech.py) blob a3694f93d73db77712b611d2f3dbf7efa43fd03d，393–425 | 暂停约250ms先异步整段STT，以后续是否安静/软声/残窗口决定丢或采用提前转写；默认auto只本机，否则on可能云端两次；local_speech 单lock + to_thread，已进入native decoder不保证立即取消 | 有价值的是在等待真实端点的同时提供先于final的本地结果与软尾字/残块反例；不能用该能量概率/提前snapshot替换本项目完整PCM最终解码，不并发争现非阻塞ASR锁、不启云早转写。 |
| [audio/vad.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/vad.py) blob ba3ae9f3c590586cfc0e021537a791fb66bc5f0d，45–113 | 自适应room floor，500ms hangover/90ms start、稳噪 escape，文档指出低于500ms先前截掉短暂停顿后的末字；只在能发preview时拷贝PCM snapshot | 保留原900ms followup完整终点安全策略，不直接降成500ms，用有界preview先降低看到字的时延。以后独立中文尾词/否定/断句/噪声真实重放才评价端点策略；不拿Freefall噪声阈当已证对中文适用。 |
| [server/session.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/server/session.py) blob e55d854768cb052063416cbdeeca3782ef771a36，532–555,614–683,777–800,1677–1712 | PTT本地录音结束入口可复用提前结果/正常完整STT；录音溢出清零，忙的新录音丢弃不拼接；Stop先全取消再等。Live 是不同模型/音频出口模式 | 学习完整数据边界与可中断清退；不用其全 session stop 误停本项目后续独立根、不启 Live/任意外部STT或第二Brain，原 scope/authority 继续；源/worker release未知诚实保留。 |

### 连续帧、按动作流水与六钟证据

实际 [capture/ring.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/capture/ring.py)
blob 32804b610c4d3b1fae3eacc34247f26d390bbb7d，16–76 固定容量/seq/线程锁
及合并唤醒读者；118–164 独立 captured clock/ack时刻判断变化帧（缺 client
capture metadata 可等有限 grace 后退到 arrival time）。
已评估 Freefall 的此思想已接 KouWen 原 readback；**禁止这里回退 arrival
兜底**：原同clock严格采集晚于真实投递后的独立新帧/owner/遮挡/像素/
授权门仍有效，未知结果先核实不重发。不把实时帧流当全屏采集/外发默认授权。

实际 [brain/loop.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/brain/loop.py)
blob ac2fa6325b428353661d3e37dd16fedc0ec15544，2116–2326 每轮 latest frames、
LineParser/StreamGuard 确认完整动作行、并行 assessment、ordered dispatcher，
收到完整行先于整个模型文本结束做质控/安全后派发；拒绝/重新开流不得盲走
后续动作。实际 [server/dispatch.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/server/dispatch.py)
blob 8371d281202ba989186a58a722bfe2cde2ae2a9e，278–351 还有 mode/
stale target/hold/最后一个 await 后再次 Stop 和 client ack。
这是有价值的性能机制，但其 whole Brain/line-parser/相邻动作假设/
固定 instant grammar/默认AX辅助/默认帧出口不能取代本项目 MODEL-FIRST、
纯视觉独立、原逐步scope/focus/new frame readback、exact revision/Stop
及单物理输入 owner。未来只读预取/校验可与当前已准操作并进，下一实际输入
仍必须独立新观察/授权，不将有界准备当已操作，本档**不建议引入第二pipeline**。

最新 [BENCHMARKS.md](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/BENCHMARKS.md)
blob 84bf2601b43338414291131b09bcbca3911649a7、
[scripts/bench_speed.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/scripts/bench_speed.py)
blob 1902b1b33b384a81d56c33d98f6d571d532db43f 的六钟 relative last voiced：
endpoint / 首反馈 / pointer / 首已确认 action / 首文字 answer / done；
并独立模型调用数/图片数/success，脚本587–600、744–764 实际 simulator 标签及
stub delay；PTT release 计时表不测 STT。README 的23ms instant scroll 指
从松开通话键至模拟20ms客户端ack、无模型/真实设备/网络、非实际 STT；
Live 另模式未列在此表。不能比较本次真人本地中文ASR或正式手免声控的整体延迟。
此采样分段思想可复用，非完整性能指标或用户承诺。对原产品 action ack 另要
新图/效果核实，不以 ack 当 verified。

## 三、本轮唯一建议：直接复用原 PartialStream 的同 worker 有界连续预览

不给新 STT/Brain/第二 ASR；可复用的是本项目已经锁资产上的真正在线CTC
`PartialStream`、原 reader/decoder 与 Freefall 的非阻塞调度和作废设计思想。
只要用户在原真实 awake chat 已开启本次授权的 ordered PCM（local-only QA /
原 natural 语音；非唤醒前、非严格视觉声学绑定/权限开口），先显示未完成转写。
不能用 `local_wake_preview` 参数名称冒充当前已有 partial。

- Reader 单独拥有原 `_Utterance.frames`；原有5帧pre-roll/4voiced/MAX_FRAMES
  /30静帧终点都保留。可先沿原controller ≥4 voiced 且累计≥8 frame
  (约240ms nominal、有 pre-roll，非保证首字) 的有限新帧批量，
  顺序 contiguous PCM cursor，最多一 running preview 与一 bounded pending
  preview，一次只向同原 decoder worker 提交下一连续块。无额外 ASR线程、
  不重复加载模型、reader 从不调用 feed 或等待模型/Host UI/网络。
  pending已占、连续性丢、busy/任何feed异常时退休**整句preview**、丢 pending
  及late callback、释放/遗忘stream，不能跳帧拼接/恢复已有 stream；
  原VAD/完整PCM按旧路径，preview overload不误触原 final decoder_backlog/退麦。
- 同 decoder worker 醒来先处理原 `_Final`，然后才 preview；
  final seal 原子使本句preview失效并丢未开始的preview。已进原生decoder
  的一小批无法保证立刻 preempt：等待其实际完成/清退再正常 final，
  不另开争用非阻塞 _lock 或放宽最终准入；不声称一小批计算量等于硬时限。
  适当分批/预热，只实际量化 first partial 和 final latency，保持原
  `decode_pcm16` 重新从完整真实PCM得到唯一可接受终稿；本轮不把已有
  PartialStream.get_result_all 乃至 Freefall 提前稿直接变成最终文字。
- 每个 preview 工作绑定实际 source token、scope identity、utterance ordinal、
  source epoch、preview generation，且 awake/live/not sealed。原
  `ContinuousSpeechSource.current(source, ordinal)` 仍须允许 sealed 真final，
  **不要修改通用 current 伤害正式接纳**；另设 preview-only current witness，
  在提交/ASR回/实际 caption 投影前后都独立核对。新 onset、short/too_long、
  standby/Stop/reset epoch/close、final seal、source scope/profile/selection 更换
  同步清本句预览，不允许迟到文字再出现。可选 preview callback False/未知
  只放弃预览，不能复用现 `_signal(False)`（会退休整个正在用麦的source）。
  callback不持reader condition/Host锁或等待SQLite；避免 `_signals` 外部慢
  callback 反阻 reader 或形成锁反向，使用原两阶段本地视图复核。
- `continuous_voice.py` blob 2ad957937fff2a0c0cb11af2920f67e2c23fdbb4 的
  `view()`/on_onset/on_final/_matching_final 原只本地最终文字，
  新 partial 只读当前turn显示、独立字段/标签，final尚未接收不增加 localFinals、
  不设 turn.final、不创建 Host task/budget/model call/语音控制。
  仅当前非空 preview（已有 _visible_transcript/≤320/Unicode控制门；
  空字可清而非保留前一partial），原完整final独立保留。原
  `pet.js` blob f25a8093359757a06e1e513d490f4136dfcf43c2 的960行 local-only
  仅 status=local_text 才映 transcript，自然模式还要求 awake/listening；
  partial路径应明确如 transcriptKind=partial 并核 actual listening/awake，
  **不伪造 local_text / localFinals / delegated_text / 任务接纳状态**。
  同原本地转写气泡 in-place 替换显示，final覆盖，Stop/待命清空，不一词一任务泡。
  未唤醒音频从不显示/提交/外发，原本地 KWS 同句后缀规则不改。

### 新候选的独立实际合同（待 C 精确冻结，不作已验）

1. 原 Capture 脚本连续真实帧 + fake incremental recognizer 记录 exact feed
   顺序/调用线程，awake后给跨8帧多批未结束词，至少一次当前partial可见，
   正式 final/Host/模型预算仍0；30尾静音后仅一真实完整final，比较baseline
   原5+N+19等完整PCM、内容与exact source/ordinal/epoch，不损尾词；未醒/
   quiet gate 不出稿，短、太长、缺块及无声拒不自动提交。
2. barrier hold 单 preview feed，让 reader 继续消费真实脚本帧并触发下批
   积压/终点；preview整句失效、不补帧、不重新粘接、不因非阻塞锁造成
   complete final误失败。实际检查同一decoder worker、同一model、最多一
   preview pending/一 final pending，final优先；超时/cancelled旧 C++
   返回不写旧界面。最终到达新onset的veto不重写旧结果。
3. 同 epoch/ordinal 新声、final seal (完成前), Stop、关闭/撤权、回待机、
   project/profile/selection替换，各取至少一 hold/release真实负例：
   不可迟出现或提交partial，UI只更新同一当前字幕泡，未启源无假提示。
   optional empty/invalid/overload/reader fault/preview callback拒均不增加
   模型/任务/权限或伪localFinals，源清退仍核真实release；unknown不自重试。
4. 时间证据独立分段：接受真实首 voiced frame 到 first nonempty partial
   (worker发布) / UI真正可见（另核轮询/renderer）；最后真实 voiced frame
   到 actual endpoint seal、endpoint→final decode start→current Host final
   accepted；未发生显示null/未测，不填0。脚本Count可证明边界，
   monotonic相对CPU时间不能推为硬件/ADC。若已有公开锁ASR/权重可用，固定
   已核公开样音 warm/cold 分开，>=一个完整语段 +软后缀/停顿、测首可见partial
   早于final，完整末稿与原最终解码等价、错误率/截尾未退化；本轮不强装权重。
   真正本人麦/端到端反馈需另批。六钟报告由 Freefall 思想借用于后续实际
   整链：endpoint/feedback/pointer/ack action/answer/done，增加独立
   first_partial、final_accept、post-action fresh readback/verified；
   每段区分 local frame/Host/renderer，attempt和验证/真实效果不混。
   只用固定聚合与相对值作虚构测量或本机明示诊断，无原音/原话/原屏、
   Key、query、身份、绝对时间戳、持久日志。

本轮不实现第二套听觉/视觉/planner，不改变已冻结真实API/语音权限与
旧单根及下一独立FIFO验收；最窄部分由 C 实际原源接线并独立复验后再决定。
本档回退只移除独立文档，不触用户资料或任何设备。
