# Freefall 提取与 DSH 融合记录

> **2026-12-26 新采用方式：** 原提取锁及下列历史实证保留。完整 Freefall HEAD 已在 `upstreams/` 以 [精确 Gitlink](../upstreams/README.md) 保留，官方原 Linux PipeWire 库已按 Cargo.lock 真实编译、API 类型验证；实际物理窗口归属、源时钟与已知停止仍缺，不表示真实采集已启用。原 BoundScreen 源失效旧帧退役修复见 [实际工程记录](experiments/PREP-FREEFALL-BOUND-SOURCE-TERMINAL-20261226.md)（以[最新恢复卡](CURRENT-UPSTREAM-HANDOFF-20261226.md)的联合证据为准）。

> 本页保留独立 Freefall 融合证据。2026-12-24 实际评估的 [NVIDIA NOCA](NOCA-REUSE-ASSESSMENT-20261224.md) 同样按窄片缺口加入融合线；两者各固定原版本和许可，不把来源评估、预拼或旧模型运行时直接当已实现功能。

## 边界与基线

- KouWen 基线：`8177682c1a06b52df408f05aa280922cfac941c1`，仅在公开 KouWen 开发。原 xukong-kouwen 只读。
- 上游固定版本：[Freefall 67d375713405aab12cea4bc5eadab121d822af71](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71)，[原 MIT 声明](licenses/Freefall-MIT.txt)。
- 以 [CORE](../CORE.md) 与 [任务](../TASKS.md) 为准，提取通用组件而非整套 Brain/界面。DSH 是唯一主智能体，不让第二运行时或已知应用脚本代替模型判断。不扩大权限；不改桌宠视觉；纯视觉与混合工具分开验收。

## 第 1 个接点：V1 请求、回执与档案隔离

| 原问题 | 复用或改编 | 产品接入 |
| --- | --- | --- |
| 同一私有请求编号可再次进入 DSH；畸形 envelope 也可能调用模型 | Freefall [SeenCommands](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallCore/SeenCommands.swift) 同会话去重；改为固定 4096 上限、满即退役而不遗忘旧编号，不把编号当授权 | `packages/xk-agent/pet.ts`，文字和视觉真实 stdin 入口在 SDK 调用前拒绝重复/非法请求。Python `desktop/assistant/dsh.py` 还拒绝重复 JSON 字段以及额外字段的建议回执 |
| 同路径新档案碰巧使用相同编号，旧桌宠可能误停新任务；恢复旧备份会再现相同 nonce | 参考 Freefall [ProcessIdentity](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallClient/ProcessIdentity%2BDarwin.swift) 的归属绑定与用时复核；复用本项目 Assistant 文件实例身份及私有 nonce | `desktop/assistant/visual_progress.py`：绑定实际打开的档案，在写连接前、事务内及提交前复核，变更则回滚；迟到进度及恢复副本不沿用旧运行。停令零等待，结果未知仍需复核 |

- 对应 CORE R1/R2、TASKS V1 的组件缺口；已增加真正 Host/stdio/Node、SQLite 隔离测试，旧代码的重复请求、异常字段、跨档案/备份恢复等反例先失败，修复后通过。
- Root 云端 Linux / Python 3.12.16 / Node 24.24.0 复测：`python3 -m unittest desktop.assistant.test_dsh_feedback desktop.test_visual_progress desktop.assistant.test_dsh desktop.dsh_visual.test_loop` 共 57 项，56 通过、1 跳过（隔离 X11）。锁定依赖按 `npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/kouwen-npm-cache-8177682` 安装；`npm test` 8/8（含 TypeScript 检查与真实 DSH SDK + 本地回环模拟服务）。模拟服务不是云端模型。初次默认 npm 缓存目录不可写导致安装不完整，切换可写缓存后完整通过，未改锁文件。
- 边界：去重只覆盖同一个本机 worker 的完整请求，不等于跨重启 actionId 幂等；未调用真实服务或真实用户设备。档案身份遵循已有文件标识，未声称检测同一文件的原地内容回滚或极端 ABA 竞态。停止请求不能撤销已发送的输入。语音草稿仍必须手动确认后发送。

