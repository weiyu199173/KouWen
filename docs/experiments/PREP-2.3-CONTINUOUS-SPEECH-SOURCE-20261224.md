# 一次明确开启的本机持续语音源（2.3/3.2准备）

锁定 main 248de740868ece5dda063f0e3c5f9c26d7cc2d19 + 独立 44.1 定时语音修复 8452e060de496f21f9a91d0ed263ae6c3c638b51；不改变 CORE/验收。不将一次听写领稿变成正式产品路线。按用户06:54-06:55对齐：任务「停止」终止当前委托、同一开放会话回本地待命；关麦和撤销本次语音操控授权是同一动作，才关闭捕获并阻止新操作。真实范围与设备操控由原 Host 另行授权。可靠实际双图与完整模型+输入联合验收仍未完成。

`desktop/voice/continuous.py` 是既有 mic.Capture 单reader + 本地有界单final worker 的可信组件，不是新 Host/Agent。本机明确可信 start 才能开启一次最多原30秒的 Capture（该限时是现有工程准备，不是最终持久Siri待命验收；不擅自使用旧计算器supervise例外）。使用 `arm_timed(pointing=False)` 与 16/44.1/48k原严格采集、每30ms有声/停顿、原4有声帧和900ms真实末尾安静、原245帧上限及原预录5帧。无有效帧不算静音，1秒持续没收到帧明确撤回；原ADC/丢帧/队列溢出故障即撤回。保留一个正在识别+一个待识别；再拥堵拒绝本次源，不盲丢帧、无限录音或发半句。快速新起声在实际reader短回调即时废旧语段，原段可尚在CPU解码；旧结果不回生。实际语段PCM短期内存，绝不落盘、发网络、保留内部推理。停止清队列、撤当前代际；硬件释放是另一个真实回执，`join` 和 `release_known`，不能以停止位替代清退。

接口：`ContinuousSpeechSource(*,decode,on_open,on_onset,on_final,on_retire,on_incomplete=None,detect_wake=None,on_wake=None,start_capture=Capture.start)`。 `start(authorized=True,seconds=30,deadline=...)` 返回本次 opaque 对象，默认拒绝未授权；`current(source,ordinal)` 只是及时源与latest语段校验，不能当作提交授权。所有回调仅可信Python进程，不从HTTP获取。open/onset/incomplete/wake/retire短回调（真/拒），不得阻塞网络或Host长锁；final独立worker，回调前核源但不持锁跨Host，Host必须在真正同轮提交前再次复核current + 原scope/revision及原即时veto，不能凭早期check继续。onset(start_s) 是原有声sample支持起点；final(start_s,end_s) 为实际交ASR的含原pre/tail PCM保守支持界，均原设备ADC域，不与Host monotonic deadline相减。on_incomplete仅固定原因，无部分文本。过载/驱动错误/失联/源结束拒新任务，回调失败不自动重试。

待命依原已锁 Sherpa KWS 和 `decide_wake(...require_acoustic=True)`，先KWS，未命中不解码句子；仅精确agreement才转唤醒，可携同一句尾部文本进原Host，不另发一次on_final。弱/仅ASR/否定/引用/非完整句不唤醒，原待命内容不交Host。没有KWS只能通过可信明确点击 `attend(source)`；无自动ASR-only fallback、不伪造声学WakeDecision。唤醒不是身份认证或电脑授权。任务Stop对同source调用 `standby(source)`，invalidate旧语段、保持原捕获和待命，若在半句中先等真实静音，不将以前半句当新唤醒；真关麦/撤销会话调用 `stop`。当前KWS词表已有「你好叩问」「叩问帮我」等，原工程仍须真人、室内噪声、近音/回放、合成团队负例、速度和长等待验证；本轮 KWS 用可控真实结构 AcousticWake 替身，**不是实际声学唤醒通过**。无默认监听/自动重开。

86项联合通过，其中8连续源码专项：未授权/无默认开、click后同一流两连续完成；真实原判词的弱/否定拒与exact agreement+同句tail及后续；慢ASR时同一reader实际持续44.1k、旧序号废/新终稿；超出容量撤回不悄悄覆盖；无真实静音不判末句、短句/超长/ADC缺失；阻塞解码时同步撤、迟回拒；任务Stop回待命使旧wake失效；固定公开0.wav真实LocalASR+原44.1 Capture末稿逐字等原16k直接ASR。首轮一个慢解码正例输入仅30个静音帧，44.1实际FIR尾声使首静音块能量高于门，原端点没到；测试补真实安静帧而不改门，86/86。原fixture实际设备为替身，无用户麦、真实外发、模型API/图/输入。另：独立原44.1修复虽公开样音三率测试通过，随后本人真实无Key入口仍在arm_timed拒，故实际PortAudio/时钟原因尚未知，单独诊断，不假称本机完整持续源已可用。

恢复命令：
```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<已验证ASR依赖> XK_POINT_ASR_MODEL=<已验证公开模型> python -m unittest desktop.voice.test_continuous desktop.voice.test_wake desktop.voice.test_kws_policy desktop.voice.test_mic desktop.voice.test_mic_clock desktop.voice.test_dictation
```
A负责真实 Host + 同DSH task/rev/turn 和真实原球进度、失联撤权等；当前仅本机锁SDK回环。B独验。不可将单一能量分类、临时转写或唤醒授权理解成全机操控许可。后续按一次显式待命权限、原稳定声学流、双工回声及完整句尾、真实本机测试，再与独立实际视觉权/原输入安全门组合；保持正式2.3/3.2/3.7未验。
