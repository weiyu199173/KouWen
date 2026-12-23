# 实际麦克风时间设界第二次拒绝：固定原因诊断（2026-12-24）

实际1dd2f8c1cb8ccdda2826c58cbf66cae7a30e30ea候选在用户本人明确开麦后仍同首轮：source/configured 44100、已打开Capture、timed_arm_rejected、timed_armed=false、有效帧0、确认释放=true；模型/视觉/输入0。**44.1数学兼容不等于实际定时准入通过，实际根因仍未知。** B已独立验证模拟设备的三种16/44.1/48率实际公开样音原Host/原JS/锁ASR及时间反例；不以此要求本人第三次盲试，不改系统输入增益、默认设备、设备率、不新打开真实麦。

本候选在旧arm_timed同一位置观察实际拒绝：arm_phase=read_slot/precheck/format/clock/queue_commit/armed；关闭、过期、已拒绝的Capture故障/已有读取者/旧时间范围；实际流报告率读取异常、无效、与配置率不一致、转换审计失败/现point格式未验；同一PortAudio流的时钟读取异常、返回类型/零/负/非有限、数值精度不足；最后进入队列提交时新故障也要正确归类。报rate_16000/44100/48000/other/invalid等，不披露真实小数率；source_backend仅确认本项目使用portaudio，clock_domain=portaudio_stream_adc是要核验的域，不是实际时钟已证明。成功读取数值只标clock_state=floor_numeric，后续真实ADC连续性仍需独立帧。没有设备名/索引、原始时钟、私有异常字符串、录音或文字。未知错误标unexpected，旧schema1新字段可选或None，经过精确枚举的私有launcher过滤；不更改权限、声学/时限门、读取者/重采样/原1us时钟门，原point仍16/48，44.1仅独立本地语音。

[Sounddevice 0.5.6 官方](https://python-sounddevice.readthedocs.io/en/0.5.6/api/streams.html#sounddevice.Stream.samplerate)：实际stream.samplerate可以与请求不同；time及callback时间同一流钟，不能用host monotonic或wall替代这一证据。[PortAudio v19.7 ALSA源](https://github.com/PortAudio/portaudio/blob/v19.7.0/src/hostapi/alsa/pa_linux_alsa.c) FillInDevInfo/IsFormatSupported 可能实际短时打开PCM做能力查询，sounddevice import会初始化组件，因此**本次没有额外设备query/check/import、未实际查询Host API名称**，也不应无授权仅以「格式探测」之名触及实际设备。若以后本人另同意明确单次诊断，可在其主动开流的路径内获取这些不含私密数据的枚举；先不要实际测试，现有材料无法辨别报告率、流时钟、回调故障哪个原因。

另行准备普通纯本地语音/聊天的独占单源序列模式：不生成TimedFrame、不冒称ADC或真实采样连续性，不与屏幕/指认/输入授权拼接。不从Timed失败自动降级重开。严格状态/count/帧数/队列/生命周期、实际收到帧才计静音；只显式较低文字权限，保留任务停止回待命与关麦撤权的区别。此模式不是此诊断补丁的一部分，不降低原视觉/跨模态的时钟门；精确硬件时间待后续真实条件核实。

锁定实现仅7代码/测试文件及本档案，86/86通过（真实固定公开样音离线ASR、原无Key worker与诊断；所有硬件为替身）。独立反例包含两次liveness检查前后故障、读取者争用/旧scope、错误实际率、错误converter shape、属性读取异常、时钟零/负/NaN/非法类型/ULP过粗、point拒44.1；防私有回执夹任意文本/实际数值或对象，诊断getter失灵的新增反例仍保持原结果。观察不代表可用。复验：
```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<已核验ASR依赖> XK_POINT_ASR_MODEL=<已核验公开ASR目录> python -m unittest desktop.voice.test_dictation_diagnostics desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_dictation desktop.qa.test_real_visual_batch_launcher
```
回退本 commit 只恢复旧粗诊断；实际1dd2及首次拒绝证据继续保留，不能当成麦克风硬件故障或已修。
