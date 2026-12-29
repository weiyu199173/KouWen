# C2 · 声键连续网页操作的独立真机候选计划

## 已确认基线与范围

2026-12-30 05:48 用户验收 C1 声键单滚轮；远端 main 固定
`77851257486d259fc99d059f47ec879a9f3237c4`（本机等价树
`9115a6c61a391fe90659de046c8b449c48bc7b3d`），见
[P0 实测](P0-READINESS-20261230.md)。05:51 负责人要求下一轮扩大到语音真实连续操作、鼠标与键盘协作，例如在浏览器输入网址打开百度。独立分支
`agent/dot/device-c2-multiaction-20261230`，不修改已验收的 C1 分支或默认只读 A。

新私有试验 `voice-keyboard-multiaction-c2` 使用新的持久范围 schema7；旧 schema5/6/C1/A 绝不自动提升。X11 实际已选显示器、签名、同钟、Drive、原生 OS 权限、首脑与 ASR 接收方均须本机真实确认一次。麦克风默认关闭，明确本人开麦后只处理原完整可信终稿；键盘同链路且不自动开麦。

本次只测试可恢复网页操作：一项真实新任务，模型首决策提议原左键单击或竖直单刻度滚动；同一原 Brain 后续逐次选择单击/滚动、短的可打印文本（不含控制字符、最多 256 字符）、Return（仅真实导航目的的非安全输入焦点已正向核实）；最多四个原生动作。无固定网站、坐标或业务脚本；禁 shell、粘贴绕开输入保护、任意快捷键、后台输入、密码字段、额外任务派发、旧任务改口执行和 DSH。此处不是正式可用全 C：目前正在实现，禁止在未完成所有 gate 与软件回归前启动真人新范围。

## 优先修复的实际边界

- 原 `FirstDecisionAttempt` / `DirectCScheduler.accept` / `SessionSeed` 已有软件多步闭环，唯一原 Brain、首条动作不用再次 planner；C2 不再另造 executor。
- 现有一般 continuation 可以逐 delta 暴露完整动作行。C2 单独严格有界缓冲一条原命令，等同一模型 SSE 终态确证后才交原 parser/WireSink；截断、额外行、伪终态零新增输入，不需要第二模型请求。每个执行动作各有独立核验，原任务上下文保持。
- C1 精确目标邻域逐真实中间帧及历史证据机制仅证明一个 scroll。C2 指针动作需要每一步原真实 retained 当前帧、模型原选坐标及实际 scope 下的新 immutable point/line/原 mapping，检查目标邻域和当前源而非强制整屏静止；上一条真实独立效果未知则不准下一条。历史 evidence 仅当前已发送动作最多两帧，精确同 owner/clock/epoch/cmd/ACK 与 scope/Stop；历史帧绝不变成下一步行动许可。
- 键盘焦点不能只凭单显示器、模型猜测或窗口名称。原 Freefall selected-display 的 FullScreen 无 app binding，`types_into_secure` 原则上为 true，所有 type/Return 受原边界拒绝；不设置 `WireCommand.confirmed=true` 绕过。原 Linux XTest 输入是全局当前键盘焦点，因此需要真实本机 X11 XGetInputFocus→可见同屏原生对象一致性和局部正向 AT-SPI focused/editable/enabled 非安全字段证据；不读/存储字段文字、名称、内容、窗口语义，不上传焦点元数据。必须在原实际点击后取得可用证据，并在相应真实帧和最后 native post 之间重新核对同一实际字段/焦点/映射。缺少或变化即不发送；允许 Return 还须正向导航字段能力，而非假设任一可编辑字段按回车都安全。
- Native review 仅 C2 附精确 `c2_focus:true`，原 shape 不变；实际 X11 owner 能力 `kouwen.c2.focus.v1`、原 seq/epoch/layout/target_signature/clock 的局部 focus sidecar，native 发键前复验。不能用模型、渲染器或脚本构造许可；scope/Stop/撤权、中止不重放保持。若当前浏览器原生焦点/导航语义不可证，键盘动作维持拒绝，不能谎称百度已打开。

## 放行与证据

| 验收 | 通过条件 |
|---|---|
| 旧版本 | 默认A、旧键盘 C1、声键 C1 的权限/实际回执不回退；旧范围不能自动升级；声键输入保持同源 |
| 新范围原生焦点 | 真实选屏/Drive；实际正向同屏、可见非敏感焦点；无/错/过期/重新聚焦/另一字段/另一窗/Stop/撤权/未知属性均零键盘输入；旧私有/全屏安全门不放宽 |
| 实际软件闭环 | 原 owner/Brain/TaskID click→type→Return，first1/continuation2/verify3，3个原输入/原同钟ACK/独立效果；无重复首决策、无多个候选同时执行，无硬编码网站/坐标，上一步unknown无下一步 |
| 软件反例 | SSR/SSE截断、多行、超4预算、错源、目标邻域变化、缺帧/clock、按钮或按键超范围、密码/不可证明焦点、步骤中Stop和并行A、历史frame不可授下一输入 |
| 真人放行 | 前述全部过；明确一次C2范围授权，先A/声键，然后用户在可恢复普通浏览器页面真实用语音提出打开指定网站，自行确认可用页面与动作顺序。记录首请求数/实际输入/ACK/效果/后续planner、分段耗时；无R7冒认。 |
| 剩余 | C2真机多步、改口与Stop/撤权、多个任务并发、五分钟静音/回声与跨平台、原完整D、R7持续按原56项工作单。 |

本阶段不是另起产品；保持现有四主题VIS、气泡只在需要时显示、成功/核验记录在统一详情，C1已证明的原运行时/轮包/Stage 9原证据可回退。2026-12-30 05:58 Host新scope/向导/typed review报文正反35/35 软件测试成功；引擎逐动作/严格续流和实际 native focus 仍在并行实现，不允许把此检查点当可运行C2。

2026-12-30 06:05 引擎检查点：原 owner/Brain 合成 click→type→Return 与三步指针链均已证明 first1/continuation2/verify3，实际 Host 同一声键输入、旧授权不可继承、精确待处理 Stop 及并行 A 两种范围回归 2/2。追加引擎负例和 Linux 原生软测、安装轮包与真人实测仍未完成。

2026-12-30 06:06 追加原链路合成测试共15/15：同一焦点键盘、多步 pointer、最多四动作、错/过期/失去焦点、多行/截断、Stop、实际原有提交安全门及同钟/帧/映射反例。未使用真实设备输入。
