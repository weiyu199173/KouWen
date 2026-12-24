# 原官方 Desktop 本地插件安装与启动证据

2026-12-25：官方 Linux x64 0.4.0-alpha.1 实物 SHA512 已独立核对，实际 build 30555dc7f7cc1e0e88573621ef7839e155cd7deb（非公开 release tag），本人此前已看到官 App、本人确认正常正式原版 Key 登录及 API 任务成功。以下合成安装与该用户正式 profile 完全隔离。

- c32322ac6732bc53ea4ef212716937d40bf85d0b / tree bdc22fb4ecab2ff42653320bdb58e0d09f4067db，preview.1 七文件本地 tgz 9946B SHA256 8e03d9b0b1558ba5f0f39a66fd426db38ffac42148708d5be0732fca5aa0f278，A/B 独立纯测5/5；本人机真实官方 bundled CLI 版本准确，独立新空白无Key profile 先由实际官 App 初始化，随后实际 `dsh plugin --profile desktop add <absolute tgz> --offline --ignore-scripts`，外层 only-lo bwrap，exit0。实际安装 dependency、selected bundle、exact manifest 三项 true。
- 该隔离 profile 冷启动22s有界、实际 exit124，固定 log host_start_failure=false、sandbox_fallback=false、plugin_error_observed=false。只证明未见这些启动错误，不宣称活动授权 preset 或模型调用通过；bridge 默认禁用。用户正式 profile 未触碰。
- 之前独立合成官方 Desktop 同原Host任务一次（fbd8，1/1 36.002s，真实官方 session/turn、替身M1、原Host回执1、0真实API/设备），非本地正式插件安装后真实API闭环。此前 f92握手失败保留。用户要求后续不反复弹新的临时窗口，正式验证直接使用本人已登录官 App 与同一现有 profile。

## Preview.2 本人正式一次真实文字（未闭环）
f1fa326248819b61bf2c26180eed4956527fffcb，实际正式 profile 同官方安装器离线安装 exit0，dependency/selected/manifest true，原官 App 正常完全退出后以同原profile配对启动；root实际固定一次原Host文字。本人机汇总 accepted=true/hostTerminal=true/hostReply=false/sameOfficialTask=false/modelPosts=0（仅Host明确完成回执计数，不能证明实际POST0），实际本地stages accepted,handoff,failed；同一次配对grant已消费。本人肉眼未见新任务，不能据此断言未创建session或未发生POST。旧请求不重发，两原窗口保留。

实际官0.4-alpha1实物ASAR header integrity逐文件核：api-session-controller SHA256 21f09ea0038ae70ae6b148c9c26b112b66a4ed41a4a297f9748289f96874d936，L3858–3860 公共 controller.resolveAgent(sessionId)→内部 agents.resolveAgent，L171/183 实际返回agent/error形态；core-agent SHA256 db13e92994f14c64909089daca2339f52bd515684773d300d9a4b922ea76bcc1，不提供原错误 receiver ctx.agents.resolveAgent。create实际L752–764 await workspace.attachSession 后返回sessionId/agentPreset；workspace真实 live getter L88–90。Preview.3只修已证receiver并增加固定无内容checkpoints：从goal、workspace校验/create/identity、session create/identity/membership/preset、resolve/select/list/follow、第二route、prompt调入/receipt、事件、terminal/answer，local counts含是否实际进入prompt及scope POST尝试，不输出正文、Key、ID、路径、原报错。现无法确定旧请求究竟最先失败在哪一步，禁止把receiver修正冒称为本次已知唯一根因或真实重试成功。

后续 Preview.3 的 --submit-once 固定为经本人本轮授权的另一无关虚构新文字（潮汐），不是对旧透镜未知请求重发。正常自由 typed 入口不改，仍只接受一条、1 Messages 1024/off、零工具/原音/屏幕/输入；两窗口按本人要求保留。

