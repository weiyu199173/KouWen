# 2.3 语音指认的严格源时钟夹逼（不是实机44.1拒因修复）

锁 main 0dd19e86e2773479fc236d21cd62799c11b464f3/treecedbc98c270e57c6af5b64609689f86d8a6e5723；CORE R2 与 TASKS 2.3/2.4；原 [真实44.1数学兼容](PREP-2.3-TIMED-44100-20261224.md)、[语音指认FIR/原源时钟](PREP-2.3-NATIVE-POINT-SOURCE-CLOCK-20261224.md) 和原独立精确拒因 270b304f9d0c48bf66f340c51670bd93aeebff99 对照。保持现有实际3ffa语音、普通单源有序ASR与所有权限不变。不启真人设备、不读真实录音、无模型/API，不改用户目标或正式验收。

## 已知实际失败与官方时钟语义

f34df88及1dd2f8c 是用户本人两次明确开启麦后的真实失败：默认/配置44100、Capture开成功，timed_arm_rejected、timed_armed=false，0有效帧、release确认，0实际模型/视觉/输入。1dd2f8c数学支持44.1非指认timed，仍同拒。当前main mic.py `Capture._open` 用同默认设备报告率设置一条独立stream；`arm_timed(pointing=True)` **仍明确只允许已核过的16/48 kHz**（与普通可审计16/44.1/48的timed不是同一权限）；单把44.1加入point白名单不可能解释已拒过的非point真实流。普通真人有序ASR已成功（独立低权限本机文字）不能为声画指认提供ADC时间。

