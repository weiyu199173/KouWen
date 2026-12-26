# 旗舰版目标架构

[产品契约](CORE.md)定义体验，[主线实证状态](docs/PROJECT-STATUS.md)记录实际实现与缺口，[固定提交审计](docs/FLAGSHIP-AUDIT.md)为历史证据。负责人已确认设计方向。以下模块、事件名、接口和状态是目标设计，实际 API 以对应提交的代码为准。保留原有 UI、UX、VI、全部视觉效果和交互，见[视觉基准](docs/DSH.md)。

**2026-12-26 19:16 架构裁决：** 叩问是独立个人助理、唯一的连续身份、任务/授权/记忆权威，不绑定 DSH 进程或 Session。DSH 是首选完整执行平台和可选已配置模型能力；Freefall/Cua 是同一助理的可插拔能力。现有本机 Host、Assistant、delegation/SQLite 与真实受信能力接口优先复用；实施、证据与回退见[独立叩问架构交接](docs/INDEPENDENT-DOT-ARCHITECTURE-20261226.md)。这里只更新目标架构，不宣称当前独立运行已实现。

## 一次委托如何贯穿产品

1. **桌宠入口**。复用 desktop/pet/web/bridge.js、desktop/host.py、原生 overlay。语音、文字、指向归于同一会话。小黑洞呈现当前状态和指向；按 [CORE R5 的2026-12-24交互对齐](docs/PET-INTERACTION-ALIGNMENT-20261224.md)，默认仅球，按需快捷、短输入、独立任务/详情/设置、风险确认；后台以同轨轻量简报呈现真实状态。三泡投影及本窗有限观察不是任务账本，不能替代真正的多任务、持久历史或权限管理。实际实现与验收见 PROJECT-STATUS。人格、项目和用户偏好独立于模型进程。 按负责人05:05–05:06交互修订，授权和简报仍在原球，任务入口打开清晰不透明工作台；对于选择 DSH 执行的工作，优先复用官方DSH既有工作台、直接显示同一真实任务绑定的官方执行会话，非重写同类布局。官方完整工作台/profile、插件和后续官方升级保留，主题皮肤仅可选适配，不维护重复删减UI或官方fork。原SDK真实路径保留；官方UI与当前运行时接入须真实证明，共用原任务及权限，只展示已获准数据；界面不提供第二任务权威或第二Agent。
2. **感知**。复用 desktop/voice、timeline、dsh_visual 的采集与时钟。本机轻量唤醒、维护获准的短期帧/语音/指针/焦点及有界发送；普通模式优先云端分段识别和连续变化选帧（DeepSeek 单Key为第一实证路线），允许独立本地识别选项；下一版本 Live 模式支持真实原生流式音视频（本版只落地普通云端模式，保共用接口）。两者共用宿主输入最终语段、当前身份/代次和任务权威，暂稿仅显示或准备，禁止直接触发动作。切换重新检查接收方/发送范围/预算及旧流清退，不静默降级或重复执行。旧帧可解释指代，提交动作须重看当前目标；没有可用可信硬件时钟不推定跨唤醒界限。
3. **独立叩问任务与上下文宿主**。复用原 Host/Assistant 的连续身份、真实会话上下文、调度回执、原 delegation/SQLite 与控制检查，负责委托范围、优先级、代次、期限、实际副作用及持久化。一个独立用户目标对应一个任务树，普通交流、补充、改口、新目标由模型在真实上下文和当前任务中理解；模型请求 ID 和 DSH Session 均不可充当叩问身份或总任务身份。执行器失效不意味着叩问对话退出。
4. **独立叩问认知与能力编排**。优先复用原 Assistant/Host 的对话与委托授权；选定且实际获准的模型基于叩问最少必要上下文直答、澄清、提出委托/续接/修订或计划。模型不是第二个人格或权限主体。优先利用完整已配置 DSH Desktop 的成熟 SessionController、实际原模型/Agent preset/ToolRuntime/子智能体/工作台执行被委托工作，同时保非 DSH 或未来 provider 通道。原官方 alpha.2 有无 Session 的模型调用接缝：`ctx.agentDefaultModel.currentSelection()` → `ctx.llm.prepareCall(selection,signal)` → `prepared.stream({...prepared.config,messages,signal})`，可作为独立叩问可选 provider adapter，复用原配置不复制 Key；只有真实获准任务需要 DSH 执行时才关联其 Session。此为待实现适配，不把公开接口等同已验。子任务只获得必要上下文、父授权子集和原实际预算/资源边界。唯一叩问主智能体处理任务冲突、核实与汇报。三端完整电脑操作属于叩问自身的 Freefall + CUA 能力，以 Freefall成熟操作能力为核心，融合 CUA/适用原生适配、NOCA等底层借鉴；不是委托 DSH 才能电脑操控，不按平台分为 DSH 主控和 Freefall 补充。不启用第二个个人助理、Freefall 独立 Brain、无关自动 Session 或全量权限透传。
5. **执行与验证**。视觉路径只投递受限键鼠，工具路径只调用具名、获准的文件或服务能力。工具不可偷用前台输入。由统一宿主核对资源与目标，提交前再查停止和代次，动作后分别用新帧或独立读回。用户要求只指示时仅更新光标。证据不一致转未知并查证。
6. **记忆与反馈**。把经核实的结果、用户明确纠正和有来源的经验分开保存。生成可核对的简报，逐项说明完成、未知、阻碍与下一步。模型断开也能查看本地任务记录，不虚构进度。

