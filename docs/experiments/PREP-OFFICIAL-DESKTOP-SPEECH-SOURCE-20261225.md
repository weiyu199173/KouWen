# 官 Desktop 原语音最短接入准备：原真实源 → 官 SpeechToText → 同任务（2026-12-25）

**范围与精确基线。** 用户确认本轮视觉调整后，下次共同做实际语音。工程基线 16fa1a9cee777b882cc09b229ce14b4e4e5fd658（生产 edf21f88929820d83a3fe36c49bc22f3154209e8）；同一个官方 Desktop、原小黑洞身份和真实任务/工作台，使用本人已在官方 App 配置的凭证，不再要求输入一个叩问专用 Key。当前只云端隔离公开代码、原合成 Capture 和自有本机接收器。**未操作本人机器、未采麦、未真实ASR/模型、未提交官任务、未修改正式插件/Host/界面或主线。首轮直接主动开麦、完整句自动结束可以先验，不等于持续唤醒/多轮改口/操控。**

## 已查实的接口断点（不是把文字标成语音）

- 最新 `desktop/qa/native_official_companion_text.py` bd9e0ed4… 的 CompanionHost 一次性文字入口只允许实际 `source='text'`、同原 Host 真实回执，`OfficialDesktopLink` 747213ea… 为单次 reserve、rev1、ask 后 reset、签名目标hash。官 companion plugin `index.mjs` ae8cc48f… 的已证任务链依次同官 runtime create / prompt / follow、核对 requestId/user/message/turn/end；它收到的是原文字，不会识别音频。原文字、外观、工作台均保持。
- 旧真人成功的 `native_ordinary_cloud_dsh.py` be30ecf0… 是独立直开麦长句试验，OrdinaryAudioApproval 0ad7db56… 要求本机掩码 Key，分别绑定 OfficialAsrAccess 和 NaturalDshAccess；ContinuousFixtureSession 18b14c29…、原 `prepare_direct_audio_session` 8b3ae98a…及 `_on_ordinary_direct_final` 严格要求旧 DshGateway/natural_access，禁止在该直开麦模式启KWS/idle。原普通真实音频末稿成功证据仍是旧 SDK 线，不是本官Desktop链。
- 因此不能把旧语音直接改收件人、调用普通公开 `command({kind:'text'})`、把 provider 文本标成已认可的用户语音，或者把固定单次配对重复用于改口。原Host委托源必须真为 voice；现成 `_matching_final`、本机veto、原Host的 `voice_current`/revision/Stop/实际终态继续发力。

## 本次真实官方 ASR 软件证据