- 官方 [PortAudio PaStreamCallbackTimeInfo](https://portaudio.com/docs/v19-doxydocs/structPaStreamCallbackTimeInfo.html)、[Pa_GetStreamTime](https://files.portaudio.com/docs/v19-doxydocs/portaudio_8h.html) 与锁 [sounddevice 0.5.6](https://python-sounddevice.readthedocs.io/en/0.5.6/api/streams.html) 定义同一流的时间基准、首输入样本ADC时刻，实际报告rate可能不同；时钟必须与真实流同域，不能以host时间、回调收件或原有序PCM代替。
- 官方 [PortAudio v19.7.0 ALSA源](https://github.com/PortAudio/portaudio/blob/v19.7.0/src/hostapi/alsa/pa_linux_alsa.c#L3159-L3184) 固定blob a66f90d5f3a8b29bd0a03547585374a9eebe9a66，GetStreamTime以实际pcm_status timestamp读数（返回状态检查本实现缺）；[CalculateTimeInfo](https://github.com/PortAudio/portaudio/blob/v19.7.0/src/hostapi/alsa/pa_linux_alsa.c#L3409-L3456) 使用同capture status时间与capture_delay/实际报告rate计算ADC。它们不能证明未知用户后端/ALSA插件的实际采样率、时钟数值/精度、时标来源或失败原因。可能是time/rate/开流到设界的原callback故障等，保守未知。原270b304已冻结固定arm_phase/rate/clock枚举与无录音内容诊断，无须另造重复诊断；此支线不修改诊断或真实音频初始化。官方ALSА能力枚举可能短开PCM、sounddevice进口可初始化后端，不能无授权去query/check或改系统默认率来“试试看”。
- 原 `ClockMap` 使用120ms最大采样夹逼区间，原 `SourceTick32` 针对X11整毫秒量化有自身±2ms elapsed校验和严格区间；原 `mic.py` ADC连续性1us。当前main没有已确认4ms跨域误差政策，不自定新的2/4ms/漂移门，不把Gdk时间或wall与音频时钟相减。采用保守真实前后probe区间，不推断跨域offset/比例/外推。

## 已实际复现当前软件时钟缺口

云在精确相关生产blob point_sources.py a158111ea73a3e3b71cba172461fbd0fe1d81b5b / mic.py 8b7d6955547d75913e34c3dec013c999f3124bfe（与0dd19 main相同）运行实际ClockMap和原Capture/PointFeed/PointTurn，唯一音频设备为仓库PortAudio替身；无实际声/屏/模型或输入。
- 向原map加两实际形式的合成设备探针30.00、30.02（两个宿主例示点相距20ms）。当查询支持端点恰好30.02，旧 `before<=, after>=` 共用第二探针，输出零宽宿主bounds，尽管没有更晚严格探针（`old_equal_anchor_is_zero_width=True/no_strict_following_probe=True`）。这是不能证明相等时刻的旧代码行为，不是实机20ms测量或新的阈值。源值重复/有限时钟量化可能在同值区间内，因此单点等值不能证明该端点实际发生在探针调用时。
- 原Capture真实软件arm_point，给实际PointTurn上述两个anchor后，下一探针30.019（宿主顺序继续向前）违反源时钟单调。原ClockMap拒该add，但PointTurn.anchor不看失败，`old_regression_point_available=True/old_marks_still=2/old_equal_bounds_available=True`，可继续用陈旧marks。原替身query/check/open/start/abort/close一次且安全释放；非真实设备。 
- 因此本轮只收窄原audio PointTurn：必须源值严格小于及严格大于端点的两独立真实探针，仍<=120ms原界；不把单探针等值制造窄界，已有正常后探针自然补起止，不新调用设备或退化到收件时间。重复同值但实际宿主bounds合法有序仅不添锚（不能拿重复当新时间），源回退/坏区间永久退该PointTurn，有限聚合拒因无原始数据；断句时缺严格夹逼不得产生speech witness/图对/动作。保留原X11 ClockMap通路、timed/FIR/ADC原门与有序ASR。部分旧合成时钟每块前设置t−100us，在上一块末t+.03后倒退100us，本来不是合法单调流；如新门拒旧正例，只修现有fixture脚本为不倒退且明确标记历史，不放宽生产，不以替身时间证明真实硬件。
- 真正设备后续一次本人醒后明确授权诊断才用原270b304固定原因，不记录原音/原始时间/设备名，不实际模型/屏幕/输入；先看是rate、clock、reader/pretoken/queue fault哪一环。真正指认16/48格式在同人同设备另经明确用户许可后可单独验证，不擅自改变默认设备/系统设置，不自动从严格arm失败切到较低有序或重开其他率。已知实际44.1普通timed仍未解决，本轮不宣称修复或签2.3。

## 精确实现、验证、失败边界和恢复

冻结 `c5492d2bb25de02f0802f5decdeaaf62c171f955` / tree `e730e0583780f052241c40d314587804c83d99d7`（父文档05545ad）：唯一实际逻辑 `desktop/dsh_visual/point_sources.py`，新增 `ClockMap.strict_bound` 供原audio PointTurn独立使用，严格先值<support<后值（原<=120ms宿主夹逼）。旧BoardSource/X11的采样与SourceTick32规则不变；原Capture/ADC 1us、FIR/rates、普通有序/DSH和3ffa/V5都不改。待已正常到来的后探针补尚未夹住的support端点，不额外开源、读设备/等待人为迟延，保留已证首端以免mark ring遗忘；每新有声帧清旧末端证据；断句到时未夹住不给speech witness。数值重复但时间区间有效有序仅忽略，不添mark/复写旧界，同时记原宿主最后采样hi防下一probe乱序；真实回退/异常样本、宿主夹逼非法永久退原PointTurn，清已观察图/轨迹及旧marks，内部固定拒因 `audio_clock_regressed/audio_anchor_invalid/audio_strict_bracket_missing`（无原始时钟/内容公开），同scope/source/权限原门保持。不会以点源退休冒称麦克风已释放；原owner仍需关闭/核实。

- 原4个受影响合成fixture `desktop/dsh_visual/test_point_sources.py`、`test_point_voice.py`、`test_point_fir_clock.py`、`desktop/qa/local_point_rehearsal.py` 只把之前每块前t−100us而上块末t的倒退改为第一探针仍在首支持前、以后前探针在上一末之后。这是脚本单调时间修正，不伪造真实设备精确时钟或扩大验收。其他原fixture（包括原X11毫秒源、已知目标和当前图、原用户判词）不动。
- 当前云一次恢复后精确checkout SHA/tree；新 `python -B -m unittest desktop.dsh_visual.test_strict_point_audio_clock -v` **8/8**（0.030s）。实际原Capture+合成PortAudio、实际PointTurn：16k等值真实支持末端无后锚→实际下一原probe才给出保守界；48k实际FIR历史支持仍由原上一ADC时间得证；44.1原纯timed输出960字节且不能作为point，point arm仍拒。另原20ms示意等值反例前后、120ms含等于边界、不合法回退导致原turn退休且旧marks清、重复同值不添新界且宿主乱序拒、停钟至完整静音尾不产声音关联/两图，均真实软件通过。无原始录音/用户数据、真实API/输入/实际设备0。
- 既有原Host私页两图、PointVoice/PairReview、PointFIR、原X11时间源、原mic时间和普通低权限路的受影响回归：
  ```sh
  python -B -m unittest desktop.dsh_visual.test_point_sources desktop.dsh_visual.test_point_voice desktop.dsh_visual.test_point_pair_review desktop.dsh_visual.test_point_fir_clock desktop.dsh_visual.test_source_ticks desktop.voice.test_mic desktop.voice.test_mic_clock -q
  ```
  **96项，92通过、4 skip**（13.507s）。4个skip均有明确原条件：原固定公开ASR模型/0.wav两项、原需私有Xvfb+同ASR的两项；云重置使先前公开ASR缓存缺失，当前无新真实模型+私人Xvfb复验。不重复装依赖或从真实用户机读取缓存。合计两组100通过/4条件skip，不以旧真实离线公开ASR或旧X11实证替代此次精确候选，亦不以软件替身假称实际采集精度/硬件/真实指认通过。
- 此处的严格夹逼依赖PortAudio真实同流单调时钟API语义，不能直接证明系统驱动毫秒级误差/跨时钟偏移、缓存状态时钟的新鲜或实际ADC采样率/物理采样。没有新数值漂移界、没有自定2/4ms策略。不解释两次用户44.1 timed_arm失败，不升16/48 point的硬件/真实场景结论，不降低独立真实核验。旧270b304精确诊断仍为独立历史候选非当前main现入口；实际本人醒后仅在明确单次许可、当前代码的独立无Key/无设备外发的本机诊断路径安全复用其固定枚举，不整库退回历史或盲启设备、不依赖旧3ffa以外的实际范围。
- 回退仅本次原point_sources窄收紧和4个fixture/新专项/本文，不动旧ClockMap X11/ADC/已验FIR、真实自然语音和原权限。后续只有本人明确实际设备时钟证可用且当前已核格式、安全可用率、真实句子与屏/指针同源、撤权和独立实际结果时才推进正式验收。
