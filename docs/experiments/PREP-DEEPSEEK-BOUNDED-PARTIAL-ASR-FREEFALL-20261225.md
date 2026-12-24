# 单 DeepSeek Key 的有界累计暂稿方案（Freefall 实际源码对照）

2026-12-25 独立只读依据；补 [三种外部感知路线](PREP-CLOUD-REALTIME-PERCEPTION-CHOICE-20261225.md)。用户优先外部模型/速度，并询问能否只用 DeepSeek；没有批准新增原音频上传、真实调用/费用、其他 provider 或真实屏幕。本文仅核官方文档和精确 Freefall 公共代码，不改生产、不开窗口/设备/真实API、不运行 Freefall、不宣称实测网络延迟。原 DSH 模型主控、原权限、旧真人候选与现有 Messages/Search 限额不变。

## 真实 Freefall 实现究竟是哪一条路径

固定 [Freefall 5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e](https://github.com/walidboulanouar/freefall/tree/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e)，MIT；无复制代码/依赖。读取：
- [audio/stt.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/stt.py) blob9ff206863345f8054c170e605d6f5abad7b2a47b L109–120,355–392,442–443：`DeepSeekTranscription` 每次把完整16位mono PCM封装WAV，Bearer multipart `file` POST `/v1/tools/asr`，单HTTP timeout30s，先核120秒上限，成功取响应text，HTTP失败抛错。没有流式transcript token、分片附加、会话增量或 remote commit；每份音频都是独立整文件。当前代码只核时间并取text，未把完整 `request_id,duration_ms` 与本地采集身份绑定，更不能视为本项目权限。Key、原文和错误响应不输出/持久化。
- [audio/voice.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/voice.py) L75–107,127–205,217–244：`VoicePipeline` 每默认1s从VAD**整个已累积 utterance**复制时点，只允许一个未完成的partial task，前一个完成才能再取下一快照；每次调用同 `stt.transcribe`，不是只上传新1秒/ASR delta。网络慢自然降低频率但不保证总预算。它在partial至少4空格分词、addressed与intent_complete判断达到阈值时可提前启动brain，最终独立完整转写或early；不复制提前执行、额外分类请求、文本事件保存/日志等行为。
- 更重要的入口差别：[cli.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/cli.py) blobe371fda8c35517479078a86f9252f2ea0b398048 L1145–1192，`_voice_start` 确实构造 VoicePipeline，配置 `partial_every_s`，且会把首个partial intent交给brain。对该冻结默认分支检索 VoicePipeline 的生产调用只有 CLI（另有定义/导出/测试），不是把它自动等同于桌面服务器路径。 [config.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/config.py) blob f6d209f6bb940e29090727ce9320dbb49a26933e L255–264 默认partial 1s、stt_early auto；cli L1735–1736 有 DeepSeek 同公司STT选择逻辑。原 Freefall Live 模式是另协议，不将 DeepSeek 普通 Key 当作原生 Live。
- [server/session.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/server/session.py) L613–685：桌面普通 push-to-talk 的原服务确实只在释放后整段转写（或取已启用的early），空/噪声不提交，成功后启动brain。早期快照在 [audio/early.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/early.py) L26–65,85–99,122–197：默认 auto 只对本机STT启用，显式on才对云。约250ms真实安静启动一次整个已录快照，30ms窗口；后续声音超过较严格尾部环境阈值即作废，尾部不完整窗口也要判静音。结束时若仅安静才复用early；听见新语音或失败则完整重转写。原源码明确可能多次收费。本项目首切不依此省略原完整源final，除非后续独立证据可证明省略的音频确实全为允许的静默尾、没有新语音/断点，且另授权重复上传。即便 Freefall 离屏官方22/23ms无模型路径也不代表该云STT。

## 成本与时序：不是把一句话切成互不重叠的小文件

[DeepSeek官方 ASR](https://api-docs.deepseek.com/guides/asr/) 查看日：只能整文件，每次至多120s/8MiB，计费按每次音频时长向上取秒。普通话/粤语可自动识别、支持 mono PCM16 WAV（44.1/48/16/24k 等）。文档列每小时音频标价及限期折扣，实际账户价要另核。同一10秒发言若能在第1..9秒各上传累计前缀、结束再上传10秒，就是10请求、累计55秒音频（5.5倍），非10秒计费；含预滚/静默尾或最后一个重复快照可能更高。这是数学示例而非实测；HTTP取消不证明未送达或不计费，超时/不明结果保守消耗，不退款、不重发。把独立1秒片段拼成完整句也不可靠，中文跨片语义和词边界易错；不能宣称原生在线流式 (true streaming)。

## 唯一建议：原同源、单 Key、先做有界累计字幕和一次完整终稿

- 默认本地待命（轻量已有KWS/备用手势、轻量有界PCM/VAD），未明确新增音频外发同意为0上传。真正开本次授权后的同一可信 source/epoch/utterance 才产生快照。原Host是唯一语义/接收/DSH task owner；不用额外decider、planner、另Agent或固定词脚本。PCM16 WAV在内存封装、验证单声道/实际采样率/连续seq/完整字节/前后范围及最长时限；保持采样/Owner门，不为云ASR放宽跨模态严格PointTurn。
- 推荐首测仅 **每完整语段最多1个前缀暂稿 + 1个完整final**（待真实体验后才另选是否允许第二暂稿）。达到最小持续时长才取前缀快照，单pending、固定全批ASR尝试上限 + 累计上传秒数（每次整段计，包括 prefix/final/unknown，保留末次final额度，具体数字先由本人批准；原三完整语段最多6次ASR只是此首测配置的数学上限，非新增现有API许可）。到真实本地边界时立即退休旧preview；慢preview不得阻reader/误判收音完成、不得以取消等同远端已停。若无法确认出站清退或还剩足够额度，停止而非同时盲开更多请求；新同意外不得自动重试/续会话。上传前再核 exact owner/current 和仍剩预算。
- prefix 成功可显示同一真实本地字幕泡，作为尚未定稿的**完整快照替换**，不是delta拼接，不触发DSH/执行、任何权限或固定记忆。原Host已证当前完整语段后，用原同一 exact source/seal/source seq 全PCM发一次final；HTTP严格固定官方endpoint/TLS、请求体和响应类型、长度与形状；仅将本次成功响应的 `request_id,text,duration_ms` 的必要内存receipt与本地 request ticket、采集epoch、当前utterance绑定（服务ID不赋权；不公开原值）。请求异常、旧/错ticket/相邻源/未知响应拒；只有可信当前完整final才交原既有模型语义门，继续原同root改口/取消及3轮限制。开图像/真实操控另批。用户关闭、撤权或传输未知，立即本地退休、清内存队列（不冒远端成功清退）。
- 原本地Endpoint 0.9s等待仍独立，选择短期preview是为可见首反馈而不是跳过真实结束判定。需要更快结束时，可在完整测试中另外评估更早、经过可靠静默证明的快照转写；当前先保全真实完整话尾、避免半句执行。不借 Freefall 的1s无限累计轮询和提前执行；当需真正增量，返回三路线中真正流式ASR，而非无限重复付费模拟。

## 首个无需真实服务的实际软件合同

沿同一个已有捕获/current/Host假通信替身：原完整虚构有序PCM → 1累计prefix/仅暂字幕 → 原本机完成端点→1完整WAV→当前exact typed final→原Host语义门；每次实际HTTP请求先用严格本机假接收，记录精确attempt、上传字节与向上取秒，假响应明确不同请求ID/持续时间/文字售后，不印原文。无服务选择/许可、重放前缀、迟到、fake completion、未知HTTP成功、错类型、错capture epoch、慢请求、断点/尾音、新声修订、暂时静音、关闭/Stop、额度耗尽为负例：不得办理动作、重复语义提交、外移真实数据或释放未知冒已确认；第四完整轮仍原拒。当真正签署本次音频范围/费用后，先短音频-only真测首次实际partial、完整final、原Host实际受理/回执同一泡，固定相对时长和计数（不可见正文/Key等），再决定是否引入原生实时云前端。以上尚无这些独立运行结果。

## 本人随后决定（2026-12-25）

明确选择产品双模式：**普通模式以单 DeepSeek Key 为优先，Live 为明确可切换增强（具体 Live 模型与新增服务尚未选定）。** 二者共用原唯一 DSH/Host、人格/记忆、真实任务ID与权限/Stop/回读边界，不开第二执行 Agent。默认普通模式也可用有界累计ASR暂稿改善用户可见体验，但不得将其称作真正音频增量或原生实时音画。产品方向同意不是新增真实API、音频/屏幕外发、费用或设备许可；当前工程只做受控软件接缝和合成接收端，具体范围待本人明确同意。原本地轻量待命保留，普通与Live切换不继承已关闭旧source/readback/权限，不重复发送未确认工作。