## Preview.3 本人正式第二独立文字（未闭环、未重发旧目标）
c285c740c303ff0c276f019b3cf3aae05435895c，本人机同正式profile官方CLI离线安装exit0，manifest exact，先前正常退出、原官App+球再次保留。新潮汐任务实际 oneFixedTextAccepted=true,hostTerminal=true,hostReply=false,sessionFrameReceived=true。真实承接到原SDK/prompt accepted并实际model_step，原Host固定stages accepted/handoff/sdk_received/model_step/failed。固定localDiagnostic stage observe_events terminal=true promptInvoked=true promptAccepted=true preparedRequests=1 llmStreams=0 preparedWire=0 ownedPostAttempts=0 fenceIntact=true。本任务守卫内最终Messages尝试0，不将其当作官计费0或全部网络0；不重发旧两次任务。
本人机只读实官alpha1已证dsh-agent-loop实际L1116–1123 always toolHistory:session.toolHistory()，dsh-session-store SHA256 2b8945fa340e3b22fe29b2c28d9786affc3d1a2cfef283b4affa6ca627f2e2c6 L1178–1185 snapshot，L576–600 snapshot返回 {tools,updates}，L615–618空态对象{tools:[],updates:[]}。旧纯测试确实拒其合法空对象（B独立反例），故若到hook必拒、但旧诊断不能断言最早失败唯一原因。Preview.4只新增该精确官零工具对象形状、原官Chat同preset optional-working-directory-context required:false（complete/persona不抑required；压掉本机路径，不放宽最终request body），新增固定requestGate/streamGate理由、无原值/错误输出；模型/预算/stop/同身份/最终wire不放宽。可另独立固定事件视界测试，但前两次结果不重发，仍由主控决定实际本人已授权调用。无真实API产品复验于此候选尚未执行。

## Preview.4 真人正式官 Desktop + 原小球真实文字/API 首次同会话闭环成功

2026-12-25，精确公开提交 **e62246ff1b487f907fe9843bd2616395261877d0**，tree **435e4ab2c201af34e559e003169221b63e986621**。本地构建的 preview.4 tgz 14597B，SHA256 029a6429a3d7a184988d6683f57add720ac1d486632a6169ce6569832b39f827；A Node 12/12、Python 4/4，B 独立 Node 12/12、定向 Python 2/2 与同包 hash，实际官包接口/serializer 静核。本人机本次是**已登录原正式官方 Linux Desktop 0.4.0-alpha.1（实物build 30555dc7f7cc1e0e88573621ef7839e155cd7deb）**，不是合成Web/临时GUI、不是另一套DSH。本人已明确授权本轮真实普通文字API，不要求重复确认；当前新固定虚构事件视界目标，与前两次独立目标不同，不重发结果未知的透镜或未闭环的潮汐。

- 原官App先正常退出，同原正式profile使用原官方CLI离线升级，exit0，target manifest/selection精确认；不读取现有Key/个人历史。随后同原官App和原生小球配对启动，实际原Host固定普通typed提交。
- 本人机固定汇总：oneFixedTextAccepted=true、hostTerminal=true、hostReply=true、sameOfficialTask=true、sessionFrameReceived=true、modelPosts=1。
- localDiagnostic: stage=answer_publish，terminal=false（该固定checkpoint在实际终帧之前，不否定已核实际terminal），promptInvoked=true、promptAccepted=true、preparedRequests=1、llmStreams=1、preparedWire=1、ownedPostAttempts=1、fenceIntact=true、requestGate=admitted、streamGate=scope_denied。后者是最后固定拒因观察，不能由其推断额外请求的来源或实际送达；同期已核真实合规 modelPosts=1 和完整真实终态。
- 原Host实际临时SQLite固定阶段：accepted → handoff → sdk_received → model_step → text_formed → reply；最终状态 reply。上述为聚合真实同任务/同官方会话权威证据。
- 实际 screen=0,input=0,voice=0。official_app_launchers=1、paired_native_ball_hosts=1，结束后两个窗口按本人要求保持运行、一次配对任务额度已耗，不自动再发。
- 主控未读取模型正文、用户密钥或实际账单用量；官配置可能有正常必要元数据请求，不把一个实际模型Messages尝试/真实终态当作全部网络恰好一次或费用数额。已请本人查看原官工作台/固定气泡，尚无进一步本人肉眼确认的内容细节。

此处首证的是**同已配置完整官Desktop运行时的原小球文字真实闭环**，不是此前真人语音SDK闭环替代、不是Live/实际桌面接管/核验/多轮或CORE R7全验收。Preview.2/3两次失败及其限制保留，不以后见成功把旧未知作用改写为未发生。接下来优先在保原安全准入下简化正常官能力调用，而非把本次严限一次模型的测试档固化为产品默认。

本人随后06:49亲自明确已看到官App新会话和新增工作区；真实同原官工作台肉眼验收成立。本人另在聊天提供本轮固定虚构主题的原可见答复，用于经本人许可的只读视觉预览；不公开复制该答复，不再发任何模型或读取官历史/Key。视觉反馈仍为待优化的旧白色详情面板、气泡技术词、三颗大控制及复杂键盘。
