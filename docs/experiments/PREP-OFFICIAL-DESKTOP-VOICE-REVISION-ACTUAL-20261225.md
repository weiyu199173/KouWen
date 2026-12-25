# 正式官 alpha.1 改口：actual AgentLoop / Controller 接缝，同会话两真实软件轮（独立合成）

本片沿 [5d0cd41a](https://github.com/weiyu199173/KouWen/tree/5d0cd41a0c27d8b198c545a11898c55e71cd17e9) 同会话修订的7纯合同、[公开官源码审查](PREP-OFFICIAL-DESKTOP-VOICE-REVISION-20261225.md)继续。不是仅模拟Controller，不使用旧rc4，也不改任何生产入口。本人09:30实际Preview.7中途改口未切换，09:31确认原官单句接通；原单句正式测试原样。新真正持续源和真人语音仍未验。

## 实际加载的官方软件

公开 @deepseek-ai/dsh-agent-loop-testkit@0.4.0-alpha.1 MIT，官方tar39450B、SHA512 SRI sha512-ZnnHOFOWmfSoKJKn4vhK3bzUaTidHvRlIszwvVLPmkLY+p9iJi2vOSeDPxHvdk+KH56CYVE/rt57UFapwlMbRQ==。真实安装仅隔离云专属fixture依赖：@deepseek-ai/dsh-api-session-controller@0.4.0-alpha.1 + 官方testkit，两直接版本精确；一次 npm11.21.3 --ignore-scripts --omit=optional --no-audit --no-fund、26s、101实际packages（lock 125含24 optional，不等101全部官方）。锁记录完整公共registry解析/每包integrity、无个人profile或凭证，package-lock.json SHA256 4d0e6c73df9688cf3bf8e2216e75acf7ee6241064406822bedafe987dd5bae66。未重新安装此前rc4完整SDK、未下载AppImage、未运行任何安装脚本。

重核实际已安装的三个lib字节：controller 21f09ea0038ae70ae6b148c9c26b112b66a4ed41a4a297f9748289f96874d936；Agent db13e92994f14c64909089daca2339f52bd515684773d300d9a4b922ea76bcc1，前两项同已记录本人实物ASAR；AgentLoop 4b558910f6f59a3549054dbcaf3575807cd256bb6d2884a8bd17be96442feb3e（公开同版本，未另核实物ASAR）。首次从实核公开controller tar提取44个原TypeScript源文件，逐文件等于实际安装package/src。不复制官代码入本仓；运行fixture时原样临时复制以便Node24 strip/transform types。

利用官方testkit的 mountAgentLoopTestDependencies/mountAgentLoopTestHarness **确实创建生产Agent、生产Session、真实Inbox/AgentLoop/LlmRuntime、原SystemPrompt及真实durable events**。配置原现安装专属kouwen preset的同一PERSONA、deepseek-official/deepseek-flash/1024/off，测试专用唯一模型Adapter并禁工具执行。通过真实公开的 SessionController.prototype.prompt/state/cancel/updateQueue 方法将真实官方源码 SessionCommandController、ApiSessionAgentController、StateController 三实例接到真实Agent。非本次文件/附件侧只用原类的text-only prototype与分离空staged map；pending远端批准服务为明确空fixture、冷读取拒；**未注册完整Typert Remote/官Workspace/原Desktop Host或加载真实插件**，不是完整正式官App GUI/真实credential验证。真实Agent创建与内存Session由官testkit负责，未替换为假Agent/自研调度器。测试门沿新revision-contract，接实际agent/pre-step、agent/request与session/event、llm/stream，在真实deriveMessages上核定原PERSONA及旧/新本人实际合成内容归属，不拿伪造事件触发真实官方调用。

## 真实软件正反与实际数字127边界

最终冻结实际测试：Node24.24.0，三场 **3/3 exit0，0.761481s**（早先同三场未加守卫3/3 0.674742s）。新独立guard拒非指定127:端口、DNS除数字127、全局fetch与次进程/UDP；HTTP请求禁代理及共享agent，receiver固定127.0.0.1和/v1/messages。一切数据为本地虚构，**自有假模型的简化HTTP文本序列，不是官方生产DeepSeek serializer/真实账单**，测试没有真外部 provider/key/麦/屏/输入。三个fixture都真实创建一个各自的官方新Agent+Session，单场只同一会话，fixture独立互不串。实际guard计数blockedExternal=0，仅这些进程网络入口受限，非OS沙箱且不冒系统级网络证明。

| 实际场景 | 官方运行时与真实替身观测 |
| --- | --- |
| **改口正例** | 同一新官session、task修订1，真实官prompt ACK、exact pre-step claimed rpcId/turn1/step1/signal、真实request/durable user及实际deriveMessages后127第一POST保持未回。新完整revision2后才真正原同步cancel同一session一次（此前仅本机veto）；实测原Signal已aborted、原HTTP socket已关闭、旧durable assistant/attempt、step/end、turn/end aborted、官Agent真实idle读回cursor与空queue。未将取消ACK冒终态。旧receiver尝试产生迟答不进最新候选。原真实同session第二次prompt(queue)，新rpcId、新turn2/step1，实际deriveMessages为原系统PERSONA＋旧已真实接纳user＋新user，gate匹配其实际hash；127第二POST、actual assistant/message、turn/end completed及known idle。模型POST2/streams2、cancelCalls1、turns2、lateOldPublished:false、latestPublished:true、tools0。没有构造第二session代替改口。old取消是实际本机信号及已知官loop停止，不承诺已被外部服务接纳的副作用可撤。 |
| **同session外来手输负例** | 原首个真实官会话正常1POST完成，后本机新rev2待dispatch；通过实际原SessionController.prompt同session注入另一个不同rpcId的虚构手输。原真AgentLoop pre-step被新受信门拒、无第二POST/stream、cancel0；当前本机新rev不能误用手输归属。本preview专属会话不假称官其它所有session/一般官方审批实态已验。 |
| **官方steer语义独立对照** | 原真实首模型HTTP响应held、实际调用原SessionController.prompt(mode='steer')才得到ACK，真实running state.queue一条placement=steering、rpcId正确，此时仍只有首POST1。释放首模型响应后原官自动消费next-step，真实**同一turn两个步骤1/2**，总2POST；证明这版steer不是立即中断首个模型。此场只做原官语义观察，不通过新revision gate，不将其当安全实际改口准入。 |

原正例实际durable seq 0..10（旧取消）及11..18（新完成），真实pre-step回调event.agent与原Agent对象严格同；第一次已受理的旧请求在cancel前无assistant文本块，真实assistant/attempt，故实际第二历史为2条user而无旧assistant文本。此前纯合同测试过真实已见中断文本hash准入的合成形态，但本次没有实际拉长流的旧partial汉字/媒体，不冒该分支或真实生产serializer已验。

保留真实测试挫折的分层记录：初次真实agent smoke有UNSUPPORTED_REASONING_EFFORT，原因假adapter没有公开off元信息；补测试adapter resolveModel精确能力后官真实请求与完成实际绿，未改产品。初次actual correction核心断言完成、2POST/turn1 aborted+turn2 completed，最终仅报告旧socket变量名拼错导致ReferenceError，修该报告后完整三场通过。加出站guard时旧通用TCP要求options.path===undefined，Node24实际普通http socket规范选项同时host/hostname exact数字127、port exact、path===null（无Unix路径），两次有界诊断保持0本地POST/官turn error，不是用户语音问题；修为仅undefined或null、拒其他path并核hostname/禁代理后最终三场实际绿，不能据虚拟数据放宽网络到其他地址。

## 复现（只公开锁、隔离云；不运行在个人官profile）

把本实验目录的 package.json、package-lock.json、revision-contract.mjs、actual-revision.mjs、actual-revision-guard.mjs 拷至新空专属tmp。Node24，纯公共同一锁：

    npm ci --ignore-scripts --omit=optional --no-audit --no-fund --registry=https://registry.npmjs.org
    sha256sum package-lock.json node_modules/@deepseek-ai/dsh-api-session-controller/lib/index.js node_modules/@deepseek-ai/dsh-agent/lib/index.js node_modules/@deepseek-ai/dsh-agent-loop/lib/index.js
    # 对照上列固定hash，再原样复制公开官方附src；不要改官源码。
    cp -a node_modules/@deepseek-ai/dsh-api-session-controller/src ./controller-src
    env -u DEEPSEEK_API_KEY -u OPENAI_API_KEY -u ANTHROPIC_API_KEY -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u http_proxy -u https_proxy -u all_proxy timeout 35s node --experimental-transform-types actual-revision.mjs

只输出事实聚合，临时fixture异常日志仅虚构测试事件。正式pack_local.py只打package.json/files白名单，实验文件未被挂接；正式Preview.7生产hash不变。

## 最短下一步及不夸大
现在已证真实官loop与公开controller方法的同会话新修订、直接同步cancel/真实aborted+idle、实际claimed source及deriveMessages能做拒旧与正确续接。下一最小生产拟接正式受信同session插件：受信原Host complete proof及新明确有限audio许可、将session/revision跨旧worker/ASR nonce租约分开；在实际正式官Loader plugin context/原SessionController真正service接同pre-step边界及旧exact owner/cancel/资源清退；原严格最终Messages serializer/body/route/去旧票，以真实两轮合法原session durable history逐项验证，补 actual request lease交接与Swift/Win等未测。此片不提供真实麦继续收音、两次ASR预算消费/源epoch续、真实正式Plugin Manager/官Desktop/Unix协议、真实API/费用、原气泡体验或原图像输入。下一版真实改口只有明确范围并本人授权后进行。保持阶段2.2/2.3/R7原状态，用户希望语音通后重点实际实时屏幕操控/记忆人格，未做完整正式验收。
