# 外部实时感知路线与单一 DSH 主控接缝（2026-12-25）

**独立只读设计审查，不是能力上线或真服务验收。** 基线 `d1d0a7204e964c2b289b111eb1baef000b7a72bc`；原真实 3ffa/a55 候选、模型调用许可、预算、Owner/ActionGate 不变。用户指出本机负担和转写延迟，要求外部实时优先；尚未选定新增服务、API Key、音频/图像接收方与费用。以下于 2026-12-25 查阅官方公开文档及 Freefall 固定源码；没有创建、连接或试调用任何实际模型/音画服务，没有麦克风、屏幕、输入、私人资料或 SDK 安装。公开文档会变化，实施前再次核接口/版本/价格/地区。**订阅额度不等于 API 额度。**

## 三条路线，先辨清协议，不另造执行 Agent

| 路线 | 官方实际能力与取舍 | 首次实施边界 |
| --- | --- | --- |
| 全 DeepSeek | `deepseek-flash` 当前指向 V4.1-Flash-1214，视觉与专门 Computer Use；ASR 整段上传后整段返回；TTS WebSocket 可流式输入输出。单 Key 比较简单、适合轻量本机，但整段识别无真正实时 partial，也不是全双工音画会话。 | 现 DSH/Host + 独立整段 ASR/TTS 适配，不为模拟实时反复上传重叠语音。 |
| 云端流式 ASR + 原 DSH | 首选评估 `gpt-live-transcribe`：真正增量文字及逐提交 final，24k 单声道 PCM16、无函数调用或语音输出。本地只做轻量 VAD/PCM、所有语义决策仍由原 DSH。最快补眼下字幕/完整语段接口、仍需独立新服务授权。 | 一条仅声音的已授权流；字幕 preview 不执行，实际 item final 经本机完整段与原语义门才可提出同根委托。不可开图像、工具或代价不明的自动重连。 |
| 云端原生音画感知/对话 + 原 DSH | **GPT-Live-1.2 client delegation** 与本项目单一既有执行 Host 尤其契合；Gemini Live 1 是可打断轮式对话，Duplex 1 才是新协议全双工连续音画，后者英语优化且非 always-on 用途。相比纯 ASR，真正全双工前端值得后续评测，但其部分转写、模型主动建议不是完整指令或授权。 | 外部前端负责感知/对话建议，原 Host/DSH 负责目标、任务ID/rev、权限、操作、独立核验与停止，禁止另设云工具执行器。先只音频和受控替身，单窗视觉另授权。 |

### 1. DeepSeek 单 Key：非实时 ASR，不冒称 Live

