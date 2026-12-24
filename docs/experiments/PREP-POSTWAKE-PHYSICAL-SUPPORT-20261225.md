# 唤醒后物理采集支持：原软件反例与后续验法（无发送）

基准主线 `e338453379f2d225269e3e5c1933111dba668b1f` / tree `00ffeb962272735c1d660df935c69f27c8927618`，原 mic.py blob `88d34552b632826691a8bc63f0eaaf8c624d84aa`。只增加独立测试和本档，不改任何生产源或真实授权，不发API、不启实体设备。普通DeepSeek模式的虚构原语段快照另见独立677741f5，Live延后。

## 已有与缺少

PortAudio callback 的 `inputBufferAdcTime` 属该流首个输入采样的时间；官方 [PaStreamCallbackTimeInfo](https://portaudio.com/docs/v19-doxydocs/structPaStreamCallbackTimeInfo.html) / [sounddevice 0.5.6 stream.time](https://python-sounddevice.readthedocs.io/en/0.5.6/api/streams.html#sounddevice.Stream.time) 描述同流时间基准。原项目已在 `Capture._record_clock`、`arm_timed`、`_timed_bounds`、`read_timed` 中区分该钟与宿主deadline/回调到达；同一严格scope的初始 floor、源/格式、连续ADC、实际FIR支持已有检查。普通 `SequenceScope` 只接收次序；不能把它重新标成秒、凭callback次序或重新开流当作真实物理隔离。

实际本机两次44100严格arm失败仍不能确定是哪一实际driver时钟/格式/源状态条件；原软件支持44100非指认，不等于用户设备实证。后续无额外真麦或API，以下只是脚本替身给定诚实 ADC 情形的原软件证明与确切负例。

## 原软件实际证据

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.voice.test_postwake_support_contract -v
```

云实跑4/4（0.063s，exit0），全部真实原Capture/Converter代码，只有PortAudio设备替身和已知合成PCM、虚构流钟：

1. 普通ordered source接收物理早于约定wake的晚到回调，sequence及FIR接收支持仍在旧接收floor后且合法返回。原TimedFrame升级被拒；这是物理隔离缺口的可复现软件反例，不推断用户实麦一定有此延时。
2. 原严格TimedScope已有效（初始floor在唤醒前）仍允许连续的旧ADC在附加wake cutoff后晚到被原reader接受。以真实原 `_record_clock()` 在夹具中读取本次同流新cutoff，不能凭初始scope/current、收到时刻或 `start_s` 选择完整语段。三率16000/44100/48000验证：44.1/48的实际FIR支持可能仍伸到cutoff以前，哪怕名义新块start已经过cutoff；下一真正全部支持在其后才符合这个数学谓词。没有将任何帧实际发送。
3. 缺ADC/断点导致原严格scope永久拒；不伪造静音、不丢块后接续、不自动降为ordered。
4. 原known软件close后另一source拥有新scope和新ADC floor；原严格初始floor拒旧缓冲，已知全新支持通过。另一新对象的流时间0仍被拒，不能自动从失败strict改ordered。重新创建进程/设备对象或只见close不证明真实驱动的物理边界。

## 如果以后实际授权测试

- 不为普通模式打开真实外发。第一种仅在真实设备严格时钟已单独验证且从本机授权开始拥有同一有效TimedScope时，在原可信wake接受后、同一尚live的capture/stream上读取真正当前设备钟作为新的严格cutoff（原线程/锁、秒域、精度、物理时钟仍须验证）。只接受每个完整选段（含前导与FIR历史）的 `support_start_s > cutoff`，同一scope/owner/source epoch精确当前，完整结束后再次检查源和授权；任一未知/断点/旧票均不得外发。不能重arm原capture、不能凭host monotonic或词文本估算ADC。
- 若硬件strict未知，只经本人另批准的真实动作才考虑源切换。必须先本地撤旧并得到真实释放证明，再在独立新流实际验证格式、ADC和初始cutoff，不从旧SequenceScope或close成功推导物理隔离；失败不得自动改模式实发。在用户下一次真人验证中先看固定聚合拒因，不能要求其反复盲说或擅改系统设备增益/默认采样率；不要输出设备名称、原秒数、PCM或识别内容。
- wake**确认后**新cutoff不意味着同一个wake句尾的音频获准。如果将来要在一句"你好叩问，…"内保后缀的**原音**，需要能够验证wake结束物理位置、同源FIR支持和本人许可覆盖的准确起点；当前弱声学判词/词边界不能猜测。原本地确切强wake文本尾不等于已允许发原音。或者由本人明确另批准待命期间向具体外部接收者处理音频及范围/费用；此次该权限并无。真实发送、接收方、语义准确率、设备驱动/返回时钟、原声画输入都尚未验。本QA无需任何真实连接，仅供设计和真实环境下一次有限验收。
