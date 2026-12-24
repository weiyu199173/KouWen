# 官方 Desktop 0.4-alpha1 实物语音识别 Provider 接缝：不再重复输入 Key（只读准备）

用户已在独立的官方 Desktop profile 自己配置 API Key，叩问不读取、复制、传输或显示该 Key，不访问其真实档案。上一轮原叩问真人普通云 ASR 已通过；正式改为官方 Desktop 单一 DSH Host + 已有语音 Provider，而不是增加第二个 DSH SDK 进程或重复请求用户 Key。这里仅静态检查此前实际从官方更新渠道下载并 SHA-512 验证的 **0.4.0-alpha.1 Linux ApplicationImage 内 app.asar**（实际 build 30555dc7f7cc1e0e88573621ef7839e155cd7deb，dirty=false；公开 tag e018ed8 不同，实物 build 公开 commit API422/raw404）。文件路径以下均以该实际包内 `dsh/node_modules/@deepseek-ai/` 为根。没有执行 provider、读取用户 profile/Key、启麦、真实模型或网络请求。本档是实际发布代码证据，非正式插件已跑通或用户已同意原音外发。

## 可直接复用的官方实际入口

以下五个包的 package.json 实际 version 均 `0.4.0-alpha.1`，MIT（原包依赖许可保留），没有复制第三方实现：
- `dsh-experimental-voice-input-bundle/cordis.patch.yml` SHA256 a657462c130e156edd2ba9d8eefa96c24f75b7fddcf0a989449d8912dbac4e63。官方可选“语音输入”Bundle 默认禁用，启用才挂原 speech 服务、DeepSeek云、SenseVoice本地、speech Remote和原UI。默认 auto 按 [deepseek-asr,sensevoice-local]，所以正式只在明确批准外发时选 exact deepseek-asr，不凭 auto/缺失 fallback 发原音；保持已存在真实官方模型路由与用户设置，不自动开启 bundle 或修改其选择。仅调用语音 capability 不让模型得到麦克风权限。
- `dsh-experimental-speech-to-text/lib/index.js` SHA256 dd096dc7d1fd34e9a8fc6de311a696643f12178d660b48889157793fd18338b9。L135–143 `snapshot()` 返回实际 roster+preparation+selection（ready是能力就绪，不是模型已调用或认证经过真实验证）。L228–236 `resolve` 固定注册 Provider 对象与 audio/language，L244–263 `transcribe` 要求该注册仍当前，合并 caller signal + registration lifetime，调用前后查 abort。L83–89 注销先拒新再取消并等待已收工作。没有转写失败自动 fallback。原服务不检查叩问的本机 consent/源身份/费用，有这些前置门仍须单独保留。
- `dsh-experimental-speech-to-text/lib/types/wave.js` SHA256 0739247eba6931eed46bfd036ef5ed8f44e2ae178fbae56a051f91a49ead14bf。L8–22 actual `validateWave` 要标准 44-byte RIFF WAV header、PCM16 little-endian mono 16000Hz、32000 byte/sec、exact data length、至少一采样；时长=(fileBytes−44)/32000，超限拒。应继续原本机真实完整源/epoch/ordinal/VAD/Stop，从同一有界未退役语段形成 immutable WAV；只读本地诊断、待命前音、过期缓存或未知来源不得变成可传音。
- 同原 Host 受信 Cordis 插件的最小调用形态（公开 API 实际已核，**不代表现在允许执行下段**）：
  ```js
  // 已有本机当前源授权和目的地/计费方式绑定、实际段封口、原子预算、当前 owner 之后：
  const spec = ctx.speechToText.resolve({
    providerId: 'deepseek-asr', audio: canonicalApprovedWavBuffer, language: 'auto',
  })
  const result = await ctx.speechToText.transcribe(spec, callerAbortSignal)
  ```
  仅在真实 final receipt 当前、合法非空、同 source/task/revision 后，交已经验证的同一 Desktop Host `ctx.sessionController` 原 task/session/request。临时稿只用于本机字幕，不执行；禁止旧 receipt 复活、盲重试或复制为另一 DSH session。正式长期任务开始后的 Stop 与关麦仍分别遵守原用户交互合同。
