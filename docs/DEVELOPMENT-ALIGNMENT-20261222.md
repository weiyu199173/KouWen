# 虚空叩问旗舰版 · 开发细节对齐与开源调查归档（2026-12-22）

> 本页固定12月22日问答与当时技术调查，不作为今天的全部实施说明；12月24日最新确认的连续语音待命/实际任务高亮/顶部静音和停止/小状态条及 NOCA 窄片复用，分别查 [CORE R2](../CORE.md#r2--实时感知和操作)、[交互对齐](PET-INTERACTION-ALIGNMENT-20261224.md)、[NOCA 评估](NOCA-REUSE-ASSESSMENT-20261224.md) 和 TASKS。

## 0. 记录性质与恢复方法

- 负责人于 2026-12-22（UTC+08）完成本轮一问一答：13 个主问题，Q2、Q5、Q11 三个补问。初始两道单选题已应负责人要求废弃，以下只记录重新开始后的多选结果和明确解释。
- 锁定 KouWen main 完整提交 [24f055031198cc47098ed3769acdbc32c980c313](https://github.com/weiyu199173/KouWen/tree/24f055031198cc47098ed3769acdbc32c980c313)（树 46d1491e2f038c194a5a19674fd7bcc40c55b640）。复核 [START-HERE](../START-HERE.md)、[CORE](../CORE.md)、[AGENTS](../AGENTS.md)、[ARCHITECTURE](../ARCHITECTURE.md)、[TASKS](../TASKS.md)、[DSH](DSH.md)、[MODEL-FIRST](MODEL-FIRST.md)、[PROJECT-STATUS](PROJECT-STATUS.md)、[FREEFALL-FUSION](FREEFALL-FUSION.md) 与对应代码。访谈结束时 main 仍为该提交。
- **CORE 是唯一产品契约；TASKS 是唯一开工优先级；PROJECT-STATUS 是唯一当前实证索引。** 本页保存经负责人确认的开发细节、取舍、附加问题和外部调查，不另立产品契约、不新增 R7 阻塞项、不把候选写成承诺。条件与未选项的解释以下文为准；未选不自动等于反对或删除现有功能。真正出现冲突时列出依据、影响及补问，由负责人明确确认。
- 当前阶段 1：P0-1 归属隔离通过隔离/回环回归；P0-2 读回目标归属、P0-3 未决副作用、P0-4 宿主生命周期待修。真人、真实模型、实际系统键鼠同一委托和各平台 R7 八项仍待验。本轮只读复核及文档归档，**没有实现新能力，没有运行新模型、设备或测试，没有安装第三方代码，没有发布**。原 xukong-kouwen 只读存档，gh-pages 不改。
- 十三题涉及的技术候选是调查线索。对部分接口/源码进行了实际阅读；对部分项目只验证文档/元数据，未运行或全面审计，不等于能在当前 DSH 版本、平台、许可或产品权限下直接安装。第 3 节记录冻结版本、可利用部位、自研缺口及拒绝条件。每次开发重新核对最新主线及受影响候选，不依赖聊天历史。

## 1. 负责人确认的问答（按原字母，补问单列）

### Q1 · 电脑操作底层：官方优先与自主控制
对应 CORE R1.5、R6.1、R7 A/F/G；P0-2、P0-4、P1、R3、双鼠标。

**选择 D、A、B、C、E（保持原选择顺序）。**
- D：自有宿主掌握统一任务、停止、改口、归属、独立读回及用户接管；底层无法绕过。
- A：优先复用 DSH 官方成熟原生底层、应用/窗口与权限能力。
- B：深入提取 Freefall 的输入、采集、时序与延迟优化。
- C：对照 UI-TARS 等高 DPI、坐标、复杂动作驱动，择优吸收。
- E：纯视觉独立；只有获准混合路径才使用 AX/UIA、应用 API、后台工具。不能以混合成绩冒充纯视觉。
- F（各平台可选择不同底层且统一接口）、G（P0 后对照试验逐步融合）未选，不推导为否定或要求立刻换底层。Q13 明确了 P0 优先、独立分支对照和分阶段融合；现有跨平台证据规则不被取消。
- 实现重点：DSH CUA 和 Freefall/Cua Driver 等可以提供底层候选；真正任务身份、资源租约、权限收缩和核验仍由本项目持有。原生能力差异需实测，不能声称已具备独立系统指针。

### Q2 · 全双工语音和实时对话
对应 CORE R2.1–5、R6.3；V1/V2、P2、R1/R2。

**选择 A、C、D、E、F、G、H。**
- A：用户主动开启实时交互后连续自然对话，无需每一句唤醒或点击发送。
- C：原生实时音视频支持且获准时优先使用；不支持时自动采用本地采集、转写、选帧和普通图文模型，说明差异。
- D：理解半句、犹豫、反悔及纠正；可提前准备，不能提交尚不完整、未经校验的真实动作。
- E：播报时可插话，处理扬声器回声、背景人声及误打断；续接前重验任务。
- F：明确委托内普通指令自动执行，不逐句确认；扩大权限、重要不可逆动作按 Q9 核对。
- G：实时交互、用户主动启用的后台唤醒和彻底关闭麦克风分开；不开机默认录音。
- H：语音区间与画面和指针时间关联，理解说话时指过的对象；执行须观察当前目标。
- 原 B 将本机人声检测、实时转写、应急语音停止合并，未选，不能误读为取消本机安全。

**Q2 补问：选择 A。** A = 本机停止按钮、人工接管及释放所持输入不依赖云端。补问 B（原生流期间本机人声检测即暂停）、C（离线紧急语音识别停止）、D（仅在普通图文/原生不可用时运行完整本地 ASR）、E（原生流始终并行完整本地 ASR）未选，不新增为强制运行策略，也不删已有本地语音功能。D/E 未达成具体算力选择；Q2-C 普通图文模型本地适配仍有效。CORE R2.5 的本机明确停令、接管、释放底线不变。以后以实际语音和误停/漏停证据判断本地辅助适配，不自行将额外模型或持续录音设为必需。

### Q3 · 实时视觉、短期历史与隐私
对应 CORE R2.1/3、R4.5、R6.3；V2/P0-2/P2。

**选择 A–F。** A：允许范围内本地动态采样，静止低频、活动高频；B：内存有界的短期帧、语音、指针时轴；C：按需选择全局、目标区域和高分辨率细节，避免重复传输；D：可选纯像素 OCR/OmniParser 解析辅助，保留原画面和模型判断；E：用户能限定窗口、屏幕、区域，排除敏感应用及自身界面、撤销共享；F：默认不持久保存原始屏幕/音频，本地采集不等于持续外发。
- G（用户开启更长期可检索屏幕/音频历史）未选，暂不新增类似全天屏幕记录器的能力。Q6-I 的文字对话保留不改变此决定。
- 只用获准的画面；短时历史用于指代解释，永远不能代替即时执行证据或动作后独立新读回。帧范围不明、撤权、失焦或时钟不明必须阻断相应路径。

### Q4 · 多模型与 DSH 原生子任务
对应 CORE R3.2、R6.2；G1/G2。**A–H 全选。**
- A 单个合格多模态模型覆盖核心体验；B 多模型按速度、成本、能力、准确性和复杂度选路由及档位；C 日常可核验工作用经济模型，关键判断审核用强能力模型，不固定名单。
- D 主智能体主动拆分并行任务、反馈、复核、重新分派，复用 DSH 官方子智能体；E 父子最小上下文、权限、预算子集，停止或改口后受影响后代旧动作失效。
- F 用户可指定个别任务或子智能体的模型、推理档位、费用上限；G 限流故障仅在已批准的路由及数据发送范围内切换，未知外部效果先核实；H 按风险、价值及成本调动另一模型独立复核，而非每个任务机械复核。
- 一个小黑洞人格。不同 DSH Session 是运行细节，不充当产品任务身份。DSH 的普通 interrupt 不保证全部后代已停止，产品必须自己保证撤权、终止、释放与时限。

### Q5 · 工具、插件生态、自我扩展
对应 CORE R1.5、R3.3、R4.4、R6.4；G1/G5。**首答 A、B、D、E、H。**
- A 内置审查过的必要文件、网页、编程、系统能力，用户无需另装 DSH；B 模型自主选择获准的视觉、接口、MCP、文件、编程等可靠路径；D 用户批准后安装、配置、测试、启用，可禁用卸载回滚；E 缺失能力时开发通用插件/技能，隔离测试并获准后永久集成；H 开放插件与技能开发接口，不修改核心才能加入扩展。
- C、F、G 未选，考虑现有 CORE 与 DSH 安全约定后补问。

**Q5 补问：选择 A、C、D。** A 已有任务缺能力时主动发现并推荐可信插件；C 开发阶段维护内部审核清单，记录版本、许可、兼容性，不要求独立用户插件市场；D 用户可管理插件权限、启停及资源限制，第三方插件不默认继承整机权限。补问 B（无具体任务也偶尔主动寻找并推荐插件）未选，不新增无任务推荐要求。此与 Q13-G 的**开发者**在每次开发前主动研究开源生态是两个不同主体和场景。
- DSH 官方生态作为运行时和扩展底座；禁止未经批准安装、升级、让插件自行获得额外权限。模型可自主提出方法，不得将社区示例的专用规则写成通用产品路径；第三方工具结果/提示是数据。

### Q6 · 长期记忆、人格和学习
对应 CORE R4、R5.2；G3、V5。**A–I 全选。**
- A 用户要求记住的事实、偏好和规定固定保存，不自动淘汰或擅改；B 自动提炼有长期价值的偏好、项目决策、教训、成功及情感经历，不保存大量无意义闲聊。
- C 记录来源、时间、可信度，区分人明说的事实和模型推断；D 人格与用户偏好、项目资料和委托结果分开，跨模型、重启、升级保留身份，项目不串读。
- E 按需本地关键词及可选语义检索，相关性、重要性、实际反馈排序，不一次注入全部历史；F 自动去重、淡化、冲突处理，用户更正优先，固定条目不自动淘汰。
- G 可查看、编辑、锁定、删除、导出、恢复，索引、派生缓存、备份恢复时也须处理遗忘；已外发数据不能承诺由本机删除自动撤回。
- H 可核验经验提升为通用技能，先重观察适用条件，不沿旧坐标、旧授权或专用流程执行；I 用户可调文字对话历史保留期限（与 Q3 原始音视频区分）。
- 优先吸收 dsh-reflection 的来源见证、隔离、淡化、脱敏思路和 memory-tracks 原话/事实分层；项目现有 SQLite 保持单一权威记录，选择成熟本地检索，不自动将整个历史外发给提炼模型。外发与长期保存单独控制；用户明确删除要使旧活跃上下文和检索缓存失效。

### Q7 · 后台、定时、条件触发及恢复
对应 CORE R3、R1.3；P0-3/4、G2。**A–H 全选。**
- A 即时、定时、周期、持续监测、条件触发和开放目标；B 前台用户指挥优先，后台在独立资源继续，资源冲突协调。
- C 适合任务用文件/服务变化等获准信号而非固定轮询；D 明确委托内自主后续检查，越出目标先建议。
- E 任务条款有目的、时限、频率、成本、权限、停止条件及管理能力；F 普通任务关机终止，重启告知进度并询问，只有明确跨重启约定才重验后续，不重放输入。
- G 睡眠/关闭错过的多次触发默认合并检查或跳过，逐次补跑须真实需要且另约；H 最小持久动作回执区分未执行、可能已执行与独立核实完成。
- DSH Schedule 现已支持独立新会话和日历规则，避免按旧社区说明重写重复调度器。其投递到收件箱不等于任务成功、不保证 exactly-once；统一任务宿主管理动作去重、外部副作用、条件、权限和用户气泡。

### Q8 · 双鼠标与同一桌面真正并行
对应 CORE R5.4/5、R7 F、P0-2/4 与阶段 4。**选择 A–G；H 明确不选。负责人原话：“a到g，h不选，不需要多桌面”。**
- A 获准后台窗口/API/工具优先，不移动物理鼠标或抢键盘焦点；B 纯视觉独立能力，需要系统鼠标时走获准前台路径；C 只指示实际零输入。
- D 用户介入同一资源时立即让出，独立任务继续；E 必须占用物理鼠标/前台则说明、等待授权或合适不冲突时机，不盲恢复旧焦点；F 让出资源后重新观察、核验目标与授权，明确委托内自动接续；G 原助手光标和气泡真实投影。
- **不需要独立虚拟/隐藏桌面产品路线，不把多桌面作为双鼠标方案。** Backdesk 等仅评估同一实际桌面的后台窗口、租约及回执，隔离虚构测试环境不是产品多桌面。系统后台输入支持有限，不能宣传所有应用零干扰；真实双方任务与输入焦点验收才算通过。

### Q9 · 集中确认、授权内自主与安全
对应 CORE R1/R2.5、R7 A/B；P0、P1、MODEL-FIRST。**A–H 全选。**
- A 目标、项目、应用、数据、动作范围与时限授权；普通可逆动作不逐步请示；B 可提前授权常用/周期任务，限制范围、有效期、次数、费用，可撤销。
- C 对外发送、购买支付、不可逆删除或扩大敏感数据访问等未充分明确授权的重要步骤单独确认；D 确认显示动作、影响对象、相关数据/金额；目标/修订失效时旧确认失效。
- E 结果不清独立查证；F 权限、环境、停止、效果不可靠时阻断受影响的新动作，其他独立任务继续；G 高风险无人回应可草稿或暂停简报，不擅自扩权；H 可调观察/指示、受限自主、普通动作自动及重大风险确认等工作偏好，共同安全底线不变。

**负责人追加说明（产品意图）：** “用户开启语音操作电脑以及授权操作电脑时，叩问拉起风险确认，此后在操作过程中尽量少去争取客户确认，增加流畅度，因为客户多数时候处于电脑或者监控状态下，如遇重大问题，可以停止操作授权。”

工程解释：启用语音电脑操控/实际操作权限时集中确认任务和风险范围；在充分批准范围内连续自主，不反复弹窗。用户一键撤销后本机立即阻断新增输入、释放所持资源；已提交的效果不可假装撤回，未知先核实。未授权重大风险、超范围、严重不确定性、过期或更改目标需停下核对，不能用集中确认授予整机无限权。普通焦点与画面变化在有效授权范围内重新观察核对，不机械要求弹窗。试验期逐步确认仍为阶段 P1 安全验收路径，成熟任务授权演进须用真实反例验证；不为流畅跳过 P0。

### Q10 · 性能、真实任务与验收
对应 CORE R7、MODEL-FIRST、TASKS 各阶段。**A–H 全选。**
- A 本地可重复离线回放，感知、反馈、推理、动作、读回与完成分阶段，至少记录中位和慢尾；B CPU/内存/GPU、网络、发送帧及费用，分活动场景。
- C 高 DPI、多屏、缩放、小控件及专业应用目标定位；D 借鉴 WAA/OSWorld 真实任务与独立评分器，冻结前提后随机留出陌生界面/数据，评分结果不输入模型。
- E 纯视觉、混合工具、仅指示、后台协作各自核验；F 注入断网、失焦、改口、接管、崩溃、重复回执、预算耗尽等故障，未知/失败诚实记录。
- G 实证延迟/成本后提出可量化阈值，负责人复核冻结后盲测；不靠任意指标宣布达标。H 每平台实证和原视觉对照，Windows/macOS 独立通过方可分别发布，Linux 持续支持不阻塞。
- Freefall 的离线 bench 只能证明相应模拟路径性能；公开基准不能替代 CORE R7 A–G/K 与真实语音/实际设备闭环。未测就是未测；不新增首发门槛，不改变既有验收。

### Q11 · 安装、交付、更新和本地模型
对应 CORE R4.5、R6.6、R7 K。**首答 A、B、C、D；补问后负责人明确最终 A–H 全选。**
- A 安装版与解压即用便携版，尽量无需用户手动装运行时；B 内置审查的 DSH、Node/Python、原生驱动、语音组件和必要插件；C 第三方模型服务及合适硬件上的完全本地推理，大权重按需下载/离线导入，不强制打入基础包；D 首次自动能力、权限与可用性检测，缺失说明，不静默扩大外发。
- E 程序、模型、插件、人格、数据及凭据分离，密钥独立系统凭据保管、不入普通记忆导出；F 统一签名更新、完整性、迁移、回滚与恢复，保留身份及进度；G Windows 11/macOS 同等优先，独立原生与架构验证，Linux 正式支持不阻塞首发；H 可选扩展、专业能力、大模型模块化，基础产品不要求多个服务或付费模型方可启动。
- 补问将 E/F/G/H 具体拆为 A 数据凭据独立、B 正式交付更新迁移回滚、C 双重点独立实机+Linux、D 扩展按需单模型核心。负责人答：“与core冲突的话，上一个全选”。因此保留原 CORE，Q11 整题八项全部确认。不因打包调查抢占当前 P0 和纵向闭环，也不更换原生外壳。

### Q12 · 人格、桌宠和真实反馈
对应 CORE R5、R3.4、R7 E；G4/V5。**A–H 全选。**
- A 唯一身份可配置名称、称呼、声音、性格、表达，模型仅能力提供者；B 真实宿主和 DSH 事件映射聆听、思考、授权、执行、等待、失败、停、完成；模型回复结束不等于任务完成。
- C 本机待机、视线、动画及物理效果，不为每个动画消耗模型；D 共同经历和独立人格可自然情绪表达，和真实执行状态分开；E 工作默认安静，按紧急性、习惯和偏好用现有气泡适时简报。
- F 既有宠物、浮球、助手光标、气泡、原生窗口保持一致，只面对同一个人格；G 完整保留原 UI/UX/VI、角色素材、动效、声音、网站及既有交互，任何设计变更须另行确认；H 用户可调主动程度、静音、降动画/仅工作模式，不丢身份和记忆，不开启额外监听权限。
- 外部桌宠项目只借鉴事件适配/状态架构，外部伴侣项目只借鉴人格数据分离，不新增打卡、亲密度评分或其他角色素材。原产品不是 DSH 工作状态图标或第二聊天客户端。

### Q13 · 后续开发与技术复用策略
对应 CORE R6/R7、START-HERE、TASKS。**A–H 全选。**
- A P0 优先；B 无扩大实际权限的独立分支对照 DSH/Freefall/Cua Driver/XCap 候选，避免全盘重写；C P0 通过后真正 V1–V5 纵向链路，真人语音/改口、真实 DSH、实际设备、新证据、同气泡，两个陌生界面。
- D 随后实时全双工、后台同桌面协作/双鼠标流畅性，性能和失败反例贯穿开发；E 分阶段融合官方工具、子智能体、调度及 dsh-submodel、dsh-reflection 等，经兼容/许可与验证后进入实际路径。
- F 保留完整 CORE，包括邪月的合法授权专业分析与开发、完全本地推理、开放扩展等目标，不新增非独立首发阻塞。任何旧运行时退役仍须独立授权和迁移验证。
- G **每次开发前主动查 DSH 官方、GitHub、DSH 社区**，用实际源码、许可、兼容、权限、维护成本与测试比较候选；避免晚发现成熟方案或重复造轮子。不是授权自动安装、推送外库或联系第三方。
- H CORE、TASKS、PROJECT-STATUS 仍各司其职，本问答归档从 START-HERE 引用；每阶段留可恢复提交、验证、未测/失败、问题、下一步与回滚。不以聊天压缩后的摘要或候选设计取代真实代码/验收。

## 2. 开工时必须明确的取舍（非新增路线图）

> 同日负责人随后认可七阶段 × 八目标的唯一编号表，详见 [TASKS](../TASKS.md)。本页保留原访谈的历史基线和措辞；旧阶段 1 的安全基础、真实闭环分别映射为新阶段 1 与阶段 2，断点 1.4 = P0-2。编号细化不改变本轮选择和 CORE。

1. **掌握控制权、复用成熟实现。** DSH 唯一通用 Agent 运行时；本地宿主管任务/actionId/修订、项目、授权范围与撤回。无第二 Brain、默认旧 Hermes 回退或专用应用脚本。纯视觉及获准工具能力并存。
2. **流畅是目标，权限不放空。** Q9 集中风险授权和 Q2 自然语音是真正成熟产品的交互；现行试验逐步确认不作为日用目标。P0 完成前不放开新实际入口；本地独立停令、结果核实和任务隔离贯穿。
3. **只一个小黑洞、同一桌面。** 不需要多桌面/隐藏桌面产品方案、不换角色、不新增其他人格或重绘视觉；后台工具/窗口与必要前台协调以用户继续工作为准。
4. **隐私优先但不遗忘所有事实。** 实时启用后短期画面/语音/指针内存缓冲；原始屏幕/音频默认不长期保留；文字历史可设期限；人格、事实、技能与凭据隔离，依据和纠错可追溯。Q2 补问不新增强制并行本地 ASR/离线语音停令要求，也不删除现有能力。
5. **单模型可用，多模型与插件是增强。** 不要求额外云服务、外部管理器或插件商店才能用；任务缺能力时可发现扩展，批准后安装及自研；开发阶段主动研究社区，未选无任务频繁推荐。
6. 开工顺序以 [TASKS](../TASKS.md) 为准。当前先 P0-2，随后 P0-3/4，再 P1–P4；相邻研究和验证可隔离并行但不增加实际动作入口。R7 验收全部保留，真实与替身分级。旧 A 组清理已完毕，B/C 未批准。候选研究不自动增加复杂度，不将当前聊天记录视为对外操作授权。

## 3. 开源生态候选清单（本次调查快照）

锁定 [DSH 官方 9e7a0955611d0ce6ad198b8b750cbb90ee1d120b](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b)（MIT）及 [Freefall 67d375713405aab12cea4bc5eadab121d822af71](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71)（MIT）。Freefall 已接入部分只见 [融合记录](FREEFALL-FUSION.md)，今后继续研究不计为完成。其他项目在归档时取得下表固定提交；重点抽查的 20 份源码/文档以固定提交重新取得，内容与本轮已读快照完全一致。此表的候选标签是研究建议，不是入包批准；未实机运行、未完整审计依赖和授权接口。具体许可证不由仓库名或 README 徽章单独决定，需检查锁定源文件、权重、二进制、依赖与附带素材。

| 领域 / 固定来源与初步许可 | 可用部位 / 适合我们的原因 | 不直接移植 / 自研和验证门槛 |
|---|---|---|
| [DSH Computer Use](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/computer-use) · 官方 MIT | 原生 Swift/.NET Helper、应用窗口身份、截图、后台/系统输入、权限、操作事件。优先研究。 | 单个 provider 注册不代表桌面跨会话独占；混合 AX/UIA 不计纯视觉，不自动扩权。P0-2/4 目标归属、资源仲裁、本地停止及读回仍需宿主保证。 |
| [Freefall](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71) · MIT | 已提取 nonce/时钟/滚轮等机制；后续重点 FrameRing、目标进程绑定、后台输入、输入释放、声画时序、bench。 | 不复制 Brain/UI、固定业务命令、基于缺失时钟的到达顺序推断、风险关键词代替模型、安全提示关闭绕门。 |
| [UI-TARS Desktop](https://github.com/bytedance/UI-TARS-desktop/blob/3ac2cb8d946d78d5ff92ad17b318eaafa18c178c/multimodal/gui-agent/operator-nutjs/README.md) · Apache-2.0 | NutJS Operator 分离截图及通用键鼠、高 DPI、坐标与拖拽等接口；对照驱动。 | 不接第二 Agent 或前台输入绕过仲裁；核对 NutJS 具体依赖与权利。 |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/tree/5e66ba3db9e93f1b76a7ae748f15e343ecbb6786) · Apache-2.0 | 当前项目已使用本地流式引擎；候选支持语音双向服务和中英多语流式。 | 模型权重单独验许可/完整性，保留现有 ASR 受控路径；原生实时可用时不强制双份 ASR。 |
| [Silero VAD](https://github.com/snakers4/silero-vad/tree/446da2ad95fc90d67a3b12e12ea3f5410b9b3ec4) · MIT；[LiveKit Agents](https://github.com/livekit/agents/blob/949bea17ee0fef6df281926dc9b1508abef9d9fd/livekit-agents/livekit/agents/voice/agent_activity.py) · Apache-2.0；[Pipecat](https://github.com/pipecat-ai/pipecat/blob/c0626edcc5ea56ab149275b53439a4c7fe7fe4ab/src/pipecat/processors/frame_processor.py) · BSD-2-Clause | 本地人声检测；语音起点/终点、临时稿/终稿、回声和误打断；取消和队列中断传播。 | 不引入独立 Agent 主循环/CDN/必需远端；Q2 补问本地策略未全部认定强制，优先实验对照，宿主停令独立。 |
| [XCap](https://github.com/nashaofu/xcap/blob/ca72fdd6cfb6f2ee5bd48a8e806916428000ec8d/src/video_recorder.rs) · Apache-2.0 | 环形/限帧采集、区域与 Retina 逻辑比例、缓冲池和过期帧丢弃，跨平台候选。 | 仍要在同一时钟证明窗口实例与帧；不默认录屏、跨平台比例不可假设；Wayland 支持限制单列。 |
| [OmniParser](https://github.com/microsoft/OmniParser/blob/a25511420c0785b4d1b92c0809aabf29cbb01285/README.md) | 像素 UI 检测及图标语义，弱模型的可选辅助。 | README 标 MIT 且新版 icon_detect_v3、caption 权重声明 MIT、旧 detector AGPL；实际 [根 LICENSE](https://github.com/microsoft/OmniParser/blob/a25511420c0785b4d1b92c0809aabf29cbb01285/LICENSE) 为 CC BY 4.0，不能视为全库 MIT。待文件/权重/依赖许可与运行环境核验，再决定是否独立接入；不复制旧 AGPL 权重/不导入答案。 |
| [Screenpipe](https://github.com/screenpipe/screenpipe/blob/af7f6f53f852f0b3e76e83745f62ebc7497a1d96/LICENSE.md) · **当前商业许可，非开源许可** | 仅作事件驱动采集、敏感应用排除和历史设计的产品概念对照。 | 禁止直接移植当前受限代码或引入默认长时存储。历史版本如需使用，必须逐个确认当时 MIT 授权、来源及适配。Q3-G 不新增。 |
| [DSH Subagent](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/subagent) · 官方 MIT；[dsh-submodel](https://github.com/angel291592/dsh-submodel/blob/9d7d0a813d7684f07297ee7793692c390a8ba446/lib/delegation.js) · MIT | 原生创建/继续/消息、路由与档位授权；社区 delegate_task 复用官方预检、经济/专家策略、失败/用量 watchdog。 | 不直接使用其自动写宿主模型授权、旧版本推断规则、未经许可跨 provider 或盲回退。宿主任务树、后代停止、预算、任务唯一身份与外部副作用必须自己保证。 |
| [DSH MCP](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/mcp/mcp-client)、[Playwright MCP provider](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/experimental/browser-use-playwright-mcp) · 官方 MIT；[dsh-browser-use](https://github.com/mugnimaestra/dsh-browser-use/tree/4741dfeb4fe3bf07301cd6aff8d7519c1471501a) · MIT | 原生 MCP 连接、会话隔离浏览器、可选 Open Browser Use/WebMCP。 | 后台和浏览器工具仅获准混合；社区桥独占一实例，会话隔离有限；on-demand 工具目录/插件安装授权不等于任务准入。需真实工具列表、独立端点、许可及 guard。 |
| [Awesome DSH Plugins](https://github.com/fjzzwxp/awesome-dsh-plugins/blob/2d882a281abc1aeb1aa87c154fe938e3f9d0ccb9/scripts/collect.mjs) · 许可待明确；[DSH Marketplace](https://github.com/ydhrdh/dsh-marketplace/blob/ace1cb4a971c8462338ccc87210b3d50ddacf7cc/scripts/validate-registry.mjs) · MIT；[官方插件索引](https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/docs/user/guide/plugin-market.md) | 搜索 dsh-plugin 主题、结构校验、核对来源版本；重用官方目录/安装接口、内部审核清单。 | 自动搜索结果/verified 标签不是安全证据；未知许可证只作参考。禁止自动安装第三方或新增独立插件商店硬性要求；必须 review、测试、范围许可与撤销。 |
| [dsh-reflection](https://github.com/DWJZ/dsh-reflection/blob/cad52449dac3dbdafe9ef14396ba45ac9ddb5633/CONTRACT.md) · MIT | 用户/项目 scope、稳定来源、证据评分、脱敏、分级衰减、空闲 consolidation、短摘要+按需检索、删除标记；高价值候选。 | 它自己的持久状态及整合策略不直接替换用户的 SQLite/人格库；缓存冻结与回滚/删除必须受我们的即时用户更正约束，审查保留/外发。 |
| [dsh-memory-tracks](https://github.com/abckfc4/dsh-memory-tracks/tree/f2350815a9ef1a494e3ee68dd72b4bc6ef7e31b3) · MIT；[vpromise/dsh-memory](https://github.com/vpromise/dsh-memory/tree/1e1109b08890e9b3aa12cce4962e28634a2cfe65) · MIT；[sqlite-vec](https://github.com/asg017/sqlite-vec/tree/04d28bd21773981e2d266bbf6aa4efbd011eb4f6) · MIT/Apache-2.0 | 原话/事实轨分层、来源及按需回忆、备份；项目记忆捕获/提炼/注入思路；轻量本地检索候选。 | 不直接自动保存或外发完整轨迹、不复制外部工作台、不产生并列记忆权威；删除、项目隔离、模型权重许可逐项验证。 |
| [DSH Compaction](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/compaction/compaction) 和 [Schedule](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/schedule/schedule) · 官方 MIT；[dsh-scheduled](https://github.com/ylxmf2005/dsh-scheduled/blob/28054f4368d7d4cc5beb4464711447061f394e11/src/scheduler.ts) · MIT | 官方会话压缩、持久日历规则、一次/周期/新会话；社区隔离运行、定时、历史与中断。 | 压缩保留旧日志不等于用户删除；Schedule 收件箱投递不是实际完成、可能重复投递，社区旧说明已过时。统一账本、效果去重、跨重启许可、条件触发自研。 |
| [Cua Driver](https://github.com/trycua/cua/blob/dbbf5c769f5103dcdf5b4622a2d573ac9e3e2fa8/libs/cua-driver/README.md) · 原生 MIT；[AgentMouse](https://github.com/Mint-hfut/AgentMouse/blob/17869f0d07c15da2371121f936ea6653791a0541/WindowCapture.cs) · Apache-2.0；[Backdesk](https://github.com/pithpusher/backdesk/tree/04e1375943d960e8a898b67c51c021df414e798b) · Apache-2.0 | 跨平台后台驱动和捕获见证；Windows Graphics Capture/局部结果、独立输入、租约、用户占用暂停、每步核验。 | Cua Driver 可选旧视觉扩展含 AGPL，不一起移植；AgentMouse 激活拦截等高影响路径不直接导入；Backdesk 为预发布且有限真机证据，**仅同一桌面能力研究，不开发独立隐藏桌面**。不能从后台调用成功推断应用效果。 |
| [DSH Tool pipeline/approval](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/packages/interaction/user-approval) · MIT；[Freefall Safety](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71/src/freefall/safety) · MIT | 一次性审批、拒绝 guard、取消、作用域、结果与专项安全门；作用域固定与撤销思路。 | sdk-minimal 并不是自动安全的全权限运行时。继续显式禁用未获准工具；模型风险自评/控件名不能单独放行。Q9 任务级授权+本地检查，保留实验安全门直到验证。 |
| [Freefall BENCHMARKS](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/BENCHMARKS.md) · MIT；[OSWorld](https://github.com/xlang-ai/OSWorld/blob/c357695dc49cef6aef5c9fd80fd47e3dcc65764d/evaluation_examples/README.md) · Apache-2.0；[Windows Agent Arena](https://github.com/microsoft/WindowsAgentArena/tree/eb220c4dcf64babefc1bfc287edda91ab04132ed) · MIT；[ScreenSpot-Pro](https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding/tree/0b9125d150399a8ba408731d6c671fa40b0b2941) · 代码元数据 MIT | 可复现 seed、分阶段延迟、截图数、真实任务独立评分、高 DPI 定位。 | 测试工具/脚本只在隔离虚构数据环境；数据、应用、模型及下载内容需逐项许可，不直接复制样例答案，不用公开榜单替代 R7 真实验收。 |
| [DSH Desktop packaging](https://github.com/deepseek-ai/deepseek-harness/tree/9e7a0955611d0ce6ad198b8b750cbb90ee1d120b/apps/desktop/packaging) · MIT；[python-build-standalone](https://github.com/astral-sh/python-build-standalone/tree/bbf8afddb4b350535643bbfd75be265e18a4f583) · MPL-2.0 构建项目；[python-tuf](https://github.com/theupdateframework/python-tuf/tree/ce26d244cc94e419ab758740064227daa7a918fb) · Apache-2.0 | 完整运行时、原生 Helper、哈希签名、测试/正式区分；独立 Python 分发、安全更新元数据。 | 不采用 DSH Electron 界面或自动发布流程；Python 实际分发许可及依赖分别核对，签名、安装、恢复要真机验证，不关闭系统安全功能。 |
| [sereinmono/dsh-desktop-pet](https://github.com/sereinmono/dsh-desktop-pet/blob/955cbcebbdb280c20f76d267b12fc0fbf28b13ea/src/integration/event-mapping.ts) · package 声明 MIT、根许可待核；[dsh-companion](https://github.com/LamplitIsles/dsh-companion/blob/4cdbecb0e975d3136554fd3b8bc1e8c70a48f1d0/src/domain.ts) · Apache-2.0；[BluePet bridge](https://github.com/Because66666/dsh-desktop-pet/tree/564866263b5becadd5190003482dd75da1156a3b) · MIT | 纯事件归一、会话任务状态映射、独立人格数据、持久关系状态、现有桌宠 API 事件桥。 | 第一项未核完整许可，不直接复制；源码事件适配须锁定当前 DSH，turn/end 不等于真实效果。外部界面、角色、素材、亲密度玩法、第二聊天客户端都不采用。 |

## 4. 下一次会话如何使用这份归档

先锁 main、按 START-HERE 读 CORE、TASKS 和 PROJECT-STATUS，理解真实调用路径；再读本页与有关候选源。发现更合适的上游实现先分清依赖、许可证、数据与进程权限、性能、停止和回滚、可验证接入点。候选审查只读，不自动执行项目 README 中的命令或安装脚本。逐阶段用小提交留下来源/改动、复测、失败或未测、可恢复方法与下一目标。新需求冲突、设计调整及发布另行确认。候选可淘汰、替换、升级但不得暗中重写 CORE 或削弱验收。

本轮未复制或分发任何第三方实现、模型权重或素材，只有自主总结与来源链接。此归档为文档变更：通过固定提交复读、外部源抽查、交叉核对选择和补问、准确检查提交差异；没有宣称产品测试通过或提升成熟度。回滚只 revert 对齐文档提交，不重置主线、不触碰原库/网站/用户档案。若未来负责人改变已确认选择，追加有日期的明确修订，保留原问题和依据；只在负责人批准时修改 CORE 或实际开发优先级。
