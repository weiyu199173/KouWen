# NVIDIA NOCA 开源复用评估（2026-12-24）

## 定版与结论

评估对象：NVIDIA/NOCA main 固定提交 [0807956d52a0da2664259973ceb5d1e9122dd00f](https://github.com/NVIDIA/NOCA/tree/0807956d52a0da2664259973ceb5d1e9122dd00f)（2026-12-23 UTC）；对照 KouWen 已合入 [248de74](https://github.com/weiyu199173/KouWen/tree/248de740868ece5dda063f0e3c5f9c26d7cc2d19)，以及在验的同委托候选 1d7b3ec。实际读取 NVIDIA 官方仓库源码、平台实现及测试，核对[控制器官方文档](https://docs.nvidia.com/noca/docs/how-it-works/controllers/computer-architecture)、[研究论文](https://arxiv.org/abs/2612.29645)。只读评估，未安装/运行其控制器、agent、容器或外部 API；未取得新的本机权限。

**裁决：高价值控制层及验证参考，不替代 DSH 或旗舰架构。** NOCA 的原生控制器可以独立使用；最有价值的是跨平台观察/输入预检、输入租约、原生结果与清退证据、幂等、独立读回和失败测试。其 Python/Pydantic AI planner/executor/assessor、OpenShell 多目标部署、三套服务，不宜整体引进当前单一小黑洞、DSH 基座和同一桌面目标。

关键限制：Linux [X11 native 实现](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/linux/x11.py) 的 `_initialize` 显式拒绝已声明的 Wayland，即使存在 XWayland DISPLAY；`capture` 从整个 root 获取 Pillow 图像后裁切。后者不满足本次仅自有测试窗的严格采集边界；不能以裁图代替实际局部授权。用户 Ubuntu/GNOME 真桌面、Portal session bus 当前工具拒绝的卡点不会被它直接消除。NOCA也不是连续语音/指认、同桌面双方独立鼠标或桌宠交互的成品。

## 复用清单（按价值/依赖）

| 优先级 / 对应TASKS | 固定源码 | 可取与不取 |
|---|---|---|
| P0 2.2 / 2.5：真实平台适配 | [linux/visual.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/linux/visual.py)、[linux-visual-adapter.md](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/docs/linux-visual-adapter.md)、[windows-visual-adapter.md](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/docs/windows-visual-adapter.md)、[macos-visual-adapter.md](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/docs/macos-visual-adapter.md) | 学习连接代数、PID/进程代数、窗口归属、焦点/遮挡与DPI/负坐标，Win SendInput接收前缀、mac SCK/Quartz 精确变换；独立对照KouWen现有Freefall/DSH适配。不要移入全root capture或自动抢焦；仍须逐平台用户现场复验，原生Wayland继续寻官方Portal/受控窗口方案。 |
| P0 2.5 / 3.6 / 6：一次动作与释放所有权 | [core/physical_input.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/physical_input.py)、[services/coordinator.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/services/coordinator.py)、[input-controller.md](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/docs/input-controller.md) | 先登记可能按下的键/键鼠，native启动后未知必须留证、随后在同一session/backend释放；先保证停止与释放，不重放。KouWen已有DispatchReceipt/租约：新增缺失的并发、清退、未知前缀等反例，而不是新建第二输入执行器。NOCA的桌面物理输入资源串行，并不等于双独立鼠标。 |
| P1 2.5 / 2.6：动作后取新图 | x11.py `_X11RepaintWatch`、[test_linux_repaint.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_linux_repaint.py) | 独立事件连接、先订阅再派发、清初始事件、重绘静默阈值/有限等待、给最终采集留余量。用于自有或明确授权窗口的有界观察，不能把其root DAMAGE订阅改成默认全屏跟踪；重绘不是效果成功。对语音与指针的120ms freshness首拒仅提供排查方法，不是已证原因或允许放宽。 |
| P1 2.2 / 2.5 / 4.6：状态绑定/不重复动作 | [core/reconciler.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/reconciler.py)、[core/idempotency.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/idempotency.py)、[core/scheduler.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/core/scheduler.py) | 观察state绑定principal、root、generation、epoch、deadline；等待前后重验，重复同id/route/body只加入或回放原结果，错绑定拒。NOCA controller幂等存储为内存、重启失效，需目标重核；现KouWen已有持久动作账本与同根task修订，保留更严格的身份/撤回、SQLite未决结果，不整体替换。 |
| P1 2.6 / 4.2：结果与验证 | [orchestrator.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/agent/src/noca_agent/orchestrator.py) `eligible_evidence`/`completion_errors`、[ledger.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/agent/src/noca_agent/ledger.py) | 一项要求至少一项本轮已完成且未决消失的证据；模型只能提议结论，代码核对引用真实存在且权限有效。将这一结构接入KouWen同一DSH任务账本/气泡，结合实际独立新像素及人工核实。NOCA assessor不自行执行输入、不是语义真值保证，不必另引Pydantic AI Agent。 |
| P1 秘钥/预算与部署：4.4 / 7 | [NOCA architecture](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/docs/architecture.md)、[deployment.md](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/docs/deployment.md)、论文§5–6 | 模型和MCP凭据与agent隔离，TLS身份、逐次动作范围、故障后原预算不重置、构建签名/校验。现有KouWen本机私管/API限定receiver与用户一次短批批准继续沿用；**不在用户机启动NOCA默认0.0.0.0服务、不拿多桌面容器替代原宠**。完整OpenShell和目标VM隔离可作工程验收实验工具，非此产品必须依赖。 |

## 为什么不是简单地复制代码

1. 论文 §4.1 明示控制器epoch只能追踪自己看到的变更，预检检查焦点、几何、遮挡，不覆盖应用内容变化。KouWen [ForegroundScreen.apply](https://github.com/weiyu199173/KouWen/blob/248de740868ece5dda063f0e3c5f9c26d7cc2d19/desktop/dsh_visual/native.py) 在动作前还复抓并用 [Frame.matches](https://github.com/weiyu199173/KouWen/blob/248de740868ece5dda063f0e3c5f9c26d7cc2d19/desktop/control/loop.py) 校验同归属的整图精确像素；两者各有利弊，后者对动态界面较保守。不可为提高通过率偷降安全；未来可在独立分支验证目标区域/动态区域分层、重新观察而非盲执行。
2. NOCA论文 §6.8 提醒目标机器的控制能力受其本机账号权限所限，能够通过不同入口达到同一副作用；外部沙箱并不把个人真实桌面自动限制为单一应用。应优先使用KouWen已确认范围和指定自有测试窗，权限/证据与真实期望同一根任务。
3. NOCA论文 §9 自报 OSWorld 1.0 完整成功 317/360（88.1%）、OSWorld 2.1 48/108（44.4%，平均部分得分83.0%），并提醒不同运行模型/工具/构建不宜直接互比；§11 未单独量化新增检查的延迟。它适合借鉴评测协议，并不证明实时语音、双鼠标/低延迟或我们本机可用。

## 直接可借鉴回归

- [test_linux_visual_adapter.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_linux_visual_adapter.py)：XID复用、进程代数变化、连接generation、焦点被抢、Wayland拒绝。
- [test_physical_input_authority.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_physical_input_authority.py)：同桌面不重叠、未知释放阻止新的租约、释放顺序、原生按下与cleanup并发。
- [test_idempotency.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_idempotency.py)、[test_coordinator_faults.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_coordinator_faults.py)：重复动作、owner崩溃/连接失效、未知结果、取消位于预检及dispatch之间。
- [test_visual_transforms.py](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/tests/test_visual_transforms.py)：负坐标、缩放、区域锚点、边界像素与舍入。
- [NOCA agent tests](https://github.com/NVIDIA/NOCA/tree/0807956d52a0da2664259973ceb5d1e9122dd00f/agent/tests)：证据引用、未决effect、恢复、预算和旧计划复核的用例结构。仅移植兼容且有明确缺口的测试思想，保持原 Kouwen TASKS 验收。

## 许可及下一步

固定源码总许可及 controller [LICENSE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/LICENSE)、[NOTICE](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/NOTICE) 证实 NVIDIA 自有代码为 Apache-2.0，第三方各自许可。KouWen 自有 MIT 不改；真正复制 Apache 文件需保留来源、版权、许可证/NOTICE、标注修改及逐项第三方许可。此评估未复制源码或引入依赖，未跑NOCA benchmark/控制器，不能声称实际兼容。

**当前优先任务不变：** 已获负责人批准的真人本机语音→明确口述目标→原DSH同task→实际前后两图及一次点击→独立核实→原小黑洞气泡。先完成已有候选的限额与权限守卫，不因查看NOCA再次停在独立模块。闭环后第一优先选择NOCA的Win/mac实证适配和故障回归窄片；再考虑XDamage式限定目标重绘等待与证据驱动任务完成；原生Wayland方案仍需官方Portal/用户现场有效授权，不绕执行环境的权限拒绝。保持CORE/7×8阶段、视觉和真实API另批规则原样。

## 07:16 负责人确认后的归档与计划校正

06:29 本人确认借用成熟有用碎片，07:16 明确要求随交互优化一同归档。上文“先完成已获批准的真人批次”是 06:20 的历史计划；该次实际未建立语音委托、真实模型/图/输入为零，后续本人两轮无Key诊断仍在设备时钟准入拒绝。历史一次 API 许可不得重用。已合入的严格连续会话接缝 `6c1f93947d817d55052e7b24f129b244729f935f` 仅受控本机回环，不签真实闭环。当前优先本地连续语音、真实任务高亮与操控闭环；NOCA 继续融合线，先将适用的窗口归属、物理输入清退与故障测试对照原实现，再有限重绘/独立效果证据，Win/mac 平台适配与部署按原阶段顺序交接。具体开工顺序只由 [TASKS](../TASKS.md) 维护；实际状态见 [PROJECT-STATUS](PROJECT-STATUS.md)。本次归档仅文档，未复制任何 NVIDIA 源码、引入依赖或启动服务，不将评估写成完成。原视觉与 R7 / 7×8 保持。
\n### 首个 NOCA 窄片工程证据（2026-12-24）\n\n[Windows 未知释放跨实例阻断](experiments/PREP-NOCA-WINDOWS-NATIVE-RELEASE-FENCE-20261224.md) @ [c2f78cf](https://github.com/weiyu199173/KouWen/commit/c2f78cf932ba88494f3e73282989e8a6cb698e8a)：按 NOCA 事前持有登记与未知清退阻新 lease 思想补原 Windows SendInput 的可核实必要 UP，持久标记与原任务未决回执各自独立；独立云端测试126项123过3既有跳过，实际替身子进程终止后同用户跨profile拒绝。未复制 Apache 文件、未运行 NOCA、未实际 Win11/物理设备/断电/恢复验收，不改变 2.5/3.6 或其他阶段状态。\n