- `dsh-experimental-api-speech-to-text/lib/index.js` SHA256 3c50a96b2719e9e06b32b696f3eb4847ba51b5b6654b9fcea04f498d9813858b L137–153/L196–217 是已有浏览器 `speech` Remote 的认证/完整 WAV 入口（base64、默认4MiB/120s，规范base64重编码核验）；它返回文本但不创建Session事件。原 Host 插件直接调用已有 service 不需再创建通用网页 upload、外部 owner Cookie 或 base64 路由；绝不让球借已有官UI owner credential获得所有操作权限。实际原语音 UI 点击麦→再点击结束→插入草稿，非 continuous wake/自然封口/自动提交，不能替代原小球的已验证交互。Remote/Provider 均不提供 native streaming，本期继续普通段式云端；Live 另行授权验收。

## 官方 DeepSeek ASR 真正请求与预算边界

`dsh-speech-to-text-deepseek/lib/index.js` SHA256 fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977：
- L19–44 先严格验 WAV，再构造唯一 multipart `file`（recording.wav，audio/wav），不附语言或模型字段；L109–114默认timeout30000ms/单8MiB/120s/响应64KiB。L159–216 唯一 `fetch POST`，redirect:error、caller signal+timeout+可能的credential revoked，bounded response，**无重试/幂等键**。L241–259 status + result 管理；L348–379 成功返回 `{text,audioSeconds,inferenceSeconds}`（audioSeconds=服务器duration_ms/1000，缺则本地实际 duration）。实际没有返回 provider request_id/真实账单/网络尝试数；inferenceSeconds 为本地 provider 从开始到结束（含鉴权/等待）时间，不是纯模型推理耗时。服务器 duration 未作为本机安全证明。失败固定枚举有 invalid-audio/quota-exceeded/timeout/rate-limited/service-unavailable/service-error/api-key-invalid/sign-in-required 等。底层日志会包含限长服务错误消息，因此叩问UI/聊天/诊断不得传原exception、服务原文、音频、凭据或路径，只返回固定安全枚举与当前任务时间计数。不要把底层可能的日志内容叫作可验证外发，不扩日志。
- 本机每个已授权送识别的快照必须分别进行原真实预算原子 reservation + 绝对批期限；以本地 WAV 采样数算每请求时长/收费上界（计量单位晚些以真实官方定价再次核），而非远端自报 duration。记 admitted attempt（只保证本机调用一次，不冒称远端已计费），只有合法 actual response 可记 validated/returned；撤回/超时/未知请求不得退款盲重试。若后续确需累积前缀暂稿，每次都是独立完整 WAV 请求，复用单原句 prefix/final immutable proof 与共享上限；没有原生 streaming，禁止额外并发+重复语义提交。已知收尾后只在同原任务期限保合法DSH等待，未知清退/主动撤权否决。现能力的单请求120s远大于先前已批准试验19.98s，不自动扩大授权。

## 不读 Key 的真实官方鉴权接缝及不可忽略的竞态