第一个接点已合入 [4d681e5312e86fb14494742321fa167e35e5ea1d](https://github.com/weiyu199173/KouWen/commit/4d681e5312e86fb14494742321fa167e35e5ea1d)。

## 第 2 个接点：读回时序与原生滚轮协同

| 对应任务 | 原缺口与实际接线 | Freefall 来源 / 改编边界 |
| --- | --- | --- |
| V2/V4 | `desktop/control/loop.py` 以前只核对新帧不早于最初截图，可能把投递前采集、投递后才返回的旧帧作为新证据。现在同步执行器返回后立即取主机单调时钟上界，`readback.py` 要求同钟域且严格晚于该边界；缺失时间、异钟域、等时刻、倒序和过期帧进入未知，不再请求模型。这也限制未知投递后的本地复核。 | [capture/ring.py:shows_after](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/src/freefall/capture/ring.py#L159-L163) 的捕获/投递时钟区分。此次不借网络到达顺序兜底，不以像素变化当作结果成功。 |
| V2 / DSH 传递 | `desktop/dsh_visual/__init__.py` 在缩小图像时保持帧的时钟来源；直接视觉 DSH 请求也会拒绝时间来源不明、类型非法或异钟域的帧。在本地校验失败时不启动模型请求。 | 保留观察证据来源的通用思路；不增加帧上传范围或 AX 查找。 |
| R3 | `desktop/dsh_visual/native.py` 之前拒绝模型已能提出的 `scroll_up/down`。现在只将一个经校验的目标点与单刻度滚轮投递给本机 Windows 或 macOS 适配器；仍用原来的焦点、实例、像素、权限、停令及逐步确认门槛。Windows 单次绝对定位+垂直 wheel 批次，检查夹限与实际窗口命中；macOS Quartz 单行 wheel。部分投递按未知处理，不补发、不替代为点击/组合键。 | [macOS EventPoster.swift](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallClient/EventPoster.swift) 与 [Windows keys.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/windows/src/keys.rs)、[win/input.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/windows/src/win/input.rs) 的系统滚轮机制；不启用后台消息、AX 或新授权通道。不证明双鼠标。 |

### 复现与验收范围

- 基线四种采集时序（旧截图同刻、之后但投递前、投递中、同返回时间）都会错误进入第二次规划；改后四种均阻断。正向新帧只允许重新规划，不报成功。原测试替身改为与实际采集时间一致，保留原有权限、焦点、停止和未核实断言。
- 基线原生滚轮被拒绝；候选在假驱动中只提交一次，画面不变仍为未核实。新增跨组件反例：滚动已提交且图像变化，但读回携带旧采集时刻，必须只提交一次、不再请求模型、不给成功回执。
- 缩略图保留原帧时间域和采集时刻；直接视觉 DSH 入口对异钟域和未知时间的三个反例拒绝模型请求。
- 原生 Windows/macOS 实际调用只用函数/驱动替身验证参数及零投递；未使用真实设备或物理键鼠，未测系统滚动方向设置、多屏、输入竞争、真实焦点、实机新画面和真实云端模型。同步驱动返回后的采样界限故意保守，可能舍弃发生在驱动返回前的有效图像；宁可未知，不伪造因果。
- 联合回归：`python3 -m unittest desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_visual_progress desktop.dsh_visual.test_loop desktop.dsh_visual.test_platforms desktop.dsh_visual.test_scroll` 共 127 项，124 通过、3 跳过（2 项本地语音模型、1 项隔离 X11）。包含真实 DSH SDK 与模拟本地服务，不调用真实云模型。
- Linux 全控制回归 167 项（160 通过、6 跳过、1 环境错误）；错误为既有 `test_cli_isolates_credentials_before_capture` 在本云端 AF_UNIX socket 被 EPERM 拒绝，原基线独立复现。只在另一次测试运行里替换虚构租约（未改生产或测试内容）后该项通过。此不等于已验证真 X11。
- UI 保持原逻辑：Node 146 个桌宠测试全过；官网静态 12 项全过。Node/DSH SDK 锁定回环 8/8 已在第 1 接点验证。
- 本次仅为组件与隔离/回环验证。下一步仍需从小黑洞入口统一任务及语音修订/权限，把真实视觉操作结果与记忆、气泡接在一起。回滚只回退本库对应提交，不触碰原档案或已发送动作。

## 第 2 个接点结束时的下一步（历史记录，已由第 3 个接点部分实施）
- V1 尚须由宿主统一语音、文字、视觉的长期 taskId/修订、限制与原话；接着按 V2–V5 贯通 DSH 真实任务。不得用若干组件测试宣称旗舰完成或双鼠标通过。
- 回滚：只回退 KouWen 此接点的提交，不触碰原始库或用户档案；软件回退不能撤销外部已发生的副作用。

## 第 3 个接点：同一 DSH 委托的身份和修订

基线 `66b9671fda3323da4d68f0a4038efb1c57cf4066`，合入 [7286498](https://github.com/weiyu199173/KouWen/commit/72864982003bdaa9c146e884a8183ad494ad661d)。在前两个接点的去重、档案见证、同钟域新帧与本地停令之上，把文字、经确认的听写、显式关联看屏统一为宿主任务身份，而非把 SDK 会话或视觉运行编号冒充任务号。参考 Freefall 固定版本的归属检查、逐请求撤销和过期输入保护，自研产品任务生命周期；没有提取 Freefall Brain、预设业务流程或界面。

- `desktop/assistant/delegation.py` 在同一用户私有档案维护一个前台 DSH 委托槽，区别 taskId、revision、项目、请求 nonce、原始目标/来源和当前修订/来源。原文及当前目标只为可核对接续保存在本机槽中，不作为自动长期记忆或授权；新任务替换，停止的持久回执清除正文。旧代次用同一实际档案文件身份和项目进度版本核验。另一处同项目进度变更会使旧委托失效；其他项目不影响。没有通用任务树、多任务账本或全历史修订日志。
- 声音起点的本地暂停与最终确认分离，部分稿不交模型、不操作。修订以原任务号递增代次；旧提议、旧确认、迟到终稿和旧的停止请求不能借当前身份执行。逐代次本地否决标记先于数据库写锁，若本机记录争用，旧版本仍失效，失败不当作停止已确认。已跨入驱动边界的效果可能发生，必须核实，禁止重放。
- 私有 DSH 请求/回执带宿主 taskId 与 revision，和每请求 nonce 一起核对；本机身份字段不进入模型提示。不同任务或修订不继承旧 SDK 会话；同一未被看屏占用的文字会话可连续问答。改口使用原始目标作为不再有效的上下文、当前修订作为新的用户目标，不恢复旧授权或模型答案。
- 看屏独立进程允许显式选当前档案、项目、委托及修订，不再必须将文字目标手工转述。必须在本机核对目标与主动授权整屏发送；输入仍需明确 `--allow-input` 和逐步确认。每个委托修订只允许建立一次关联看屏（含上次只预览和未核实情形，先核验后改口再授权，禁止重放）；运行 nonce、档案实例和任务代次均须匹配，执行点还要复核原有焦点、画面、时间和权限。读取、捕获、模型、确认、原生提交、读回与回执不同阶段失效时不再采用旧提议。不会自动在桌宠后台启动看屏或取得鼠标权限。
- 复用原桌宠输入框、听写卡、气泡与停止按钮；只改变宿主事件、有效性校验和原进度气泡中的关联修订标识；其他项目不能读取/停止关联看屏。没有动 CSS、角色、动画、原生外壳和网站设计。测试替身不能证明桌宠实机视觉体验。

### 当前使用与限制

试验入口仍沿用明确 DSH 范围。在项目甲桌宠中用 `DSH <目标>` 进入文字回合，`DSH 新任务 <目标>` 明确另开委托，`DSH 改口 <修订目标>` 关联当前代次；经邀请的听写起声可暂停旧任务，草稿填入后人工确认发送才提交修订。编辑该草稿后按文字修订记录来源。用原 Stop 停止当前委托。未授权语音、部分识别与屏幕文字不产生新的权限。

仅在虚构、隔离的单屏测试桌面，明确同意整屏及相关目标发送后，可用同一档案项目启动 `python3 -m desktop.dsh_visual --upload-screen-to-files --progress-profile ./qa-profile --delegation-project 项目甲`。另需键鼠时才加 `--allow-input`，并仍逐步确认。核对显示的原文/当前修订并确认；改口后旧看屏不得自行沿用旧授权，需再次观察、明确关联及确认。若此前动作已发出而效果未核实，先检查而非重新执行。旧独立终端看屏路径仅为兼容实验。

本切片尚不是 R2 全双工或 V1–V5 真人闭环：语音仍沿用本地唤醒及人工确认草稿，不能把自然语言所有「改口」都自动判成新目标；视觉启动、屏幕上传仍需独立显式授权。真实语音时刻与指针、帧关联，动态连续指令、桌宠原生看屏启动/同一气泡中的经核验结果、真实模型和混合工具副作用、平台实机和物理接管仍待验。重启没有自动恢复或重放普通执行；未干净退出的旧本地槽仅供显式核对，不能充当授权。当前未发布软件、未改变原档案、CORE、验收和视觉设计。

### 联合验证与恢复

- 三个原生子智能体分别实现宿主/语音、DSH 私有协议、视觉作用域；主控复核共享身份、桌宠投影和联合反例。部署使用锁定 Node/DSH SDK，未改锁文件。真实 SDK 仅连接本机模拟模型服务；真实 Host、stdio、SQLite、语音控制器使用虚构样本或替身，系统屏幕和输入接口在本次用合成数据/驱动替身验证，不调用真实账号、麦克风、云端模型或用户桌面。
- 关键新增反例：数据库忙时的独立暂停/停止闩及改口拒绝重放，跨档案副本、项目进度被别处修改、迟到语音终稿、模型等待、旧人工确认、提交中停止、旧读回、终态发布及同修订重复接入；跨项目查询/停止隔离；原文字和视觉回执不误认成操作成功。先复现原基线缺少 `dshTask` 等身份断点，修复后联合测试。
- 复测：`python3 -m unittest desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_visual_progress desktop.dsh_visual.test_loop desktop.dsh_visual.test_platforms desktop.dsh_visual.test_scroll desktop.assistant.test_delegation desktop.test_dsh_delegation_host desktop.test_dsh_delegation_flow desktop.dsh_visual.test_delegation` 共 175 项，172 通过、3 环境跳过（2 本地语音模型、1 隔离 X11）。随后针对独立本机文字回复期间的迟到 DSH 停令及语音绑定补最后一个保护，重跑 Host、DSH 联动和旧终止问题回归 51/51。`node --test desktop/pet/tests/*.cjs` 152/152，`python3 -m unittest discover -s site -p 'test*.py'` 12/12，`python3 desktop/qa/source_check.py` 39/39；`packages/xk-agent` 中 `npm test` 8/8（含类型检查）。
- 全控制回归 `python3 -m unittest discover -s desktop/control -t .` 167 项，160 通过、6 跳过、1 环境错误：`test_cli_isolates_credentials_before_capture` 受 cloud AF_UNIX socket EPERM 影响，旧基线亦复现。未删测试、未弱化隔离，也不计为通过。
- 回滚仅回退 KouWen 本次提交；不要清空 profile、重放旧租约或改动原始 xukong-kouwen。软件回滚不能撤回已发出的模型/输入请求。下一步以 V2/V3/V5 为主：用被允许的桌宠入口发起关联视觉、语音区间与历史候选帧/指针的统一关联、让真实核实结果返回同一任务的气泡及可撤销进度；然后用两个陌生界面进行真实模型+真机验收。V1 组件贯通不等于 R7 通过。

> 后续复审：以 `7286498` 的 [主线实证状态](PROJECT-STATUS.md) 为准；其中列出新复现的归属和未决效果故障及验证。当前先处理 [TASKS 的 P0](../TASKS.md)，不将本次历史“下一步”当作新的实际入口授权。