- [ASR 官方指南](https://api-docs.deepseek.com/guides/asr/)：`POST https://api.deepseek.com/v1/tools/asr`；multipart `file`，PCM16 WAV 或 Ogg Opus；WAV可 8/16/22.05/24/32/44.1/48k，双声道只取左声道；最长120秒、8MiB。自动语言检测包含普通话/粤语。响应字段 `request_id,text,duration_ms`。服务明确不流式，不能提供实时字幕增量。整段完成后只一次请求，原本地有限 utterance/current 检查、失败和撤回不重试。
- [Computer Use](https://api-docs.deepseek.com/guides/computer_use/) / [Vision](https://api-docs.deepseek.com/guides/vision/) / [模型定价](https://api-docs.deepseek.com/quick_start/pricing/)：V4.1-Flash-1214 起的专门 Computer Use，保持 `deepseek-flash` 模型ID；官方 DSH 原生 Computer Use 说明针对 Windows/macOS，勿把 Linux 的 Wayland 未核单窗采集/系统输入冒充可用。仍用原锁版 DSH、模型视觉提议与本地 actual owner/current/ActionGate、独立新帧读回。文本模型接收图像不是持续音频/视频原生输入；GPT-6.2 Astra/Sol 同样不要称原生实时语音模型。
- [TTS 官方指南](https://api-docs.deepseek.com/guides/tts/)：`wss://api.deepseek.com/v1/tools/tts`，可信后端 Bearer header；`event:text` 多段、`finish_text` 收束，二进制音频、最后 `event:finish,code:success` 或错误。默认PCM24k单声道，可选Opus；单会话最长30min，60s无文本终止。完整终态不等本地已播放；停止先撤播放队列/关闭同session，未知不继续或重播。仅实际已核结果可读，不能朗读模型中间推理/工具自述为完成；未获音频输出授权不启。
- [Open Platform 条款](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html) §5.5/6 与[隐私政策](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html)：应用自身对下游个人信息处理/披露负责，API调用可能计费；本次公源看不到足以承诺API音画零留存的依据。不得由旧仅文本许可扩大至原音频或图像。

### 2. `gpt-live-transcribe`：真正增量字幕且有已提交 item 的终态

[官方 Realtime transcription](https://developers.openai.com/api/docs/guides/realtime-transcription) 及 [model](https://developers.openai.com/api/docs/models/gpt-live-transcribe) 当前首先建议该模型。
- 可信原 Host 私有适配器连接 `wss://api.openai.com/v1/realtime?intent=transcription`（非 model query 的对话模式），Bearer，严格固定 `session.update.session.type=transcription`、`audio.input.format={type:audio/pcm,rate:24000}`、`transcription.model=gpt-live-transcribe`。**该模型不支持 server/semantic VAD**，`turn_detection=null`，等待当前配置应答后才从本地已授权源发送。
- 持续输入 `input_audio_buffer.append` base64 已验证 mono PCM16LE；本地轻量端点确立后一次 `input_audio_buffer.commit`。以实际 `input_audio_buffer.committed` 的 `item_id` 关联当前本机 capture epoch/utterance ordinal；`conversation.item.input_audio_transcription.delta` 仅暂稿，`.completed` 的 `transcript` 才是该 item 的转写终态，`.failed` 拒。校验 `content_index=0`，完成事件可跨段乱序且可能先于 commit ACK；有界缓存未确认 item，不以到达顺序拼句、不把重复或过期当第二提交。
- ASR final 只是文字，仍可能错听/出现半句/回声；原 Host 唯一完整语义门、当下source/授权与新 revision 仍必要。名字唤醒/闲置保默认本地（或明确备用手动唤醒），不得以云 VAD 给任意背景谈话赋权。暂稿不得触发 DSH 外发/持久记忆/动作/Scope。新语音修订/Stop/关闭，立即本地退休旧 item 和待出站队列；断连或终态未知不回退款、不自动重放音频。若服务未选择，适配器只能注入虚构事件。
- 官方模型页所列音频时长价 $0.017/min（查看日，不作价格承诺）、额外 DSH 自己计费；无图片/视频输入或工具调用、无语音输出。语言提示/关键词能力及中文实际名词、数字、口音、犹豫/修订准确率须用独立固定公开样本和获批真人测试，不把文档当实测。其完整 item 绑定比下面 GPT-Live 的滚动字幕更适合第一段低延迟提交契约。

### 3. 原生实时前端：GPT-Live 优先适配研究，Gemini 两种协议需区分

#### GPT-Live-1.2：官方原生 client delegation

[官方 model](https://developers.openai.com/api/docs/models/gpt-live-1.2)、[delegation](https://developers.openai.com/api/docs/guides/live-delegation)、[会话](https://developers.openai.com/api/docs/guides/live-conversations)、[WS](https://developers.openai.com/api/docs/guides/voice-websockets?api=live)、[WebRTC](https://developers.openai.com/api/docs/guides/voice-webrtc?api=live)。
- `gpt-live-1.2` 模型能同时听与说、接收 live video。WS 仅音频+控制：`wss://api.openai.com/v1/live/sessions` 无query，Bearer，首 `session.start` 内 model、`audio.format={type:audio/pcm,rate:24000}`、`delegation:{type:client}`、明确 `store:false`；等 `session.started` exact配置。发送 `session.input_audio.append{audio}`，接 `session.output_audio.delta`。图片不是这个 WS 协议的普通事件；视频在 WebRTC 同连接 media track + JSON data channel。WebRTC `POST /v1/live/sessions` 交换 SDP 后等 `session.started`，不再发 WS startup；不默认从 UI 取得相机/屏幕。官方页未给可据以保证的桌面采样 FPS/坐标精度；本机来源/遮蔽/限频、真实帧读回依旧原 Scope。中文实际速度与识别/声音质量未验，不因语言口径保证。
- **不可省略的差距**：`session.input_transcript.delta` / output delta 含 `delta,start_ms,end_ms`，无 item id、无 complete turn 事件；这些时间仅相对本次 session 的近似文本区间，迟到/无事件不证明安静。输出音频 delta 也无时间字段及 done 事件。早期 transcript 只能字幕/极轻本地准备，不能把时间 gap 或最后一块当最终可信指令；需独立本机完整语段与实际可信转写终态（若不足则暂稿/核对，不凭猜测自动执行）。它与 transcription-only API 的 committed item **不是相同协议**。
- `session.delegation.created` 只有 `offset_ms`、`delegation.id`、`target=client` 等元数据，不含用户完整原话/任务文本或许可。创建时 client 模式，不使用 Responses、托管搜索/函数或其他 execution harness。应用自己从当下可信语段与原 task/rev 构造唯一 DSH backend request；按 exact session + delegation id 去重，迟到/同 id 重放/错 target/无完整语义拒，不自动多开 Agent。Live 不自动向 client backend 交付原音或画面，另送图像仍需原指定 receiver Scope。
- 用同 delegation id `session.thinking.append`（静默事实）与 `session.commentary.append`（供语音表达，可改述，不保证逐字）回传确证结果；每 append 限500 tokens。Progress/reply/独立验证各按原Host状态；append ACK、speech barge-in、云模型指令、ack delay、挂断均不取消后端，不能伪装本地Stop成功。应用独立处理同根改口、并发请求与清退，对未核结果只能明确未知；前端丢失时本地 Scope/会话许可仍 fail-closed，不向新 session 重放副作用。正式多独立根仍受原队列与全批预算，并非 Live 提议即自动并发。
- `session.input_audio.mute/unmute` 等对应 `muted/unmuted` 是服务器接受；本机暂时静音先停源并清缓存，保任务，用 fresh capture epoch恢复；关闭操控撤权/停本机并终止流。优雅 `session.close` → `session.closed` 含最终 usage，断连无终态标未知，不自动重连。WebRTC speech standby 保连接和活跃麦 track，以声音VAD而非产品姓名唤醒，可能继续采送/收费，不满足默认本地无外发待命。
- 模型页查看日 $0.05/min active audio、$0.07/min audio+video、$0.02/min standby；后端模型工具另费。给明确绝对duration/bytes/frames/requests，本机单一 Stop 不依赖远端 ACK。部署前核账户 tier、[地区](https://developers.openai.com/api/docs/supported-countries) 与[数据规则](https://developers.openai.com/api/docs/guides/your-data)：API默认不训练（除显式 opt-in），滥用监测日志默认最多30天（可能有合规例外），`store:false` 不是零留存；Live可选持久录音默认关，打开时30天、ZDR资格另核；Realtime同样默认监测日志可能30天。禁止录音下载、fork或重连沿旧音画权限，本机只短期必要缓存；真实服务开启需要本人另明确。

#### Gemini Live 1 与 Gemini Live Duplex 1

[官方能力总表](https://aistudio.google.com/docs/live-api/capabilities)，[经典 Bidi WebSocket schema](https://aistudio.google.com/api-reference/live)，[Live Interactions v1beta](https://aistudio.google.com/docs/live-api/live-interactions)，[Duplex](https://aistudio.google.com/docs/live-api/duplex)。
- `gemini-live-1`（GA）：可被 barge-in 的轮式对话，不等同真正重叠全双工；经典 `/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent` 及新 Live Interactions 均支持。经典首 setup→setupComplete；native response 仅 AUDIO，若需展示文字开启 transcription，而非配置 TEXT-only。输入 `realtimeInput.audio` 16k PCM，`video` JPEG，官方1FPS路径（不代表操作回读速度）；默认自动 VAD 时 `audioStreamEnd` 只是暂停/flush，人工 VAD 的 `activityStart/End` 要求禁用 auto VAD。模型 `turnComplete`、生成终态与用户语段独立，跨流顺序无保证。经典 `inputTranscription` 和 `interimInputTranscription` 不保证与其他 server message 排序；当前公开转写字段 text/languageCode/可选 start/end offset，不把未写入该 schema 的 `finished` 当正式安全依据。无工具/Google Search，不发未授权图；默认经典会话仅音15min、音+视频2min，扩容/续连另立授权。官方列简体/繁体中文，实际精度未核。
- Live Interactions（`store:false` 必须，v1beta SDK协议易变）服务器 WS `wss://generativelanguage.googleapis.com/v1beta/interactions/live`；或 WebRTC 交换媒体与 events channel。WS 输入 `input.audio.append` 16k PCM、`input.video.append` 1FPS JPEG，输出 `output.audio.append` 24k。新协议可以按 `output.transcript.start/delta/stop` 的 transcript_id、明确 source=user/model、non-interim 片段重建一个语段候选；不能把模型输出或 transcript.stop 即等授权，仍需本机输入完整/current/语义核。Live1 可依 `output.interrupted` 清播放；有后台推理时 `interaction.status_update=idle` 才是整个模型活动状态（不是Host task终态）。WebSocket可人工VAD，WebRTC 不支持该手动模式。
- `gemini-live-duplex-1` **仅** Live Interactions v1beta，原生连续重叠16k音频/1FPS视觉、24k输出；后台推理非阻断交互，刻意无 `output.interrupted`，WebSocket缓冲应短；无中途离散文本turn/静态文件、无手动VAD。官方明确它英语优化、其他语言质量会变；明确不用于 always-on 应用，须告知和取得合法音画同意。不能复用经典Bidi setup或暗开常驻背景录音；KouWen保持本地待命，已授权活跃才打开外部实时前端。完整关闭 `interaction.complete/cancel` 与 `interaction.completed/canceled` 状态另验，断开并不证明后端工作撤销；不自动重连，不重发被撤数据。本地停止先于远端网络。公开示例自带工具时应移除。
- [Google API条款](https://aistudio.google.com/docs/terms)（2026-03-23生效）及[可用地区](https://aistudio.google.com/docs/available-regions)：不同地区/账户与免费/付费政策不同；一般非付费输入输出可用于优化并由人员审阅，官方提醒勿上传个人/保密信息；付费不用于产品改进、仍可能安全合规记录。不能把免费 API 当私有电脑屏幕服务。新服务供用户明确选择与披露，价格和地区由当时官方/项目账户核，不做任何规避。

## 现成组件：Freefall 固定 MIT 源只取适用接缝

来源 [walidboulanouar/freefall @5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e](https://github.com/walidboulanouar/freefall/tree/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e)，沿 [前一冻结速度研究](https://github.com/weiyu199173/KouWen/blob/20e433bb0f6d5834392232e4fedff9a3c0b51773/docs/experiments/PREP-LOCAL-VOICE-PARTIAL-LATENCY-FREEFALL-CONTRACT-20261225.md)。直接读取以下固定文件；本次不复制代码或依赖。实际适合借鉴接收/发送/最新帧与事件分离，不适合整合 Freefall agent/tool/execution prompt。
- `src/freefall/live/__init__.py` blob994b22116743583c121cadf5c5d7edc1a3db9b0f：提供 gemini/duplex/旧 OpenAI Realtime 等明确不同 backend；有同公司自动 fallback，不照搬。base.py blob56990fc2601d78989ea26427088a0fd7cc4718ff L64–107 统一事件和低成本 PCM resample 接缝；可借 interface 思路，但原 Source clock/连续采样证据不可因 resample 简化而放宽。
- gemini.py blob a4aed2c247d44b61c33a23ca4c5a64b76247995d L76–96,109–205：确实接经典 session 16k、1FPS、输入转写聚合与 interrupted。其 `max_reconnects=1_000_000`、按 `finished` 实现的终态不可作为本项目授权/稳定协议证明；当前官方经典 schema 未列 finished。新 Interactions `interactions.py` blob3dc8aebe3080bc0ffa30eaf45c78d502d13e0ddd L215–295,371–435：真实新协议 events、转写 ID、连续 keepalive、恢复同 interaction；只参考分流、区分 interim 与 stop、受限收发和关闭，不借自动重连/重发/持续静音收费、未核取消。
- openai.py blob230cfd2d0fac6eebb1650b87dbabb9412605e165 L87–112,135–234：现成的是**旧 Realtime conversation**（model query、server_vad/create_response、模型工具和 image item），不是 GPT-Live-1.2 client delegation 或纯 transcription session。不能改模型名假装适配。
- agent.py blob16026187cb867373f8698f40124b097b737fc253 L38,304,342–428,493–566：单音频泵、latest frame 变更限频与新旧事件取消思路优良；queue overflow 当前静默丢帧、idle可重发旧图、prompt允许句中直接工具执行。叩问必须拒不完整序列/旧帧、默认只暂稿、原DSH/真实Scope唯一执行，不能移植这些行为或另建第二Agent。23ms旧路径无STT/非真云服务，不宣称可达到用户机该速度。

## 最窄下一片与可重复验收（无真服务）

只做实际现有 Host/Source 的**一个可撤权、音频-only、注入替身的流式转写接缝**（在额外服务选定后最小实现 provider schema；先推荐原模型驱动语义保留、gpt-live-transcribe 协议明确的 item final），保留当前本地识别作为可选已知路径、不是默认重计算。绝不同时实现多 provider 的第二运行时。未来 Live client-delegation 可以用同一个 bounded source/adapter owner 接 identity/event mapping，但其无可信 turn 的差距须单独处理，不让通用接口伪造 final。

验收至少：
1. 默认/启动撤回竞态、未获新增接收方/音频范围许可时 0连接/0出站；only actual本地唤醒或本人手势后才打开，bare wake→idle→第二次唤醒，同源绝不自动续云 session。音频外发不等图/桌面操控、model proposal 不得获取父授权/Scope/Step票。
2. 原真实 source 用虚构有序PCM、格式/采样率/字节/sequence/epoch 守卫，适配器单收发泵有界队列，慢网络/断点则整段退休不可静悄悄丢帧拼正文；不阻 reader，不持 Host 锁等网络。只测本机软件/固定公开或合成输入，真实服务和中文准确率待授权实机。
3. 实际协议形状的增量→暂字幕，commit ACK + exact item 最后字幕→原完整目标 gate，仅一次入原同根/rev 接纳；反例先到final、夹错item、错role/source、无commit、重复或空final、迟到旧capture、半句、回声/改口：没有副作用/原任务提交或权限；Live client delegation unknown/no verified final只提出待核，而非以 model建议代替用户话。
4. 用户Stop优先原Host任务撤回；暂时静音先停真实源/新epoch恢复，保任务与授权；彻底关闭同步撤权、关闭收发与取消播放，未知远端结果保unknown，不重复提交，不自动重连/重新取屏；原新帧独立核验及唯一任务泡不降。未实现多个独立根并行，所有全批总尝试与预算继续原门。
5. 只收必要固定无内容指标：本机源可用首块→首次可见真partial→已提交端点→可信final→原DSH受理/首有用回执→独立验收/最终泡；可选单窗新帧→动作→核验另计。以单调相对耗时、有限计数/终态枚举报告，不写PCM/转写/截图/URL/Key/个人路径或绝对录音时刻。不把官方格式、网络采样FPS、远端 ACK、文档价或替身绿色，当作实机低延迟/真实操作/真实计费承诺。

当前结论：**速度优先但不乱换底座**。若只愿使用现 DeepSeek Key，只能先做整段云ASR/原DSH/流式TTS，清楚地说不是真正Live；若愿另批音频-only 新 service，先评估真正流式转写，以更完整、可审的 item 终态解决现字幕瓶颈；若主要诉求全双工实时音画，GPT-Live-1.2 的官方 client delegation 是最贴合已有原DSH/权限体系的后续方向，仍需已核完整用户目标与单窗真实可用性。上述均未收/送真实内容、未执行，也不是新服务批准。
