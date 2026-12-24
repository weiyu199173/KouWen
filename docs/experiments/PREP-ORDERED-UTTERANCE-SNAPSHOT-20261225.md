# 原完整语段的独占不可变快照（仅虚构普通模式准备）

父为 `48315c4b9d8e84627648549ba497ad7b0a02c29c` / tree `d120adc11a60c78602fb0b685609be152b9aeddd`。保留旧逐帧lane及其7项证据。用户确认先普通DeepSeek单Key分段处理、以后Live，统一DSH/身份/授权。此片不是实际外部ASR、真实发送或授权。

- A/B要求真正原VAD选段，不在运输层猜测静音、把 frame ticket 拼成假完整语段。新增 `source.open_fixture_utterances(token,owner,deadline,fixture_only=True)`，共享原已证fake-only gate；与旧 `open_fixture_audio` 同一epoch排斥，而非并行采集。snapshots模式验证原连续Frame顺序/FIR支持，但不继续排逐帧原音队列。
- `lane.take_snapshot(owner)` 一次领取原不可变 `UtteranceSnapshot(source,epoch,scope,ordinal,start,end,pcm,complete,first_sequence,last_sequence)`。start/end是原 `OrderedSpeechMark`（支持起点、支持末端exclusive；不是ADC秒）；PCM只在内存且repr隐藏。前期快照一次、至少34个30ms帧且原voiced资格、从原候选保留范围扣除可裁尾静音；`complete=False`，非端点/非任务。真正final直接用原 `_Final.pcm/start/end`，须同起点且包含已提供prefix字节。MAX_FRAMES原245（7.35秒），不为外部协议扩写语段长度。
- 要求整个真实原语段在同一lane logical cutoff之后，包括原实际前导及FIR历史，不能中途开lane后裁掉缺失前导来冒充完整句。若不符即拒原快照。原同一个reader仍决定实际完成/不完整；没有新增采集/解码线程，也没新增逐帧队列。未领prefix被真实final替换；已领prefix在final/new onset/standby/退役后不得再取或展示。持有完整snapshot仍须 `snapshot_current(owner,snapshot)` 精确对象/owner/epoch/ordinal/current/原sealed状态核对。领取者只能使用本回执并另核其真实用途；不可凭快照声明真实授权，或自动追加实际说话/控制。
- 仅显式独占虚构snapshot epoch内awake完整语段为此快照，**不再入原本机指令final decoder或on_final**；故A本机虚构外部识别接缝不会与本地重复提交。lane失败/退役不在同epoch静默fallback。原standby KWS及候选本地判词仍在原worker；弱acoustic_followup只注意力，不准开此lane，强agreement获原回调接受后或原可信显式手动attention才可尝试。其他未绑定epoch/frames lane/普通CLI所有默认原路径不变。
- 真实物理待命前界仍未知，SequenceScope仅回调接受顺序。依据原延迟驱动与严格声源历史不能物理隔离的说明，不存在真实外发入口、不自动连接服务、不读用户密钥。不宣称实际云延迟、真人声学或同句wake尾部能安全发送。真实接收方/费用/数据范围与实际物理时间另明确批准和验证。

## 实际软件回归

云脚本PortAudio、虚构PCM/判词/原实际VAD/FIR/连续源，不启真麦、屏、输入、真实API或用户档案。原7逐帧+新4首联运11/11。新真实软件三率16000/44100/48000对照原未绑定本地decoder，原完整裁尾PCM逐字节相等、同原support marks；prefix为实际完整PCM前缀；无第二本机final；中途绑定缺前导不可裁成完整；未领prefix被final替换；已领旧票在新起声/standby/stop/长段不完整时否决；原故障/释放保持。再运行原continuous和capture failure等联合33发现、31过、2旧可选公开ASR资源skip，exit 0。追加第5项单独1/1（弱声学态不准开，原强wake候选后新完整PCM，原仅两个standby解码、0 awake本机final）。三组含重叠，不能相加当新独立数量。最终新5待独立审查，真实用户/实际声学/真实外部均未验。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 \
 python3 -B -m unittest desktop.voice.test_ordered_utterance_fixture desktop.voice.test_ordered_audio_fixture -v
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 \
 python3 -B -m unittest desktop.voice.test_ordered_utterance_fixture desktop.voice.test_ordered_audio_fixture \
 desktop.voice.test_continuous desktop.voice.test_capture_failure_observation -q
```

最终5项的第5项亦可用 `desktop.voice.test_ordered_utterance_fixture.UtteranceFixtureTests.test_only_strong_actual_standby_signal_opens_snapshot_and_no_awake_decode` 单跑。送任何真实端点均不属于本候选。

### 终版窄收紧：不与旧的在途本机指令共存

前版 `677741f5bb589622cc3e9d25aea7eec85e5f8531` 的独立新5/5通过，但B进一步实证：本机awake旧完整段的decoder被held时，前版允许绑定独占snapshot；解除held后原旧local on_final实际一次（非同一ordinal重复快照，但不能声称独占换模式安全）。原反例与代码保留在独立档 [3ba6be3](https://github.com/weiyu199173/KouWen/blob/3ba6be3fb1a2c33c0ba809acb60b743ed8e96244/docs/experiments/PREP-ORDINARY-ASR-SNAPSHOT-INDEPENDENT-20261225.md)。C独立增加更强反例：实际旧decode held，显式attention先切新epoch，旧前版仍允许snapshot开启；原实际单项FAIL .037s，调用收到lane而非None。

终版仅 `continuous.py` 和本实验测试/档变化（原lane, Capture, API不变）：snapshot绑定前后两次都要求当前原已接受强wake的standby ordinal（显式手动attention的anchor为None），即首次awake起声之前；待处理非standby本地job和从真实本地awake decode开始至finally（包含实际on_final回调）的active witness均未退则仍拒，即使人为切新epoch。standby候选的原KWS/本地判词不误挡，无新采集或语义授权。旧半句开始后现在更早拒绑定；另测首次新epoch下实际前导已有此前录音回调则完整快照仍拒、无剪头冒充和无本地fallback。真正已退休旧段后才能明确新epoch绑定。终版原C联合13/13（新6 snapshot+旧7帧，2.397s、exit0），包括上述C held+新epoch旧红转绿、同原三率PCM、强wake/真实原VAD和撤回。非本人麦、非真实服务；B旧同epoch独立定向复证另行记录。
