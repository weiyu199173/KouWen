# Freefall 提取与 DSH 融合记录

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

## 下一接点
- V1 尚须由宿主统一语音、文字、视觉的长期 taskId/修订、限制与原话；接着按 V2–V5 贯通 DSH 真实任务。不得用若干组件测试宣称旗舰完成或双鼠标通过。
- 回滚：只回退 KouWen 此接点的提交，不触碰原始库或用户档案；软件回退不能撤销外部已发生的副作用。
