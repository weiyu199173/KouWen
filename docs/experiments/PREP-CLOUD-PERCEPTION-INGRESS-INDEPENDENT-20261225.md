# 独立复验：外部感知归一化与实际有序声源（2026-12-25）

最新产品文档基 `e338453379f2d225269e3e5c1933111dba668b1f`；普通单 DeepSeek-Key 优先，原生 Live 延后下一版。独立审核 A `12927b50203b2252115b68e22a229d0fcca16e87` / tree `107a06fbeacd738fc6c6b520cff0177e075bed8b`（本机同树82dc5cbd653cc147fea3b0bc1f1079aff383594e），C `48315c4b9d8e84627648549ba497ad7b0a02c29c` / tree `d120adc11a60c78602fb0b685609be152b9aeddd`（本机同树0caa5b3e6b040bcfa576c28dbe7a5c19556d0dda）。两个精确只读clean候选，云独立测试不改代码、不启真实设备/服务/窗口，不读取私人资料，不安装SDK。

- A `desktop/assistant/realtime_perception.py` c742209cc413ba2fc82313f86b57aec8be3bac9d，`test_realtime_perception.py` f8bdeb2a84aa82cd0d92d88408eb9aa0f9575704，`desktop/qa/test_realtime_perception_host.py` 7615e41064606e49e02aba474c4872de30d97e72。
- C `desktop/voice/ordered_audio_fixture.py` 4ad7d0bf54691a5a42d46c31e0225e61dc90ca73，`test_ordered_audio_fixture.py` e8c06abed7d5eace9d3c6b152ecbf6b6dcea5a50，`continuous.py` daa3416f41c8f47d9e2c534303c3f994e11dc135，`mic.py` b810966dff423d029d52e12f3894859a7633428e。

在各自原树中实际执行（项目 SDK 未调用；专用虚构SQLite/127 TLS临时文件由正常工具授权）：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_realtime_perception desktop.qa.test_realtime_perception_host -v
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.voice.test_ordered_audio_fixture -v
```
**A 13/13，0.615s；C 7/7，0.645s；命令整体 exit0、0skip。** A中原Host真实软件/SQLite/127 TLS一场，具体只有mock _exchange/合成可信source和endpoint、无真SDK。局部partial及完整candidate取出本身0 model请求；显式原source.on_final后真实假接收1次 Model、0 Search；重复原ordinal再拒，原profile/授权仍守，平台为空。C七项经真实原Capture/Continuous reader，PortAudio为脚本替身：16/44.1/48 PCM/FIR support、强/弱唤醒区别、开前/过期/陈票、scope变化、持票限8帧含held、实际capture fault后立拒、原源关闭一次；没有实际原声或云端传输。独立核两份代码中的固定计数/原因，不输出PCM、转写、票ID、绝对时间、Key。两组分别实际通过，不叠加为一次真实端到端或已获权限验收。

## 下一个最重要的真实软件接缝（而非假装已经联好）

1. A仅MemoryRealtimeTransport exact type；显式owner+confirmed+awake仍需要可信 current callback。begin/audio/end用连续sequence，受信frame/endpoint检查，远端模型/工具/turnComplete、提前final/输入类型错均拒。一次take的candidate只是文字，原Host真实on_final还要同源ordinal/current/任务预算；caption_current/candidate_current读见证不等真实权限。既有Host test明确没有使用C真实帧/完整段，只有合成有效receipt。两个全局owner与原Scope不得被provider赋权。
2. C的`FrameTicket`（opaque source/epoch/scope/seq/utterance）只有最新held/claimed能 `current`、claim一次；实际 PCM 字节由claim返回，票current本身**不保证任意调用者传入的PCM等于claim所得字节**。因此可信adapter必须绑定同ticket与真实不可变PCM/seq/epoch，不能只拿lane.current验证后替换数据。原 `sequence_boundary` 只证明已接收callback顺序、非声卡ADC时钟；driver延迟的唤醒前物理音仍不排除。真实外发前必须有独立许可与可核物理边界或明示允许的测试范围，不能凭这组替身绿打开真人麦外发。
3. 实际 `continuous.py` 中 `_offer_locked(frame,ordinal)` 在 `_Utterance.feed` 前给C lane，既含未开始发言的 `utterance=None` 静默，也含已语段所有尾部安静帧。原 `_Utterance` 保留5帧pre-roll，等原FOLLOW_SILENT_END才截末尾至SILENT_END，原 `_Final.start/end/pcm` 是所取具体范围（end=最后所取support_last+1），与所有lane帧并非相同。A `seal(last_sequence)` 要等于已send的最后sequence，不能靠猜测拿latest lane票作原完整段终点或拼接不完整的回退。当前未实现/验真实source→A→原Host的同一个完整端点。
4. 普通 DeepSeek 累计整文件ASR应最窄复用原 `_Utterance`/现 `_Final`：同source/scope/epoch/ordinal内有界、不可变前缀快照仅用于字幕替换，不改变原真实语段；原 `_Final.pcm/start/end` exact seal提供完整最终音频证据（或真正接线前可信fixture明确模拟该整帧集合）。只一个实际通信worker同时占用，保final额度、慢preview不阻Capture、错票/旧source/关源/断点立即退，避免原本地完整decoder与云final双提交。不能将每个C frame无限入请求或自动盲重传。真实源换普通/Live模式、新设备/服务/费用仍另获权。
5. 下一轮实际有价值的合成闭环：PortAudio固定脚本→原Capture/Continuous source实产真实有序frame和完整段 proof→有界假DeepSeek multipart（1prefix最多仅暂稿、1完整final当前独立receipt）→原Host同根/真实accept+budget→锁SDK可用时再测实际锁SDK，否则诚实mock 127→同泡。负例：short/过长/断点、后续话/旧ordinal、slot限制、错speaker/假final、HTTP已尝试但未validated、重复/乱序、Stop和关闭保守unknown、不再送；partial 0DSH；前后核同源/字段，真实端点而非人工拼造。当前仅前两块分别验证，无实际普通云ASR/真实设备、无自动外发或界面展示绿。
