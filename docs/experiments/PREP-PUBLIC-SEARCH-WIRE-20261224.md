# 原 DSH 自主理解的有限模型／官方 Search 出站门

## 负责人最新范围

07:53–07:55 负责人进一步明确，不把「北京天气→上海天气」写成产品语法/触发词/固定答案。不限定天气、查询类别或强制使用工具；每个明确完整自然语言目标由原 DSH 自主处理，可直接回答/规划、也可选择当次已授权且实际接通的只读工具。普通文字建议不得冒称真实执行。工具结果仍需真实独立证据，缺权限或可靠证据如实拒绝/说明。原天气两城市 helper 仅留历史限制/夹具证据，不作为自由会话的路由或生产需求。负责人当前筹备一批最多三完整轮（同原委托相继修订），每轮最多2 Messages、1直接 Search；全批上限6+3**尝试数**，不是金额硬上限。真实外发仍待本人醒后另行明确批准；未开启真机/麦克风/API。

本切片仅新增 desktop/assistant/public_search_wire.py、专项测试及本档案。复用原 Host 授权、SDK 临时配置及官方工具，不创建另一个 Agent、不复制历史视觉执行器/Launcher、不新增生产默认入口。以可信 main e5f3a3a1df6e481a4ed705b7f34cdb9315854a81 为代码基线，远端父为其仅 TASKS/PROJECT-STATUS 文档增量后的 785e722f482fbb23dc7d19b56b4fe820eeba44b5，未改 CORE、验收、视觉、设备权限或旧源码。此为 4.2 / 2.6 工程接缝，非真实模型、自主语义、平台/阶段验收。

## 真实来源与锁版本证据

锁版本 DSH 0.3.0-rc.4（项目锁包实际代码）：

* dsh-llm-deepseek-api-key/src/config.ts:51–59 只有官方 origin + 内置目录会请求 GET /models；index.ts:114–123 非官方 origin 使用锁定目录及本机凭证，不需远端目录预检。SDK 必须仅指向私有 127，模型仍固定 deepseek-flash，**不允许真实 SDK 直接连接官方地址**。实际 wire dsh-llm-deepseek/src/adapter.ts:130–164 固定 POST Messages、redirect:error，自带 SDK 用户/session 标识；后者不经出站门转发。原 desktop.patch.yml 禁 llm-retry、图像 offload、session-log-deepseek、普通文件/命令工具等；adapter 仍存在文件相关 retry 分支，故独立 wire 实际禁止 Files/图像/重发，不仅统计 SDK stream。
* dsh-web/src/index.ts：默认 DeepSeek model route 可优先使用 server-based Messages search，必须显式 searchProvider: deepseek-search-api 选择 direct client Search。不要挂备用 server-side 搜索或其它 provider；后者无法用客户端 Messages 次数代替内部搜索次数。
* dsh-tool-web/src/index.ts：只启 search:true,fetch:false,searchMaxQueries:1,searchMaxResults:3,searchSummaryMaxChars:800，有界 timeout。工具名 web_search，锁源码 search.ts:358–424 由原模型生成一条查询，官方工具路由使用 ctx.web；结果按官方格式为不可信数据与来源链接。不能把工具声明或显示当真实使用。
* dsh-web-deepseek-api/src/index.ts:66,213–227 指定 sendOriginalQuestion:false,count:3,searchRequestsPerSecond:1,searchBilling:'api-key',searchBaseURL:'http://127.0.0.1:<relay>/v1/tools',searchApiKeyEnv:'DEEPSEEK_API_KEY'，其中 SDK 的 DEEPSEEK_API_KEY 必须是本轮本机随机票，不是真实凭证。旧 config baseURL/apiKeyEnv 字段无效。虽该 plugin 注册 Fetch provider，工具不注册、wire 路径拒 Fetch；任何备用路由均拒绝。search.ts:98–111 实际 body 是 {query,count,need_content:false}，默认可附原问句，所以必须显式关闭。transport.ts:116–159 一次 POST、redirect:error、取消信号。Search 默认 Bearer、本模型 x-api-key（dsh-deepseek-auth/src/index.ts:230、model adapter）。SDK 自身 response decoder 不证明 URL 安全、结果时效或完整性，也不可把来自服务的任意错误文本展示给模型，wire 另做有限验证。