## 接口草案

事件公共字段为 `eventId, taskId, parentId?, revision, sequence, source, observedMono, receivedMono, clockId, projectId`。按任务和代次去重，单调时钟只在同一时钟域比较。重启后重建时间基准并重验期限。事件只携带最少引用，不把密钥、整段录音或模型内部推理写入普通日志。

| 生产者 → 消费者 | 操作与事件 | 核对点 |
|---|---|---|
| 桌宠/语音 → 宿主 | submit、revise、stop → intent.partial / final / revoked | utteranceId、修订、语音区间、目标、限制。部分语音可先暂停，含糊指代不得提交 |
| 感知 → 宿主 | observe → frame.ready / lost | frameId、目标身份、尺寸、缩放、焦点、指针、有效期，原始数据仅按授权取用 |
| 独立宿主 → 已选模型 / DSH 或其他能力 | understand / plan / delegate → proposal.ready / wait / clarify / finish | 原宿主 conversation/task/revision、当前能力与授权；模型提议无执行权。只有实际委托才建立相应执行引用，DSH Session 为私有执行关联。解析完整后才交执行，后续规划可并行 |
| 主智能体 → 子任务 | delegate / cancel → child.progress / result | 任务范围、资源上限、截止时间、证据引用，终止向下传播 |
| 宿主 → 驱动或工具 | prepare / commit / release → effect.submitted / rejected / unknown | actionId、输入租约或资源、目标版本、幂等键、期限。提交前持久化意图 |
| 核验 → 宿主 | verify → effect.verified / mismatch / unknown | 新证据、动作编号、实际结果、可否重试。普通成功返回值不能单独定案 |
| 宿主 → 桌宠及记忆 | project / remember → task.brief / memory.changed | 当前控制、授权及结果必须绑定自身代次；过去已观察或已提交的事实只按原任务/修订独立展示或记待查，禁止覆盖新任务或继承授权 |

## 状态与竞争

- 正常路径为 已委托 → 观察 → 规划 → 提议 → 校验 → 提交中 → 读回 → 已核实 → 下一轮或完成。等待、澄清、预算不足都让出冲突资源。失败先分析再决定重试、改计划或请求协助。
- 本地停令、改口或接管先阻断新提交、递增代次、释放相应按键，再废弃迟到提议。不能把“停止已请求”当成“已停止”。中断落在提交边界时进入未知，先对照真实结果，禁止盲重放。

- 07:07–07:12 的实际操控生命周期与语音源分离：一次明确许可后仅本地唤醒待命，获准操作活动延续到真实任务结束/停止，顶部原黑洞高亮随真实任务身份/修订/权限而变。临时静音只关闭当前采集代次，授权与已接纳操作保持；恢复需本人操作、新代次和旧源释放；停止操作只撤当前任务，退出才关麦撤本次语音授权。静音任务结束后不得自动收音，独立小状态条固定、不随浮球移动。此为目标设计而非当前能力；普通只读单源序列不替代严格ADC和跨模态ClockMap，NOCA 候选仅作原执行/核验组件参考（[固定评估](docs/NOCA-REUSE-ASSESSMENT-20261224.md)），不引入第二宿主或降低确认边界。
- 人手操作与智能体意图先分离。按指示、工具、协调输入或平台独立输入选择路径。一个冲突资源一次一个持有者。人在打字时不得抢焦点，独立工具可继续。后台紧急冲突按 R1.3 处理。
- 关机只持久化事实、未决回执和委托条款。启动先对账，普通未完任务等询问，显式跨重启任务重新核对期限、权限、资源与画面。禁止恢复旧租约。

