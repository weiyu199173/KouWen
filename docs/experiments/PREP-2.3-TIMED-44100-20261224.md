# 本机 44.1 kHz 定时语音采集的修复（2026-12-24）

锁定 main 248de740868ece5dda063f0e3c5f9c26d7cc2d19。用户本机本人开启的无Key诊断 f34df88：mic_requested/started/capture_opened=true，source_rate/configured_rate=44100，timed_armed=false，timed_arm_rejected，valid_frames=0；voice release known，模型、图与输入0。结合旧 arm_timed() 仅支持16/48，**这是已实证的设备打开后定时准入拒绝，不是ASR错误，也不证明麦克风硬件坏**。当前修复不用更改系统音量、默认设备/采样率、权限、原能量阈值、尾静音/时间门或自动重试。旧 f34df88 的 44100 拒绝记录保留，不能把旧失败解释为现修复已在本人实际麦验证。

## 精确来源与不扩权

现有 Converter 已支持44.1k→16k 的窗化低通FIR；完整30ms 原帧 N=1323，输出固定480样本。每个 output i 的 newest index=floor(i*N/480)，余数为同一整数 divmod，160个不同相位。末输出索引1320、独占原样本界1321，既非1323也非估算的回调时刻。支持历史最多30个已核原样本；起始清零、整个旧帧及跨 floor 的积压丢弃。第一帧支持自新ADC至 ADC+1321/44100（向外取界），下一帧最早支持为前一帧真实ADC+1293/44100（向外取界），绝不使用当前帧时间倒推或补造时间。原1us 数值容差、严格每30ms ADC递进、首帧/旧帧/空ADC/断样/重叠/过龄门保持。原16k identity与48k FIR对照不变。

arm时核对实际流报告率、输入数量、每行整数索引与对应相位的全部31个归一化 taps，不仅仅白名单；捕获中核对该已验证不可变系数组身份、实际stream采样率、转换帧宽和对应的最近认证历史。错误立即失效，清队列及历史、正常退出确认release；不回退到无时间保证的 read_chunk 或自动重开。历史确认额外最多30个样本（仅短命内存，同原FIR），封口/故障/关闭清引用，不声称内存物理擦除。原过程仅使用打开后的设备属性，不进行新设备枚举/启麦。**只扩展非pointing本地语音时间格式**；pointing=True 仍只16/48k，语音许可本身无屏幕、指认、外发或输入授权。后续须另用同源指针/画面验证44.1k组合，不偷换原2.3验收。

## 验证/恢复

以原 Capture、VoiceController、PortAudio 替身跑采集、时钟、听写、被动+Stop、原point/FIR/时钟复核联合 122项：120通过、2既有可选资产跳过。之前64项专项已通过；第一次在只读sandbox试联合套件的 tempfile 不可写与误写不存在的 scoped_stop test module 为测试环境/命令错误，随后用允许临时测试文件的正确命令完成上述联合回归。未修改测试以隐藏真实失败。新增反例覆盖44.1k错误index及phase（相同长度但不同相位）、错误帧宽、回调异常sample count、单样本重叠/断点、ADC缺失/旧值/漂移、换rate、缺历史、替换系数组；点源准入仍拒44.1k。10kHz至16k的旧抗混叠方法实际通过，支持历史的末两原样本不影响前帧、只影响次帧。

真实模型本机离线（固定现有 sherpa-onnx 2.0.4及模型、固定官方公开0.wav SHA256 668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250）：测试侧公开WAV有理插值为44.1k、原真实Capture按1323样本30ms输出480、真实ADC连续；原语音终止静音/封口/已证设备释放后，实际ASR末稿**逐字等于同一公开样音原16k直接识别**，非空且只一次、没有执行或Stop/外发。原设备、源时钟仍为替身；不是本人实际话语、物理设备时钟、实时延迟或实际终端准入的验收。

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<已核验的本机ASR依赖> XK_POINT_ASR_MODEL=<已核验的公开模型及test_wavs> python -m unittest desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_dictation desktop.voice.test_controller desktop.voice.test_deliberate_stop desktop.dsh_visual.test_point_fir_clock desktop.dsh_visual.test_point_sources desktop.dsh_visual.test_point_voice
```

下一步：精确代码交独立验收，A将修复挑入原本机无Key诊断/持续源，原诊断 test 的旧44100拒绝反例改为仍未审准的96k，保留原实际f34df88拒绝历史、新增44100真实可读帧与草稿正例；经独立复核后由本人明确开启麦短语验证，绝不代点或自动开启。持续语音入口单reader、异步有界final，仍无真实API或图、输入。正式3.2、2.3阶段条件不变，Win/mac独立验收仍未做。回退为撤销此独立码提交，保证旧拒绝和原音频模式不变；不要改用户机器。

### 无Key诊断集成

从独立修复8452e060de496f21f9a91d0ed263ae6c3c638b51挑入实际 f34df88 后的纯实机记录 208edeef；保留原 `seal_timed(require_empty=True)` 严格交接，原Host/launcher、真实预算及动作门均未改，另修诊断 timed_rate 允许44100及新正反例。旧实机44100拒绝记录不删，不会将仍拒绝的96k判成已支持。

集成首轮80项中79项通过，一项既有测试文案与208edeef父本已不一致（原始更具体“未取得完整本机诊断回执”，旧断言缺“本机诊断”）。只核正该断言为已真实存在的更具体原文，不更改launcher或放宽任何测试；复验结果如下。
同一80项复验 **80/80**，包括原无Key worker、实际公开44.1k及16k ASR、诊断成功/拒绝。全程无真实用户音频、真实模型服务或系统操作；此树仍仅候选，待独立原UI和本人麦复验。
