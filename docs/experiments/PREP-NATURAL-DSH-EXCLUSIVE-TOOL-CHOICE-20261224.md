# PREP：原有限真实 DSH 三择一能力（协议设计与真实源审计，2026-12-24）

## 恢复点及决定

基线 main `d924c157f87a1013aaaf256014d25dcc9b519717`；独立档案分支 `prep/natural-dsh-exclusive-tool-choice-20261224`。用户期望自由说完整目标，原主 DSH 自主判断能力，而不是固定词/天气脚本或第二个 Agent。拟允许同一轮三个互斥结果：直接文字、已有明确许可的官方公开 Search、或只提出需要本人核对的看屏/操作**请求**。后者不授设备、屏、输入、外发或真实电脑权限，不是完成结果。原 3ffa659 首验（单根实际真人待验）与现 d924 前备好的真实有限多根候选均不换、不升级；未来试验另明示批准。当前未实际开启任何真实模式、用户机、麦、Display、API 或设备；不签正式 2.x/4.x 或 P0、无用户中间打扰。

**本次最终仅文档、未实现组合运行时、未改工具 allowlist、未加 CLI/真实配置、未执行组合测试。** 单次云恢复后实际没有原锁 SDK/node_modules 缓存；只尝试小批官方固定 npm tarball 源读取，不恢复安装。第一份 dsh-tools 精确到手，下一 dsh-sdk-client 官方 registry 下载在连接隧道超时，依约立即停，未重试/换端点/继续余项；不能声称本轮重新实测 SDK 组合或已核实际 proposal 第二次 Messages 的完整原 wire。保留具体缺口和下一次唯一闭环，避免在设备前重复纯假模型原型。

## 原有实际代码、为什么不能直接合并两个插件

| 原 main 精确路径 / blob | 已有门和冲突 |
|---|---|
| `packages/xk-agent/agent.ts` 904c62e0a6dd9bd274b7be0af8ec33d519e9a38c、`pet.ts` f8488a2ed27031fd82d49b00397f08a99f25c903 | 96–101 及 private launch 明确互斥；真实 public 模式 nativeTextOnly1024/off、假 scope 模式512/off，publicSearch 与 scopeRequestFixture 不能同开。现 public Search patch 为官方 web/tool/deepseek-api、一个 private root、模型与搜索均 127 原 relay、Node 环境仅本地票；scope 旧假模式单独 loopback、真实 defineTool 官方执行。不能将其两个互相拒绝的 global admission hooks 拼起来或打开通用 Tool。 |
| `public-search-admission.mjs` 0bfb49d610d28eb73b47adf0b732d637ef1e6094、`desktop-scope-request.mjs` 39564121f79ccac09b2bcb08019de83f1b9e7e49 | 两个 llm/stream 白名单分别仅自己工具，分别核其历史和次数；工具前置与真实结果核对不能叠加后分开计数。旧 scope 真实 rc4 exact root/callId/rootCallId/opaque token/definition/args/signal/own toolStep、固定本机 ACK、真实 normalized result、同根 durable receipt/claim/user/step/terminal/final text 已证；原组件的旧假 gate 绝不放宽。 |
| `desktop/assistant/public_search_wire.py` ffc319a4078b052b35b582627f7331a3d1a26846 | 134–178 已严格限定仅 web_search 定义和 exact user+真实Search结果；238–329 完整SSE暂存、原工具名/args/安全重帧专为 web_search 写死；332–340 Search 仅同实际 query；现第二模型调用必须有真实一次Search及确切 rendered sources。不能以固定ACK伪装 sources，也不能把新工具的需求硬塞成 query、拼接第二个工具/第三个 Messages；新候选需要唯一显式联合选择状态及各自分支白名单。 |
| `desktop/assistant/natural_dsh.py` cabac1df8608e0f1341fc7a6c06d90be92169e5e、`dsh.py` 5ac85bc01e612f8e6590d6702fb5cf0d97da1266、`Host` 56856dbaac81c8deefea8384e1fec65f89e5c3b4 | 原自然连续 Host/current/SQLite rev CAS/私管 scope-ticket/worker group 和同根修订。另 real-multi 已加 Host accepted pre-bind 保守计数、旧requestID、独立 cap current/progress/terminal、原子 close、unknown Stop退源（仅新模式），未知组不 spawn/admit。原假 proposal Host marker `dshNaturalScopeRequestFixture` 只受确切 fake src；其 UI 故意拒共存 natural Search/Team/source 或缺events。不能用 fixture marker 冒真实、不能为组合取消旧 gate。 |
| `desktop/qa/native_continuous_dsh.py` ca54bd3a77895989a1c44c8f6b09e3c929411da1 | 原真实一根与明确另选多根独立 CLI/掩码风险确认；再次有限真实能力须同原可信native新明确选择，不能据既有许可或麦克风开推断。已有 _platform=None / PetPreview disabled 及 text-only setup 拒 ScopeAccess、其他模型/设备/执行器。 |