此前C只读实物审计记录 [0797595](https://github.com/weiyu199173/KouWen/blob/0797595719c7d55cb00f16df6ad66777493b266e/docs/experiments/PREP-OFFICIAL-DESKTOP-ASR-REUSE-20261225.md)。本轮云重新取得以下确切公开 official npm 0.4.0-alpha.1 的小包，逐包验证公开 registry SHA512 integrity，两实际 `lib/index.js` **SHA256 精确匹配**此前已验证 AppImage (0.4.0-alpha.1 实际 build 30555dc7f7cc1e0e88573621ef7839e155cd7deb)；另 auth JavaScript 同实物匹配。没有再次下载整个 AppImage，不安装或启动用户 DSH，不运行 npm scripts。

| 官方包 | 实际 lib/index.js SHA256 | 下载大小/验证 |
|---|---|---|
| @deepseek-ai/dsh-experimental-speech-to-text | dd096dc7d1fd34e9a8fc6de311a696643f12178d660b48889157793fd18338b9 | 23993 B，公开 SHA512 wGS6RSeuNWCl9jENHj0iCwH6mpyih6ouz3srTx60H33PyWZjzyXxLdPsi9fOmd/hkDlGoSKWb/DSPQ3ytb9WKw== |
| @deepseek-ai/dsh-speech-to-text-deepseek | fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977 | 23077 B，公开 SHA512 aXhIsymzZSbojxEz27NgSjthiqj/BkH7K41Yrzq9VCIeTwXgxGn3aITMckUnKofcz3ska4W78OK3wux40VSInQ== |
| @deepseek-ai/dsh-deepseek-auth | 73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669 | SRI、实物代码一致；仅被官provider模块import，本次不构造实际 CredentialService |

实际必要支持包（公开 tar integrity 已验证）为 cordis 4.2.2-alpha.3、cosmokit 1.10.2-alpha.3、schemastery 3.20.2-alpha.3、@standard-schema/spec 1.1.0、zod 4.6.6，及 @deepseek-ai/{dsh-error,dsh-brand,dsh-timeout,dsh-util-values,dsh-credentials,dsh-launch-environment} 0.4.0-alpha.1。均仅临时云目录，未入仓/未改变官网程序，未声称这些支持包全与AppImage逐字相同。首次 registry 取包曾因代理超时失败；随后直接按已核 URL/SRI 获取两个主要包成功，避免重试实际任务（本次全为公开代码下载）。

**可跑新专项**：`desktop/qa/test_official_speech_source_probe.py` ＋ `official_speech_provider_probe.mjs`；后者不在正式插件运行链及发布名单中。已有 exact 官方 npm 模块目录（包括上述依赖，普通绝对路径，不用用户profile或Key）时：
```bash
env -u DISPLAY -u WAYLAND_DISPLAY -u DEEPSEEK_API_KEY -u DEEPSEEK_BASE_URL -u DSH_HOME \
  PYTHONDONTWRITEBYTECODE=1 XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<独立已核node_modules绝对路径> \
  python3 -B -m unittest desktop.qa.test_official_speech_source_probe -v
```
无完整资产时前两官provider测试显式skip，原source-only测试照常；不得用普通网络路径/实际App profile补齐。Node worker清空credential及桌面环境，自己的 numeric127 HTTP、唯一POST／实际multipart字节检查，阻任意其它fetch/TCP/DNS/UDP/child，确切三包SHA验证；这是软件守卫不是OS级沙箱。没有复用假源当真实许可。同步输入来自本次原实际source的**fake PortAudio**（44.1kHz原reader/实际FIR与VAD/静默门、无人声音），标准16000Hz mono PCM16 WAV由exact DirectAudioSnapshot内存生成，无文件；旧伪receipt、旧源不产生送出候选。真实官服务的 `new SpeechToText` / Provider `apply` / `resolve({providerId:'deepseek-asr',audio:wave,language:'auto'})` / `transcribe(spec,signal)` 均运行真实代码；仅注入合成 auth candidate 和自有 receiver。实际官 provider 的 WAV、multipart、response及取消机制直接复用，不另写ASR HTTP客户端。服务调用未接任何真实官方任务。

实际最终 3/3（3.132s，exit0）：每个测试使用独立 fresh fixture consent/source；原初始响音不产生proof，quiet gate真通过；1.02s停顿继续同一ordinal，原实际50连续quiet帧触发自动硬端点，实际原selected PCM与官POST单file整个WAV逐字一致；正常路径 actual provider **1 numeric127 TCP、1 POST、1 校验** 后返回合成自由句，撤回路径另一个新source同样1 owned POST，真实官方 AbortSignal 在接收期间撤回，返回文本0、不重复。第三原源测试实际关闭/known release后旧receipt不能转成WAV。两个 Node 结果均 realProvider=0、device=0、officialTaskSubmitted=0；其文本来自本机替身，不测真人识别准确率、服务速度或费用。未发任何真实语音、未启动用户设备；不把已证明ASR半段闭环写成已完成官任务。

## 真正将此接入同一官方 Desktop 的最短实施顺序（大Host接口须独审，非已实现）

### 1. 一次本人真实自由句：保原内容、自动封句与官方凭证

- 沿原 direct long 的源生命周期切片，把**本机录音许可**从旧 `OrdinaryAudioApproval` 的 Key和 NaturalDshAccess 分离成受信原生的 official-desktop-audio mint/绑定（旧真实路径不改、不能由HTML flag或模型制造）。保原 `ContinuousSpeechSource`、真实 quiet floor、DirectAudioSourceProof/DirectAudioSnapshot、19.98s retained、1.5s quiet、一次完整 WAV；首测仅完整末稿，尽量不发prefix，麦默认关闭并由本人亲自新开。驱动初始缓存/物理时点限制、原音目标与保留风险、实际单次范围须新明确；沿旧本机原音上限与逐次进整计量，不扩大旧授权。源端事实不等模型授权。
- 同一官 Host 内只在该原生批次有当前audio grant且官方ASR服务真的存在时启用。使用现有官 speech 服务与原已登录 credentials，不读取、复制、导出、二次输入 Key。官可选voice bundle缺失先诚实提示；仅明确指定 deepseek-asr（不启动默认auto/本地重模型），不得擅自启其他插件/账号路线。**真实发送前缺一个关键官方接口**：实际provider源码 candidates() 固定 account-first，accepts:[account,api-key] 和 destination.path; 每次重新resolve。即使只读 metadata 证明api-key已配置/URL正确，仍不是原子授权。最小复用原官provider的 route pin：让该次调用支持固定账单 api-key、唯一 accepts:[api-key]、destination.url=已准官方 HTTPS /v1/tools/asr，保持原UI默认；同实际调用的当前凭证/目标与撤权联动。优先官方受支持的 provider/config 扩展或上游最小变更，不把预检当最终网络门、不读Key、不重写ASR客户端、不改正常其他官会话。找不到可靠 route pin 时不能真发；先按本试验的自有fixture证明协议。

### 2. 接在原真实Host→现官方配对任务，而不是第二个工作台/另一模型

- 当前 `OfficialDesktopLink.ask` 先需要本地 taskId/goalHash，官 `index.mjs` 的 text-v2 grant 文件只认目标字符串；ASR之前原生Host还不知道完整文字。因此明确加同一已认证 Unix 配对协议的**预任务 speech 阶段**，不是重用 text grant/开第二个 runtime：先原音许可 exact proof + source epoch/ordinal + WAV hash/长度/预算/绝对期限与新不可复用 nonce/request，保现 SO_PEERCRED/同启动 secret/HMAC／只本人进程。授予文件仅有限metadata；原音通过同私有channel的有界长度二进制片段（最长639404B含header），不落盘、不写argv/日志、不能从普通网页提交。官已挂ASR provider按本次明确收件方消费一次；返回 exact final receipt 对应同音频hash/owner/source/nonce，临时字幕仅显示。
- 这个预任务 transcript 返回时，原Host须在同原 source/ordinal/当前人物/权限下验证一次性完整receipt。扩展原 `ContinuousFixtureSession`/ `_accept_final` 的**显式官方 Desktop 语音能力类型/分支**，不要放宽通用 DshGateway 判别或把新文字从公开 `command` 走旧 typed。现有 `_matching_final`、原语音 turn/veto/voice_current、`_ask_dsh_locked(... source="voice", fresh=True)` 为唯一原任务身份入口；旧direct和team/natural路径维持原有类型/预算。分支与真实 OfficialDesktopLink capability exact绑定、不可由 browser/model选择。Host同锁先实际 commit delegation/taskId/revision1/LocalReply，语音来源真实记录，再把 ASR receipt 与新 taskId/rev/requestId/goalHash 绑定至同一次配对的 **text task 阶段**。同官方 plugin 继续原 `ctx.sessionController.create/prompt/follow`，核对同 sessionId、user/message.source.rpcId和turn/end与真实reply。ASR仅返回目标，未经Host不得自行prompt；不转给另一DSH，不复制Key或owner cookie。
- 原正式单次text预览可作为此首句的一次任务后端，既有文字入口默认不变。当前普通 direct old 已证“完整封句+实际已知释放后，等待模型可继续”的交接应提取给本官方语音分支：**实际关麦释放确认**与本次已真实接受模型任务后端授权是分别的事实；正常闭源可保原同task求答，用户撤权/未知释放/Stop立即旧票veto，绝不因录音30/60s自然结束假装模型完成或复活旧回执。未声称现有一次 `used`/ask reset能承接后续句子。适配原Host与官方配对必须在源身份/同Host实际receipt/Stop三方独立复验后才启真实模式。

### 3. 可实际复验的下一最小任务闭环门（合成先行）

- 在此前已实际通过的 [同官方 Desktop 原Host synthetic fixture fbd8](https://github.com/weiyu199173/KouWen/commit/fbd8bb1f592ea7e276e379d10dee2055df14a892) 那类独立测试App/profile（源、provider、模型都自有替身）让**同一个 official Host**加载已证 speech Provider + 配对插件。原实际Capture脚本启动前0麦、quiet前0 ASR、真实最终完整源1→本批grant1→官ASR owned POST1→返回exact receipt→原Host真实voice task source+rev1（非 typed）→同官SessionController实际固定synthetic Messages1/turn/end→原小球内容1。观察官方真实列表/事件中的同session、原Host任务/回执、真实持有/释放，不靠ASR响应、进度/接受或测试代替实际模型任务。不要再造新的官Web界面、使用另一个用户scope/实际API。
- 必测反例只有必要的：未授权/未开源/旧epoch/partial/错hash/重复final为0；撤音前0或已经上传unknown且本机原typed task为0；held ASR后撤权/迟回不得入原Host；实际完整句正常闭源与明确Stop分别；已接任务未知时不重发。真实用户测试前仍要实际官方路由pin、受信原生开麦与真实授权的链确认，不把这份已实际ASR半段当端到端签核。
- 后续持续模式：轻量本机 KWS/真实唤醒只做attention，不传待命声；原物理postwake边界与弱唤醒的下一句归属须实证，绝不把弱KWS命中及prewake buffer当任意音频外发。原有 VAD/半句/自然停顿只认完整语义，释放/真实任务寿命不由单句静音决定。再次改口在同官方 session 的真实 revision/rpcId和当前turn上生效，需先证 exact cancel/steer/队列的语义（官方 cancel(sessionId)没有 scoped active-turn CAS、可能包含本人手工任务），未知先本机veto/核原真实终态，不误停其他用户任务。独立新任务和改口要分辨，不默认覆盖；先证原会话所有活动真正完成才待命，未有并发/Live/屏幕/输入权限不冒。此后才恢复自然持续唤醒/多任务，首句手动开麦不当Siri式验收。
