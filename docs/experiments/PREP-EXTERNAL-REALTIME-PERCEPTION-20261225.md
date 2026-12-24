# 2.3／3.3：外部实时感知的有界输入回执接缝（仅 memory fixture，2026-12-25 UTC+08）

## 本人目标和边界

02:57 本人强调要将获准感知交外部模型，不能把全部 ASR／视觉理解压在本机低配置电脑；DeepSeek+原 DSH 保持唯一任务主控、身份、记忆、授权和实际工具／控制／核验。云端感知只给临时转写、候选完整目标等原 Host 可再核的输入，不成为第二 Brain、不调用电脑。随后本人明确普通和 Live 双模式；模型服务选择与具体真实音／图、Key、期限、费用另行确认。现准备第一片 audio-only streaming interface，**不发真实服务**，不是在本机模拟之后宣称已接外部。

## 固定源证据（仅阅读，未复制第三方源码）

- 官方 Google [Gemini Live](https://ai.google.dev/gemini-api/docs/live-api) 与 [capabilities](https://ai.google.dev/gemini-api/docs/live-guide)／[WebSocket API reference](https://ai.google.dev/api/live) 2026-12-25 读回：Live 1 turn-based with interruption 与 Duplex 1 full-duplex 是不同模式；后者用 Live Interactions，不能冒老 Bidi 同协议。Bidi 音频 PCM16LE 16k 输入/24k 输出，真实 setupComplete 之后方可发；inputTranscription 独立、可能无序，现文档 transcription 结构无明确 finished；turnComplete 是模型回合，不是用户完整语句。manual activityStart/End 或 auto VAD audioStreamEnd 与完成提交的含义须区别。当前不使用真实模型输出音频、视频或工具，不能据音频模型 turnComplete、话音暂停或片段猜完整任务。
- 原公开 [Freefall 5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e](https://github.com/walidboulanouar/freefall/tree/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e) tree b60e72c284e6ec1bacf025c5061b6ff9b7573a9b，MIT blob 87ad63f884afba7ccea1ef3dade5e8a0885d172f。实际 Python [live/base.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/base.py) 56990fc2 将语音/视频传输与返回事件区分，[live/gemini.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/gemini.py) a4aed2c2 与 [providers/gemini_live.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/providers/gemini_live.py) c11858d8 实际分片发送、看屏≤1FPS、独立对话事件；[live/interactions.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/interactions.py) 3dc8aebe 另一事件协议用 transcript id/source，存在补静音保活／自动 reconnect；[live/openai.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/openai.py) 230cfd2d 另一 provider。借分离收发、细分事件、有界／可撤思想，不搬 Freefall Agent、tools、重复后台 runtime、自动重连/恢复、随意 URL/Key、屏/动作。其 Bidi `inputTranscription.finished` 的实装依赖不等此刻官方协议已证，不能把该字段当本系统真实可派任务的 proof。
- B 官方核对（另专项详列）：[OpenAI Live conversations](https://developers.openai.com/api/docs/guides/live-conversations) 的 transcript delta 无 item ID/完整回合事件；[Live client delegation](https://developers.openai.com/api/docs/guides/live-delegation) 仅委派 id/offset/target，非完整用户语句和授权。[OpenAI realtime transcription](https://developers.openai.com/api/docs/guides/realtime-transcription) 的 gpt-live-transcribe 是单独转写能力，24k PCM、由客户端可信端点显式 commit，实际 committed item_id ↔ 对应 normalized delta/completed/failed 可核，跨 item 异步归属须验证。**未来实际 provider 接入须各自证明官方事件、格式与权威关联**；本地 16k 输入不直接发要求 24k 的真实模型，未来用独立已验状态化转换。DeepSeek 普通 ASR 为每次完整文件 HTTP 批识别，不能称 WS 真流式；另片只在确切最后整段、有限累计暂稿与独立请求／音频时间预算下复用此临时／最终可信门。此处无默认 provider。

## 精确源码与接口

基线 `56d14bcd5adb812e96cc483427d3c110c39de6bc` / tree e4cc92c1b5ea51a5731e51f46340150a9e126b1e。受测本机 `82dc5cbd653cc147fea3b0bc1f1079aff383594e`，公开 `12927b50203b2252115b68e22a229d0fcca16e87` 同树 `107a06fbeacd738fc6c6b520cff0177e075bed8b`，只新增：
- `desktop/assistant/realtime_perception.py` blob c742209cc413ba2fc82313f86b57aec8be3bac9d
- `desktop/assistant/test_realtime_perception.py` blob f8bdeb2a84aa82cd0d92d88408eb9aa0f9575704
- `desktop/qa/test_realtime_perception_host.py` blob 7615e41064606e49e02aba474c4872de30d97e72

实际接口 `RealtimePerception` 只接受确切 `MemoryRealtimeTransport`（fixture 内存两队列≤16，不接受任意 transport、URL、Key）；不可共享同连接/另 owner，明确独立批准 audio+当前已有唤醒/source/epoch/deadline（本片只可信合成）。创建对象不连接/无字节，未获准不得 start；observed 失效永久拒；控制 begin/end 与音频送前/后反复校验当前真实 owner/activity/receipt，最多有界 frame/次数/有效期，失败、积压、gap、错 proof、未知、interrupt/源退/关麦/断开立即本机 latch/清空、不重试，确切 C ingress retirement callback 与内存 close 分别记录 literal true/false，无真实远端撤回保证。每 packet 固定本机16k PCM30ms=960B；C 单个 Capture bounded ingress 后续对接 exact FrameTicket take→claim 一次→current 再核；本文件不是第二采集队列/PCM生成器，尚未接 C 实际声音输入，且 ordered 接受序列无物理待命前隐私时钟证明，真实外发必须依另外已审 source/provenance 及本人许可。

`InputEvent(activity,serial,kind,text)` 为已由未来独立 provider adapter 规范化的 **用户输入**临时/完整快照；fake 提供 exact opaque 本地 activity、连续 event serial。仅 interim 给临时字幕，`caption_current` 可复核该观察。完成需本机真实当前局部端点/末序见证 seal + provider 独立可证最终 input receipt；早 final、空/超长、错 activity、重复/乱序、模型回合/生成音/图/工具全拒。旧已完活动迟来 final 或 interrupted 丢弃，不替换新活动。候选 `take_final` 单次，`candidate_current` 交原 Host owner 前再次 recheck；断连/新活动/撤销使已取候选不可继续。此处只证明完整转写候选、**不声称已懂语义或赋权**。没有调用 DSH／Host 函数或任何执行器；原可信源 owner 必须自己通过既有 exact 源身份、完整 marks 和 task/scope/current admission。报告固定内容无关计数/状态，原音/文字只活期内存，关源退役清除，不记录或持久化。

## 实测

最初实际12/12 0.836s，随后加已取候选/临时字幕再次当前核对、迟到旧 interrupt、已观察错误有效醒状态闭锁，最终 exact **13/13，0.453s，0 skip**：
- 12 组原内存 transport tests，包括未授醒/错 owner、不能共享连接；固定帧/receipt 顺序、预算、过期、积压、未知 send；实际线程故意阻塞发送，撤权先返回且旧包无法进入已关闭内存 transport，尝试保留、无重送；send 完本机 receipt 失活清除。已完成候选随后断连被拒、旧 final/interrupt 不扰新、初始未 seal/provider 类事件无法变完整。无日志正文或原音。
- 1 组真实原 Host／真实临时 SQLite／原 DSH 私有中继／自有 HTTPS 替身，原可信合成有序 source events（无真实音）。实际 interim、seal、fake provider final、取候选均 0 Host binding/M/S；仅该原可信 source owner 依原 exact n/start/end、现候选 current 显式调用原 `on_final` 后，真实原 Host 建立同一根 rev1，实际本机 owned TLS 1M request/1validated、0Search、原文字回复；无 Scope platform，重复原 final 拒。没有自动发送/执行路径。

复现（Python 3.12、本机 OpenSSL；无锁 SDK 或声学权重下载）：
```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q desktop.assistant.test_realtime_perception desktop.qa.test_realtime_perception_host
```

C 实际 ingress 源与此 adapter 后续共同验；B 独审 exact。当前不假称完整用户 ASR、真正实时云延迟、双工语音播放/回声、音画指认、普通 DeepSeek 多 ASR请求、真实云 provider 认证或首发闭环。下一片仅普通 DeepSeek mock HTTP 累计 1–2 可选暂稿＋原真实本机完整端点最终整段，请求/累计上传秒/体积严格合并预算，未知/失败不重试，挂同规范化门。Live provider 实际选择、新服务收费、音画／Key均待明确本人范围，不改现真实候选、不开真设备或网络。
