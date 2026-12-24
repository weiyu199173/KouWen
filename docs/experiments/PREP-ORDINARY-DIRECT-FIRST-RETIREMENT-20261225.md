# 普通直开真人首验：完整语段未交付的两个软件复现与诊断

实际首验仅聚合：原生 f523e4392ca48fca3ecec0c5b888fa56f7ca3edd/tree bd909b5d；source opened/joined、release known，source proof bound、ASR创建，首 ASR POST 1/validated1、34帧(1.02s)、向上取整2秒、HTTP200、退役且drained；complete handed false、Host/DSH0；worker failure audio_scope_retired、原窗口返回 exit2。用户报告话未说完、仅一次开麦；不知真实话长、不读取原音/正文/用户记录。此证据不能唯一确定实际根因。

精确独立源 `f0ae9d16860fb91cb464b607d4c995adc5c95a20`/tree 084cb29d5900602f2c4119b10ad2506ec410994e，本机同树 82e2e5da629c3282c9ba70669d0ec02abf2b2de1。
原 f523 生产不变的复现测试本机 9d7084b2712f41d8ec07c47c02f746c03887667e/tree d2685bd05418959f9ad111e4f5d1ea201d1995c8，2/2 1.294s。实际 original Capture + 44.1 synthetic driver, actual OrdinaryAudioWorker + synthetic explicitly native-shaped approval/key, fixed official HTTPS symbols intercepted prior to connection to owned TLS 127 only. 持有首次已验证返回，确定性送两独立原连续帧：
1. 1 onset、retained 超过245帧(7.35秒预算，包含前滚和段内暂停)；原 too_long 清段使已发 prefix lane 退役。
2. 原连续30 quiet(0.9秒)形成真实 final；在 worker 尚未领 final 前新 onset，原 one-utterance lane 退役清未领 final；2 onset/1 segment。
两者实际复现与真人同聚合 1ASR/1validated/34帧/2秒/200，complete_handed=false，audio_scope_retired，0 DSH/Host，source released，真实用户声源/真API/真Key 0。不能假定真人遭遇其一；原30秒截止、采集故障/未知也可能使 proof 不再有效。

新片不改任一录音授权、真实外发请求/预算、原VAD阈值、期限、原stop/veto行为。新增只读首lane原因固定枚举、prefix/final发布与领取布尔、sourceElapsedMs（原实际start至首次stop，整数0..30000，未知None，非ADC/无绝对时间），与既有source/reader/incomplete/capture枚举。退役原因保首因，不透露异常信息或内容。界面直接用户的真实未交付原因（过长/新起声分段/到期/采音中断，其他未核实），已接受任务未核回执不冒完成，旧普通KWS/外观/任务泡不变。

- 新2与旧真形态原2、旧fake direct6实际 10/10 4.123s：`python3 -B -m unittest desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_ordinary_direct_official.DirectOfficialGate desktop.qa.test_native_ordinary_direct_audio.NativeDirectAudio -v`。新2分别 directLaneRetireKind=incomplete_after_prefix 与 new_onset_after_final、final实际未发布或已发布未领取。
- 新原DOM direct2/2，完整原JS两套86/86 0.839s：`node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs`。无真窗口/原音。
- B独立同树2实际worker 2/2 1.336s，数字127连接2/非回环0；new+old direct DOM2/2 .262s。上述不重复累计。
- 下一候选须另获明确长句许可，不把旧7.35秒当产品上限；20秒候选受真实源期限及独立模型等待约束，不能延长旧同意或自动重试。未验实际真人原因、原设备/音质/真实API/实际界面感受。