## 数据、扩展与交付

| 建议记录 | 数据与生命周期 |
|---|---|
| Task / Delegation | 所有者、项目、父任务、原目标、模式限制、期限、跨重启条款、优先级、预算和代次。状态变化带版本核对 |
| Effect / Evidence | 意图、提交阶段、外部结果、证据来源、核验状态、去重键。诊断元数据与原始内容分离 |
| Memory / Identity | 类型、作用域、来源、用户固定、重要程度、替代关系、撤销记录。明确更正使旧检索缓存和旧会话失效。导出排除凭据，删除覆盖索引与派生副本，备份恢复检查已删除项 |
| Skill / Extension | 适用条件、方法、验证、来源、版本、权限、依赖、撤销路径。插件代码和经验分开管理。永久自改需测试、用户批准、可回滚 |
| Provider / Runtime | 能力探测、私有 executionRef、实际 owner/请求/回执、图像与流限制、费用、发送范围、凭据引用。凭据保存在系统凭据服务。缺少能力时提示差异，不静默扩大发送范围 |

Windows 11、macOS、Linux 均为正式目标，分别实机完成原 R7；当前 Linux 优先测试仅出于现有环境。按平台维护运行时与依赖清单。内置 Node、锁版 DSH、宿主、原生驱动、语音组件、桌宠资源与必要插件。安装和便携两种布局共用一份版本清单。程序与用户数据分开，先校验签名与完整性、备份、试迁移、自检，再切换版本。中断可退回旧程序和匹配的数据版本。原生插件是否同进程由实际加载路径决定，不能根据包名断言。上游版本、必要补丁、许可与移除条件见[DSH 规则](docs/DSH.md)。

## 迁移前的监督实验记录（旧执行绑定已撤下）

[M 轮接入](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/SUPERVISED-HERMES.md)采用会话授权。切换前台窗口只更新目标证据，停止、过期或超出范围才需重新授权。桌宠的显式请求与可选邪月插件复用同一 Hermes 服务。

本节仅记录迁移前的设计与证据；现行实现见 [主线实证状态](docs/PROJECT-STATUS.md)，开发顺序见 [TASKS](TASKS.md)。[旧核心路线图](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/CORE-ROADMAP.md) 仅作历史对照。

| 责任 | 代码入口 | 并行开发边界 |
| --- | --- | --- |
| 窗口观察和回看 | desktop/pet/web/timeline.js、desktop/timeline.py | 浏览器保留画面和指针，宿主提供事件。共享序号只标记一次共享，不能替代系统控件 ID。 |
| 采音与转写 | desktop/voice/mic.py、controller.py、local_asr.py | 部分稿可能修订，整句起点不能当作词级时间。 |
| 桌宠和对话 | desktop/pet/web/pet.js、desktop/host.py | 保留文字入口、用户确认、状态反馈及接管。 |
| 智能体与记忆 | desktop/assistant/runtime.py、session.py | 区分本地记忆与外部模型接口，Hermes 网关与插件见[接入说明](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/SUPERVISED-HERMES.md)。 |
| 系统执行 | desktop/execution/ | 授权、停止、目标再校验和回执由宿主及执行器处理，观察结果不能直接驱动写入。 |
| Hermes 专业工具 · 邪月 | desktop/assistant/xieyue_source.py | 遵循[现有静态来源边界](desktop/assistant/XIEYUE-SOURCE.md)，独立于桌面执行链。 |

[迁移前状态](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/CORE-STATUS.md)曾区分正式入口与独立试验。时间轴传递首尾有声帧的单调微秒，共享画面、共享指针留在观察页。独立的内置订单试验区通过 /api/order-demo 将列表内相对坐标、可见行号、矩形和布局版本提交给本机 desktop/grounding/order_demo.py，调用 controls.candidates。只返回版本与编号。外部窗口尚无控件提供方。主控先检查坐标系、时间单位、版本与撤权语义，再安排联合回放和宿主接入。任何单项通过都不能证明真实跨应用操作可用。