官方在线文档仅查合同/资料，未调用官方 API：

* [Anthropic API](https://api-docs.deepseek.com/guides/anthropic_api/) 使用固定 https://api.deepseek.com/anthropic/v1/messages；[Search & Fetch](https://api-docs.deepseek.com/guides/search/) 独立 Search 是 POST https://api.deepseek.com/v1/tools/search Bearer，不是额外模型请求，不配置 ori_question/localization，不允许任意 URL 或 Fetch；date 是 RFC3339 发布时刻或 null，不证明来源新鲜准确，need_content=false 不返回页面正文。
* [官方价格](https://api-docs.deepseek.com/quick_start/pricing/) 查询时 Search 为 $0.75/1000 成功有结果请求；调用失败/空搜索/超时的账户实际账单仍须区别于本地回执，不能把本地 timeout 当远端未收费；模型另按输入、输出 token 与时段计费，1024 输出上限/请求次数不是金额保证。价格可变；启真服务前重新核价。
* [开放平台隐私政策](https://cdn.deepseek.com/policies/zh-CN/deepseek-open-platform-privacy-policy.html) 第六、七章：按最小必要提交当前目标；除另书面约定，客户输入输出可能经加密处理、去标识化后用于开发、训练、评估和改进；不宣称无远端留存/不训练/可撤回已提交数据。用户本人通过本机掩码输入真实 Key，只留真正 relay 父内存；不写 SDK env/argv/命令/持久日志/Git，不传录音、截图、文件、私有记忆或设备标识。本轮未发生真实网络和真实密钥操作，后续还需验证完整启动器的本机短命密钥管理和 cleanup。

## 最小接口与禁止事项

PublicSearchRelay(api_key, context, *, confirmed=False, deadline, fixture=None, max_turns=3, clock=time.monotonic) 是一批唯一 127 监听器；全批 deadline 最长180秒，默认不给真实许可。真实 constructor 只可由另经用户批准的上层私有启动器使用，console/普通 UI 不直接暴露；fixture 仅固定假 key 和明确自有 127 TLS，不能混用真 key。每个可信 Host revision 产生独立 kw-search-<random> 票；context(token) 返回 PublicSearchContext(scope=(task_id,revision,request_id),token,goal,current,query_allowed,search_allowed=False)。本组件不能授予任意目标/第三方信息，Host 需确认实际用户目标可外发；不做天气语义白名单或分类脚本来替代模型，未批准 Search 可直接回答；即使批准也允许零工具。只有 search_allowed=True 时声明唯一官方 web_search，query_allowed(query) 同轮独立权限；当前实际 query 来自首个真实模型 tool_use，不是预设天气脚本。语义层对用户/其他人私密信息、危险请求和越界工具的拒绝仍由真实 Host/授权承担，纯 wire 字符串验证不是通用内容安全分类器。

* 仅本机 POST /v1/messages (x-api-key 本轮票) 与 /v1/tools/search (Bearer 同轮票)。无 GET/models、Files、Fetch、其它路径、query 字串、Origin、代理或 redirect；构建新的官方已知 HTTPS endpoint、默认验证 TLS 及最小 headers，而非把原 SDK 身份、环境或系统配置透明转发。仅当轮 exact 用户原文/同根明确改口文本和固定安全 system，以及实际已批准工具 schema。不传旧 SDK 会话数据；明示模型回答/规划≠执行结果。真实工具可选，首个 SSE 若直接完整文字则终止，无强制第2请求。若真实 SSE 选中唯一官方 web_search，必须恰好一条已获准动态正常 query，且同实际 tool id/args 的 Search 后才准第2模型请求。拒额外工具、未知类型、内部推理、server-side tool、半截或未完成 SSE；缓冲有界完整回执，不冒称逐token流。独立审计纠正：不直接透传原 SSE/未知字段，先验证重构公开文本及工具参数，再仅把已验证公开块、已知终态和锁 SDK 实际使用的4个非负 token 计数重新帧化；跨多个 delta 或文本块拼接的凭证/本机票同样闭锁。未知原字段/metadata 不外泄，不捏造计费统计。第2模型只携原获准目标、真实第一模型公开回复和从实际独立 Search response 验证出的原官方 tool_result（核等值文本、真实工具 id、当前 scope），不以模型自己编造的天气数据或假回执继续。
* Search body exact query,count,need_content；1至3条来源、query ≤512字符/2048 bytes、无 ori_question / localization / 任意字段或全页抓取。校验 HTTP MIME、大小≤512 KiB、响应非空、链接 HTTP(S) 无用户信息/控制字符/明显本地地址及异常数值IP、限长标题/摘要与RFC3339日期，剔除其余数据。保留实际來源，不开启链接/不 DNS 解析，故不能证明 URL 的远端公开性或来源准确/时效。源内容不可信且可能含误导/提示注入，即使已有合法 URL 仍不能冒称事实独立核实；只允许同一官方 Search 工具，不能扩权限。空、异常和无源证据不标已查证，不自动回补。
* 精确 root/revision/request/票绑定，相继最多3轮，最多每轮2 model/1 search。所有请求先为该轮原子保留 attempt，含失败/未知不退额；实际 TLS connect 后、读块、回执、第二步、返回前再核当前和 Search 权限。旧变更、关麦/Stop、期限或其他撤回由 Host 先失效，迟到不采用。阻塞 DNS/connect/socket 与紧靠发送的竞态不保证瞬时物理传输撤销，真正已经发出的网络请求和数据无法撤回，账单/远端执行未知时不重发。此为本进程已知调用接缝/SDK 白名单，不是 OS 级网络沙箱；真实 launcher 必须继续实际阻断 SDK 其它源/命令工具与真实凭证继承，保留直接 Stop。不能靠此模块宣称真实所有外发已隔离。
* receipt(scope) 仅当前同一轮正常完成、真实 Search 非空证据返回 {query,sources:[{url,title?,snippet?,summary?,publishedAt?}],empty:false}，未搜/未知/旧轮 None；Host 最终发布再核对当前任务，不把 relay 记录等同模型语义或真事核实。真正的来源按该 receipt 出示，不能使用模型自行杜撰的 URL。report() 仅固定模型/Search尝试与验证数，不记录文本、密钥或私有回执正文；完整 UI 仍在原 Host/小黑球。

## 定向可复验

    python -B -m unittest desktop.assistant.test_public_search_wire -v

首次本地 TLS 13项中1项第2Messages被误拒（把已通过的非空source tuple当字面True）；只修内部布尔检查，13/13通过。再补独立Search授权撤销和已完成回执重复保护，第一阶段15/15：**实际本机 HTTP→私有自建 TLS** 3次相异公开主题与独立每轮2M+1S共9次固定上游路径；完整任意创作/计划两例零 Search（含已获准可不调用）；错根、改口旧回执在途、错目标/工具/query、假 tool_result、禁 GET/Files/Fetch/任意路径、额外字段、空/不安全源、重复/预算耗尽、重定向/截断/隐藏推理拒绝。额外拒未明授权、真 Key 混 fixture、错误地址、模型回复内私有票/凭证；均为合成内容。独立B审查固定6d3c2f时发现原逐事件凭证检查不能拒绝跨 SSE delta / tool_input / 多文本块拼接的完整 Key 或本机票；实际旧实现3种合成反例均漏，拒签。修复后先16/16，再依负责人要求将未知原 SSE metadata/字段不透传且只保留必要已验证公开块和实际已知usage，最终17/17；实际自有TLS跨片反例均403、原body不返回SDK，未知字段剔除且已知usage保留。早期6d3不作为最终准入。证据 TLS 是自有本机证书和假Key，官方 API DNS/TLS/HTTP、真实模型、用户机、麦、屏、输入均0。

后续由主线真实锁 SDK 原 web_search bridge 与此同一回执接原连续语音/小黑球/修订事务，独立验证线复核真实 wire 形状与来源投影、旧修订不复活，再由负责人获得本人醒后真实API授权。不能凭合成证据宣称正式工具自主理解、真人或阶段通过。回滚仅移除此3新文件，不影响旧原生入口或历史数据；日后实际已发请求不可由Git回滚。