原分模块实际锁 SDK（不是此次）可恢复记录：[官方自主单一需求5场/原Host两场](PREP-DSH-DESKTOP-SCOPE-PROPOSAL-20261224.md)、[连续原语音同根请求](PREP-NATIVE-VOICE-DESKTOP-SCOPE-PROPOSAL-20261224.md)、[原真实有限多根配置候选及mock](PREP-NATIVE-VOICE-LIVE-MULTI-ROOT-20261224.md)、[旧真实锁SDK假TLS多根](PREP-NATIVE-VOICE-NEXT-ROOT-20261224.md)。先前实际 fake-only request 工具 direct1POST、observe/operate2POST，错参数/未知工具各首POST后拒；普通模型文字自述绝非工具结果。现假 scope 单工具原 `desktop-scope-request.test.mjs` 的实际原接收器已确证 tool_use_id 同一，但第二请求 ACK 测试仅用字符串 `includes(REQUEST_ACK)`；**未证明精确 content、role、is_error 与 renderer 全形状**，不可直接移用成真实 relay 完整比较。已有 Search 的实际独立真实本机 TLS raw wire 核对严格通过，不放宽。

## 本次实际官方锁源码读取（无安装或执行）

原 `packages/xk-agent/package-lock.json` 远端 blob `70f0f3ab544ae7f0355858633250fa0a1ca78281`，实际官方 rc4。现一次云恢复仅有原小档目录、/tmp无锁SDK缓存；未 npm ci。使用 lock 中官方 HTTPS registry 的 [dsh-tools 0.3.0-rc.4 tarball](https://registry.npmjs.org/@deepseek-ai/dsh-tools/-/dsh-tools-0.3.0-rc.4.tgz)，实际141148 bytes 与 lock `sha512-EuEe1gULlq9SfKAmFnptEJ/XCBTDZLmMrtNjieQIzexnk/v3LCZTaerfArYh/g69/qoJ0yil8FR9OP7oGY6HLQ==` 精确相同；只解出15个源码/metadata、未导入/执行。下一精确 [dsh-sdk-client rc4](https://registry.npmjs.org/@deepseek-ai/dsh-sdk-client/-/dsh-sdk-client-0.3.0-rc.4.tgz) 完整性应为 `sha512-oW/46fbZEbFu1zypCjonI2CVk+8z6/G3xc2w11mZgfKj3dtZbxdAd2x/Ca1OCrRzRP7zdvCQ2F+S6/HW8MP8aw==`，但实际连接超时，未得到/未 hash；其余计划的 agent-loop/LLM translator 源包亦未取。前次实际锁包记录适用但不补本次缺失。

本次取得的官方 dsh-tools 源据（SHA256）：

- `src/batch.ts` `7b3973c06bf2f5ea96e75340cd04e3c97adc623e9cd3deedfdbb6c8ec57a0cfb` 23–85：默认最多10个并发安全工具，按模型工具列表计划，参数用 JSON.parse（重复键可能失去原形，空为{}），并行 pool/独占屏障逐个 prepare/dispatch。不能假设 SDK 天生一轮只能执行一个工具，必须**在完整首 SSE 放行以前拒绝双/混合工具**，Node 再在任意 await 之前只预留一槽。237–272 BatchSettlement 保存真实 raw callId/name/arguments、tool/result message（同callId、content、isError），以及更多上下文/结果；skip 仍可能记录合成 error result，这绝非成功执行。最终只收 exact 正常 root/durable result。
- `src/contracts.ts` `01e6def392a223b1f14ed7930621812139ddba290a435fbb78a0bf14659eb86a` 304–327：实际 parsed args lossless/deep-frozen，call identity/rootCallId、registry resolved definition、opaque token、local host；允许使用原 fake 小组件的 exact root+definition+token 保留方式。
- `src/events.ts` `800b7f25f4e843613cedf55cb53b4cbc55bf70b5ded8ea44117bedb20c3fbb59` 8–49：pre-execute waterfall、cancel/deny/ask；async 可能等待但 registry 复核信号，result 只读观察，不是授权。
- `src/pipeline.ts` `e17b27f23cbbd6e11ab9bb1b7e86005430e52be1db988193deb33badddc3c070` 37–45 可在 pre-execute 之前拒绝；305–329 gate/guard/cancel；535–552 **冻结执行对象后的 result observer 异常被捕获/记录、不是中止或授权渠道**。因此只在 result hook throw 不足，须同步 sticky denied/settled state 和原后续 stream/terminal gate 双核，未知/错误绝不成功；不能只数 pre-execute 过去几个就当工具完成。
- `src/schema.ts` `56e0c1a444d0dbddc954ca95fee79a22fb3e6cbe9208ecb9b72329cfdf924063` 450–458 显式是**implicit open** root parameter JSON schema（type/properties/required，没有默认 additionalProperties:false），559起 defineTool 编译 schema、绑定真实工具执行/输出 render。因此新 proposal 仅接受严格 raw JSON `{"need":"observe"|"operate"}`、重复/未知字段/数组/类型/附加上下文全部拒，不能仅靠 defineTool 默认 schema；relay 重建的 provider 固定schema可封根，但 SDK 原发送形状需下次真实锁包接收器实证，不猜 serializer 的 exact wire。

这些是直接核验源码语义，证明存在可复用的官方注册/执行/事件，但不是两个工具组合的实际 SDK wire 或真正模型自主选择能力证明。原 runtime 已分别验两个工具，本次真实组合尚未验。

## 最小独立真实候选合同（尚未写代码）

仅当上述缺口在完整真实锁 SDK 自有127接收器场景被实证后，才允许新独立 native 显式入口和构造参数。第一组合真批建议先单根至多3个完整有效已接受轮（含改口/已接受后撤回），适配新 guard 保守计数，不自行合并旧真实多根批准；若要跨根，另行本人确认并复用已经验证的 successor+预算门，不增加范围。原旧两个入口逐字保持。**一个原 task/Host/声源/DSH/原模型、同 exact root/rev/request/turn**；模型原样理解完整当前文字，自主三择一，不强制业务模板或 capability 分类服务，不增加实际工具调用。新增需求只表达待核对而非授权。

| 首模型流实际选择 | 本轮最多 | 第二 M 的唯一合格前提和回执 |
|---|---|---|
| direct（无 tool） | 1M/0S | 无第二；纯文字真实终态，无工具事实，自述不能生成需求 |
| web_search（仅已有独立许可时） | 2M/1S | 原实际一次官方 Search、同query/tool id、独立真实归一化来源渲染、原真实完整 root terminal；保留旧来源/未核实政策 |
| request_desktop_scope（仅明确允许模型提出需求） | 2M/0S | SDK 原实际唯一 local tool exact need、固定“未授权、未读屏、未执行、等待本人核对” ACK 的真实 normalized settled result；Python 确实放行本轮唯一 proposal 首模型 tool block、精确同callId及ACK和首上下文；第二终态只能 actual complete text、无更多工具。 |

全批 **仍3完整已接受用户轮、至多6M/3S attempts、每M1024/off、2M1S硬上限，不新增模型/搜索调用预算，不自动重试、不退款**。发送尝试统一原原子 reserve；已发送未知计消费（即使对方未回）。首流克隆整个 bounded SSE 并查实际全部 blocks，最多一个实际 tool_use；若多工具（两个不同、两个相同、重复callId、未知tool、错schema、额外设备/图/URL/坐标/权限参数、回放等）**首轮只消费实际1M，0S/0 local proposal executor/0第二M**；不选择合法子集、不以一个拒绝促使工具重试。第二M工具结果之后只允许正常完成文字，若仍要 tool，已发生的第二M记attempt但0额外请求、0授权。对共需两工具的自然复杂目标如实说明此轮有限能力，不自动再发。规定 first SDK 声明精确允许集合（零或公开Search与proposal），实际选择与声明匹配；第二的原SDK工具声明/空声明仅接受真实已核协议形状，不能通配。

**沿原 SDK 一道共享门**：新组合 patch 只使用一个共享根 session/stream/tool-slot state，而非叠两个旧 global gate。既保已准 Search 原官方插件（不启 fetch）又用原 defineTool 固定需求定义、无设备、Host callback、数据读取、输出多态；同步预留一次工具在任何 await 前，精确 kind/identity/root/token/definition/args/abort/current，拒另一次；工具 result 检查实际同一 reservation、正常完整结果、没有 additionalContexts、真 normalized success 后才允许第二 stream。任何错误/unknown/observer异常使 explicit sticky denied，终态核对真实 SDK 同 root single input receipt/claim/user一致、seq单增、单completed turn/end，exact真实 tool call/result、最后公开文本一致；旧/迟到/前终态错误/终态后活动不显示新请求。旧单工具 gates 保持原严格语义。

**同一 Python 真实 relay 的独立双校验**：另明确默认 false proposal opt-in，原模型 endpoint/Key/TLS/Search endpoint 和进程内 private token不换，不直接连接新域/Files/Models/Fetch、不把 SDK 任意 tool 定义/系统/原始音/设备数据发上游。按允许的 exact tool set 重建固定公开描述和窄 enum；`_wire_tool/_message/_safe_sse/_model_body` 引入唯一 selected kind 状态；可选Search仍按原 query_allowed 和真实receipt，不借提需求分支放宽。proposal 保留原已验首模型 call 的确切 ID/need/normalized blocks，第二原SDK请求必须与该实际记录和**确切** canonical ACK、is_error=false、原 user/assistant/工具 result shape 全相等（非 contains）；完整原SDK wire 未证不得写一个猜测的 allowlist。Python transient 记录二次公开最终文字一致的 witness，不额外向第三方发信息；gateway 私管可核 exact tool id/need/final text 的确定一致性（只在内部比对或同规范化摘要，不进UI，不额外持久化/外发）。只有 wire actual selected proposal 且 Node实际 tool execution/settlement + same-root valid terminal + 原 Host admission/selection/profile/project/current一致，才产生 `requested_not_authorized` metadata；缺任一、need错配、仅ACK/纯文字自述均拒明确 proposal。wire已选proposal但SDK缺真实结果或终态，不能降级为文字成功。新的错误响应或超时照旧不重试，保存无正文计数/未知。

**原 Host/任务/显示与真人许可**：显式新 real proposal source，只在原 native text-only + exact voice owner + platform None + no ScopeAccess/preview/其他能力；既有真实多根新保护（cap current、accepted budget、close/unknown Stop及旧组未知）作为新模式同等硬门，不能用旧普通 one-root 的较窄实现来回退安全。整次用户新许可注明模型可以发起公开Search或需求，第二M可能另外发送本轮模型选择的两个 enum之一和固定否权ACK，远端可处理/留存按政策训练评估；这不上传原音/文件/屏、不是操作授权。真实 Key仍只本人掩码本机输入，Node只见原临时票，麦仍默认关闭、本人开启；一次90s声源/150s批；没有重复确认式操作或新设备许可。原本地Stop confirmed与关麦/撤整次权限区分，旧票/请求迟到和scope变化先veto，unknown Stop若不能确证本地共享状态不续；组退仅证明本机 owned worker，不意味远端已消除。原真假首验全部保留。

只在原 current-task accepted terminal 发布原 `dshScopeRequest {taskId,revision,turn,need,status:'requested_not_authorized'}`（exact同原 `dshTextTurn` events），显式**新真候选 source**，不能挤伪旧 fake marker 或在旧 fake projector 放宽 `dshNaturalTurn` 与 scope 并存。新的真实自然结果类型与原假source/普通text/Search/Team分开严格互斥，新增固定“请求核对，尚未授权”而非已完成操作的同轨简报，详情只展示同当前 exact 文本及该需求。旧固定气泡 X 仍仅dismiss、三槽不自动挤、旧历史不继承批准、不复活真实旧 proposal，若后端缺父grant/Scope平台始终无 Attempt、无 prepare/start、无实际风险许可/高亮/设备。新 proposal 仅待核对，不能直接从 UI 请求操作成功；原父风险事实及实际设备待另验。

## 下一次唯一必要实际受控验收

不要直接进入真人：恢复用户已授权的公开、精确锁 SDK（不安装新业务模型/工具），真实软件执行但外部仅同自有127 TLS 替身、虚构Key，scope工具本机无设备。先实测真实 rc4 的 SDK→relay：两 allowed definitions 及实际 raw schema，首/第二 messages完整形状（尤其真实同callId与ACK role/content/is_error/是否工具声明）、实际 durable root events、实际工具 result。尽量同一新组合模式下三完整目标（direct 1M0S/Search 2M1S/proposal 2M0S = 5M1S，模型替身依据预定不同测试场景选工具，不是产品业务分类），分别保持同根修订/正确旧票失效及每轮请求数。纯 wire+Node gate 必须覆盖双/混合/重复/假/未知tool，wrong/partial/重号seq/终态后事件，伪ACK/错id/need/role/error/多context/第二工具，前端source/turn错配，独立撤回、当次Stop/改口迟到、四轮预算、未知组；保留旧真实/fixture所有回归不放宽。之后原 Host exact natural owner，同一个任务列表、≤3固定/临时简报，0平台/0Attempt/0capture/0input/0真实外发；完整真实 SDK 测试和 mock/合成source/GUI分别报告。只有这些通过且主控审核，未来由本人明示批准具体同样有限官方服务/新增需求选择范围后，才可以准备真实启动。此处仅设计与公开源证据；没有修改原程序、没有新 fake 合并路径，更没有任何实际用户测试。
