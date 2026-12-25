# 正式官 Desktop 语音改口：actual alpha.1 接口与同会话有限两修订合同（独立工程准备）

## 真实断点（2026-12-25 09:30）
主控报告本人已在 [Preview.7 76853d57](https://github.com/weiyu199173/KouWen/tree/76853d576ac4f821e927be5d6bf2e0e05c236dfe) 得到一次原音→原官 ASR→同官任务真实回复，09:31本人确认与DSH接通，但09:30本人实试中途改口没有切换。旧测试档本来就是一次完整话、1ASR、1文字任务，不以此冒成连续/改口成功，也不能从这条反馈推断是句中哪个物理时点（未读取语音或原话）。原单句冻结仍可回退；新范围须本人另明确许可，不能把本轮一次授权延伸成连续录音/新收费服务。优先打通真实官底座后转屏幕与记忆人格，不重建Agent、SDK runtime或工作台。

实际旧源码有五处一次限制：desktop/assistant/official_desktop_link.py 的 used/_speech_used/_voice_receipt/_voice_task_ticket、revision==1、ask finally整个reset（reset_task亦reset）；official_desktop_speech.py 的单shot receipt；ordinary_audio_consent.py 的single source/grant与单句明示native许可；continuous_voice.py 现known capture release handoff、原source硬封，未给官后续完整语段提供新scope；packages/dsh-companion-bridge/index.mjs 的speechSpent/spent、每run新建session、一次prompt/follow，contract.mjs/wire-fence.mjs 只单user正文及一wire、按session map不允许第二lease。不能只将某个bool改false或把revision>=1：会产生旧许可泄漏、旧模型/回执串、官会话重复、历史未准字段外发和不核实的二次执行。

## 实际锁版官公开小包，与已核用户机实物对照

仅取三份官方公开 npm 0.4.0-alpha.1 源包到隔离云、逐 registry SHA512 SRI，未安装依赖、未启动实际DSH、未调用模型：

- @deepseek-ai/dsh-api-session-controller — MIT，517884B，SRI sha512-pVKML7joorew8godZqaIHpblfWGooubzboQ0Ssh+GUfxBMy2Wr35hHpiA4a8CcPdQz2CUjDFfMCQ7gWyRdDZtA==；lib/index.js SHA256 **21f09ea0038ae70ae6b148c9c26b112b66a4ed41a4a297f9748289f96874d936**，与既有[原官ASAR实物固定证据](PREP-OFFICIAL-DESKTOP-COMPANION-INSTALL-20261225.md)精确同。src/index.ts SHA256 ba5c898b314952f57df47b9aa534f2d1fa1bbe3c4dac794bfc313a0053cf56c5，src/types.ts SHA256 11eb54ebebc5998ac4e52aa3d2763f8520eff1af5167fad0b673820abcdb2270。
- @deepseek-ai/dsh-agent — MIT，73967B，SRI sha512-qpr3xUtDAlGl3ZA1sIDiCDVuVaYJKg3P8lP4NtsC+QK8RwVL4ZGlUHQJctoGLpog1rO5iJPrqSSaqEoyCx/L8g==；lib SHA256 **db13e92994f14c64909089daca2339f52bd515684773d300d9a4b922ea76bcc1**，同该ASAR core-agent实物记录。 
- @deepseek-ai/dsh-agent-loop — MIT，74014B，SRI sha512-3vrkOhCGZauCv6WhP4NamahMQDO2u0b9JvGG0KfkJdb0EPeTvFQz0DueUsZtS1vruJhbNovQvzHWg5RVPOaWHA==；lib SHA256 4b558910f6f59a3549054dbcaf3575807cd256bb6d2884a8bd17be96442feb3e。此包为精确同公开版本，**其完整lib未与本人机ASAR另核**，不对此冒同实物。官AppImage build 30555dc 的Git源ref与alpha tag在公开GitHub内容 API 实际404，因而以发布包附src作为本次确切实现证据。无需拉全部repo或装667旧rc4依赖。

### 官方已能复用的方法，不自行造调度器或把API名当语义

| 官方确切源码位置 | 实际行为与对改口的含义 |
| --- | --- |
| session-controller/src/types.ts L267–325；src/index.ts L302–325 | SessionController.prompt({requestId,sessionId,mode:'queue'或'steer',content},signal) 接纳已解析目标，非空正常user source含rpcId；空content会走retry路径，改口禁止空自动继续。signal只在prompt开始先throwIfAborted，ACK {accepted:true}只是inbox接纳。 |
| session-controller/src/commands.ts L353–420、423起 | 查同session已接受requestId去重（包括已移除/领办），实际异步resolveAgent/附件admission，再以当前Agent仍存在为门；steer调用原agent.steer，queue调用followup；不能拿旧ID换新目标或把prompt ACK当当前模型完成。 |
| dsh-agent/src/runtime-types.ts L298–304；dsh-agent-loop/src/agent.ts L168–183、L383–425 | steer 实际把input送next-step，idle时可唤醒新turn，运行中**待下一step**。它不立即abort当前模型流。原turn异常/abort时会returnClaims，steering可能留在inbox至下次wake；不能用steer ACK宣称旧目标已停止或已经执行新目标。 |
| session-controller/src/index.ts L364；commands.ts L582–595；dsh-agent-loop/src/agent.ts L194–204 | public原cancel({sessionId})是同步方法，查live Agent、拒受保护subagent，再agent.cancel({kind:'user'},{keepInbox:true})，即原active操作abort但保pending inbox，返回accepted不是终态。没有expectedTurn/step/request CAS。原官自己手输到同一session可能竞态，不得只做一次await state再广义cancel、不得杀官App/全部session。 |
| 官session-controller/src/state/controller.ts L134–169、210–220 | live state.cursor＝agent.session.seq−1（inclusive）、active:true、running、queue逐项有id/placement/rpcId/content（user source时）、pendingInput枚举；cold/不在live时active:false、queue:null。state异步不自动成为同步授权；queue:null不是空、pending可能单独变化。 |
| session-controller/src/commands.ts L481–544 | updateQueue({sessionId,itemId,action:{kind:'remove'}})查 exact仍pending发生项，不按文本/名称批清；原队列id消失会拒，edit保原source/request而换内容，steer动作仅running的next-turn可。仅当当前旧项rpcId、实际内容hash、live Agent和序均核，才能要求删除这个旧pending，并再核实际状态；ACK不代表整个停止。不能自动resumeQueue、继续失败旧目标。 |
| dsh-agent/src/runtime-types.ts L416；agent-loop/src/agent.ts L291–317、339–355、437–466、634–637、732–747 | 原Agent scoped pre-step hook提供真实claimed UserMessage、agent、turn、step、signal；agent/request hook发生在durable user/message之前，随后同步append消息再deriveMessages形成冻结request；model请求含sessionId和同signal。新 revision可用 exact pre-step claimed rpcId (不是文本相似) 与原request/wire literal检查绑定真正同turn/step，旧回执不能只按sessionId认新。 |

### 最短下一切片：先同会话完整修订，不让真实单句候选悄悄变全权限

1. 新独立显式有界合约，同一原官方App、同唯一session/task root、原官Key不搬、不加第二runtime。先限定同一委托2个完整目标及其修订，2个各一次ASR、整批2次模型尝试（无Search/屏/文件/输入/其他工具），新期限及原音范围另同意；实际原音费用/计时时长上限须明确并在native逐次保守预留，不直接沿用本次19.98s单句许可。只真实完整当前语段消耗本地accepted/ASR预算；裸wake/犹豫/短静音不发送、不建新任务，当前任务不因静音结束。同次多个独立新目标、临时静音/恢复以及误唤醒恢复仍按原CORE另验，不默认所有后来目标是改口。保原单句入口原样。
2. 复用现明确有序Capture/Continuous audio frame、严格 source epoch/ordinal、原ASR official provider。此前特殊long one-shot在seal后源已释放；新的明确有限连续源须允许同一真实授权内捕获下一完整语段，分离“停当前任务”和“关整次麦/父授权”，旧授权/物理声源/同麦短缓冲边界不能静默扩大。原NaturalHost prebind gap已证在Host接受点先同步保守消耗、worker只claim exact ticket；借其现有旧request/revision veto、预算和unknown Stop handler，不把原SDK替换成第二Agent。P7官方HMAC envelope/ASR receipt的原single nonce必须明确新ordinal/revision/expiry及原receiver identity，不复用已花speech grant。优先本机可信onset立即禁止旧结果复活/再次wire，**不在未形成有效完整改口时自动官cancel**；若误起声终止/恢复需原current source重新确认，不将该未实现体验当通过。
3. 对已注册同session旧活跃任务，最窄先队列修订：新完整receipt与同root递增revision可信后才停旧；旧本地结果veto已立即完成。保真正同步原官cancel的最窄可能接缝：跟踪实际原Agent、同Session对象及原live session/event（先核其同步顺序），pre-step exact claimed rpcId/turn/step/signal，异步state读取之后最后在**同一JS栈无await**复核当前attach Agent/session、session.seq−1==最新实测且无事件 缺口、恰该step仍active、无外来队列及待确认，再调用原同步SessionController.cancel。实际Gateway代理是否仍真同步、事件是否顺序、pendingInput可否在同栈重新读取，须下一片真实官Loader/合成验证；未证明就保守不cancel，仅旧已真实terminal/idle 后queue。严禁自动全session/retry、全App shutdown或停止另任务。 
4. cancel accepted只表示请求已获准；保留已发出外部模型可能完成/结果未知，绝不退款或伪造“已撤回”。观察同旧turn/end（正常或实际user aborted，或 exact本地pre-step明确拒且无wire），新queue前须活原Agent/current state空queue与无pending；旧未提交claim回到inbox时只核exact旧item/rpcId/hash + 同一live Agent和即时state，仍当前才官方updateQueue(remove)并回读实空，异项/已手改/异常未知、序缺/旧晚回拒。不能把old terminal误认新。异步prompt(queue)仍可能遇到外部手输竞态：真实pre-step不准外来claimed rpcId，新request guard核same Agent/turn/step/signal、durable user/message和当前scope，任何非本次已批准历史/工具/媒介/receiver拒，官其他session原用不受影响。
5. 保存同一官历史，而非另建会话或伪造历史。新scope 的语义是任务 revision 与原官新turn身份分开；新请求必须有实际前一官历史，旧已形成或中断的真实公开答复仅按该官实际派生内容核对，必要历史hash按本机内存核，不能重建缺失部分。原contract/wire-fence的单user历史限制只能在新明确档逐步改为两次本人原真实授权文字的 exact durable prefix（实际序列/允许context及官方serializer另验），保固定原模型、无工具/屏/私路径/隐藏上下文、固定接收方、真实route/current、原费用与deadline门。旧软件只测严格text-only，实际官可能附runtime-context等原官方特殊块，不能忽略后放行。新scope旧scope的AsyncLocalStorage、服务prepare/headers/fetch接续及负例必须实际验证。 
6. 新官真实same-session/旧模型held取消/新目标接纳/可见回执闭环：第一任务old result非终态或撤回，用户改口后相同官方sessionId + taskId、新revision/rpcId/官step与原原生气泡；实际Stop时仅原task本地撤权及已核对的官停止，不自动重发，不扩大真操作。先 owned127精确官方真实小包/同官Desktop合成回归再本人真许可，额度不重复消耗、不固定目标脚本。

## 本片实际运行的最小合成合同

以下文件独立在 experiments（不入正式插件pack、无调用入口、无真实设备、无API或安装）：

    node --test packages/dsh-companion-bridge/experiments/official-voice-revision/revision-contract.test.mjs

实际云 Node 7/7 exit0，196.433ms；首6/6，后补已观察真实durable log cursor间隙拒。是按真实alpha.1源API形态构造的**纯合成事件/Controller回执**，不是官runtime执行。contract 实测：

- 可信本地完整final receipt、同task/session、修订1→2、不同rpcId；首实际形态pre-step精确claimed user、同步request身份、durable user/唯一wire次数；旧onset本地veto不提交、不花新版预算。完成新修订前不调用官cancel，即时sync exact检查后回执accepted但无terminal不重发。
- stale cursor、非原Agent、外来queue、错误context、外部手输、同文字旧rpcId、signal变化、非真实历史digest、非当前owner拒。明确新revision才可按官queue形态，实际已观察旧正常/aborted终态及空真实形态state，再进入同一官方session，已传旧内容不伪造撤回。
- 原旧pre-step尚未入wire已被退休/blocked的形态，可能 returned claim：exact pending item/rpcId/hash、一次remove命令，ACK后仍须观察真正实空；旧已受理但未invoked消费accepted不退款、无需官取消；第三拒；未知取消/异步假cancel/显式stop/超期/授权退/遗漏事件全部闭锁。
- 最终只当前最新完整答复、同turn completed、实际形态idle才publishable；两次合成M准入（不是HTTP/成本），无真服务与用户资料。当前合同只计2 accepted及2 fixture wire，**独立ASR总尝试、source续航、真实音频、真实官同步调用、历史serializer、前端三泡均尚未接**；测试不冒“连续语音已完成”。不把本地旧veto误作远端撤回；实际pending foreign或失败不retry。下一步首选原官方 pre-step hook 与新current lease、直接同官真实小包/owned127合成，再接连续原source。保持真实P7通过事实和本人改口未验；7×8/R7不变。