`dsh-deepseek-auth/lib/index.js` SHA256 73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669。
- 原官方 `dsh-llm-deepseek-api-key/lib/index.js` SHA256 3b757bc8fa677ec489f10e73da7838e37acf048792b86323dd91275a3ad38be9 L56–63 在同Host运行时登记 `ctx.deepseekAuth.connect('api-key', route, ...)`，设置来自同实际 Models 页面。L69–81 真正模型消费方已经用唯一accepts=["api-key"]、billing="api-key"、destination绝对URL、同一请求代际 connection 来收窄原鉴权；叩问不需要复制/二次输入其Key。
- Auth L85–96 提供 `routeKind('deepseek-official') === 'api-key'`（真实provider已登记才成立）及 `candidates(request)`。L125–152 区分 destination.path（拼当前部署origin）与 destination.url（只在绝对目标同凭据所属origin、不内嵌用户名/密码时返回）。L168–191 API key候选返回 kind、endpoint、reference、configured()、resolve(signal)；**叩问仅允许固定 kind/endpoint/configured boolean 的受信本机预检**，不调用 candidate.resolve()/authorize()、不读 headers/token/Key/reference 或用户文件、不输出未知错误原文。实际 `dsh-credentials/lib/index.js` SHA256 6155be56e9d428fa707d2dbc4a51d90d5ea5c9ce5ae4b9157a3778b454ae3da0 L161–165 API候选 `configured()` 只采用原credentials.describe(ref).configured，缺官方store时以原启动环境存在性；存在不是有效、未被复用或真正授权。不要让模型拿候选对象。
- 只读预检（不实际解析任何 secret；真实用户 profile 仅按主控另确认的临时/正式插件启动调用）建议使用 `candidates({consumer:'speech-to-text-deepseek', accepts:['api-key'], billing:'api-key', destination:{url:'https://api.deepseek.com/v1/tools/asr'}})`，要求恰一 resolved candidate、kind exact、endpoint exact、configured true，当前自有 consent/source 未过期；未知/不匹配拒。必要时报告“当前官方Key已配置/未配置”而非值、引用或私有路由详情。原官 API provider 也会读配置的自定义部署，因此不是所有候选都会匹配官方 URL。
- 现实际官方 ASR L306–345 **固定 account-first，再api-key，且 destination 是 path**。L348–360 每次完整识别重新调用 candidates 并实际 resolve 凭据，非使用本地预检已经选中的对象。**不能把预检+后核称为真实网络原子授权；在预检和实际authorize间配置、账户、Credential世代可以变更，结果已经发送再拒绝不能追回**。账号 configured 的实现实际调用官方 `deepseekAccount.resolveRequestCredential(endpoint)` 后仅返回存在性；`dsh-deepseek-account/lib/index.js` SHA256 23f282775261fc30c27c6283245f57a03db6bd2c0916ddc6dda2828e4c689742 L1382–1428 原服务内部在当前允许origin内检查真实 grant/token，未把token交 configured 调用方；账号撤回另有 revoked。由于目前用户明确自己配置的是 API Key，不需要读取其真实账号候选内容或探测账号，也不应擅用账号计费。
- **最窄正式收窄方式：不另设计第二ASR。** 优先通过官方既有 speech Provider 增加/采用受信配置参数（当前包没有这些额外字段）：固定 `billing:'api-key'`（旧默认自动 account-first 仍保留用于原官方UI）、唯一 `accepts:['api-key']`、`destination:{url:'https://api.deepseek.com/v1/tools/asr'}`（immutable exact approved endpoint）。像原模型 provider 一样让本次实际 authorize 在官方 provider 内固定这一生成的 route+URL，再在真正 fetch 前复核同本机 deadline/veto；其原 WAV、multipart、HTTP、响应、timeout、取消和错误逻辑均复用、不另读Key、不暴露headers。实际已送未知仍记录，不能重投。叩问的实际 config/credential change latch / official service unload 监听及原 source fence在真正发送链上独立验证，尤其API-key授权没有account revocation signal，不能只靠账号撤回。这是建议合同，未改原包/生产。若现官 Provider不能明确固定此项，就不能在“只同意官方API+Key”权限下真实发送；需用户另选择明确真实收件/计费范围及独审，不可静默扩大。另正式用户同一Host的普通文字任务首先闭环，之后再接此语音能力。

## 最短下一步

1. 主控先证实际官方 Desktop 同一真实任务，不为语音增加新的 runtime。官方语音 Bundle后续由本人明确启用（不自动下载本地重模型、无账号换道）。
2. 在独立虚构 profile/原官版本精确实际 provider 的已有本机软件替身，用公开固定测试 WAV 证一次批准源→官方固定Key-mode/official endpoint policy→唯一原 Provider→完整只读字幕→同真实SessionId/requestId。原授权的 scope source/epoch/current/撤回/预算保；拒错误origin、未连接route、未配置/异常候选、配置竞态、旧源/旧任务、损坏WAV、超时晚回、多次试图提交、origin未证明和 unknown。
3. 再逐次本人明确授权实际云 ASR 范围、原音收件、费用、时长/次数与保留风险；仍由用户亲自启麦。正式用户已配置Key无须重新输入、无复制；没有本轮真实外发、没有启动本机设备、没有读取任何真实档案。

