# Stage 9 最终 VIS 真机恢复与旧路径清退门

基线 main 269c425；当前独立 RC.1 真机候选 9cf48f7。负责人 2026-12-29 21:01（UTC+08）同意：先恢复真实入口，亲自查看实际效果，确认后才能清退此前旧视觉与历史产品路线。不可把软件测试视为视觉验收，不清除用户资料、成功证据、许可证、回退能力，不合 main。

## 真实断点

main 的 desktop/pet/web/horizon.js 与目标机恢复 Stage 9 文件逐字节一致；pet.css、visual-refresh.css、pet-interaction.css、pearl-components.css、window-glass.css、black-hole.js、layered-orb.js 也逐字节一致。不是重做设计。main 的 index.html 没有加载 Horizon、未设置 data-renderer=horizon，Host 也未登记 /horizon.js，导致旧绘制入口成为默认。历史 Stage 9 index.html 实际设置 Horizon，并使用最终 K 作为静态无绘制回退；其 bridge.js 另有历史差异，不能整份覆盖主线功能。

复用此前独立候选 5b9771de459ea5e0dc994d398c5a3d65b8930788 的最小 6 文件连接修复：真实 Host 白名单和 QA 观察器提供 Horizon，页面选择最终 renderer，旧 painter 在同一 canvas 前让位。进一步将旧只读 Three/Canvas 预览显式隔离，禁止进入当前视觉；实际生产 Host 的 HTTP 路由测试逐项请求 HTML 引用的脚本和样式，确认返回 200 和字节正确。静态 fallback 对齐 Stage 9 实际 K；不改变交互、任务或权限。

## 当前入口和历史分界

| 归属 | 路径 | 规则 |
| --- | --- | --- |
| 产品权威 | CORE.md、TASKS.md、docs/UNIFIED-PLAN.md、docs/VIS.md、docs/DOT-DEVICE-PLAN.md | 产品、当期任务、最终视觉、实测门分别权威；不得由旧文档替代 |
| 当前 P0 实际入口 | desktop/qa/native_direct_entry.py → desktop/qa/native_official_companion_text.py → desktop/host.py → desktop/pet/web/index.html + horizon.js → desktop/native | 不是老 Go、旧普通/电脑语音入口或只读预览 |
| 首脑与执行 | development/computer-engine-next/computer_engine/runtime/direct_first_provider.py；packages/dsh-companion-bridge | 首脑官方直连、DSH 完整专业执行、Freefall 原生能力；不能另起 Brain |
| 最终视觉 | docs/VIS.md、docs/echo、docs/motion、desktop/pet/web/horizon.js | 27动作、最终光场、真实反馈；旧 painter 当前仅保留兼容与回归，不可当默认 |
| 历史与实验 | 根目录 Go 源和 go.mod（chat.go 直接 embed web/*）、旧 USB packaging/workflow、desktop/pet 旧 painter 和专用 QA、旧架构内容 | 不作为新产品入口；不能不检查引用就移动或删除 |

## 清退计划（本人实际验收后再执行）

1. 确认新启动入口、最终外观、拖动、气泡及实际状态，不只比较静态图。未通过则改代码、复测，不动历史。
2. 清点各文件实际调用者、构建/打包/CI、站点链接和旧回退，区分现行与冻结。根目录只保留权威入口与明确工具适配转发，旧架构快照用固定 commit 保留；消除冲突的“现行”措辞。
3. 旧 Go/USB 可独立归档到明确 legacy 边界，迁移其嵌入 web 依赖与旧构建触发；当前 scripts 按使用者区分，不整体移走。旧渲染器仅待新 VIS 真机验收且独立 QA 路径均明确后退役。删除运行默认路径与删除可回退历史是两件事。
4. 每批独立 Git 提交，检查引用、软件回归、安装入口和用户可见实际结果后交主控合并；最终资料、许可证、Stage 9 与本机工作树不受影响。

## 本轮软件验证（目标 Linux 本机）

- Node Horizon 5/5：27 动作、状态回执、透明边缘、实际默认挂载、旧绘制让位、资源白名单。
- Python 12 项：11 通过、1 原有条件跳过；包含真实生产 Host 本机 HTTP 请求、旧 Three/Canvas 只读预览隔离与 X11 入口回归。
- Stage 9 原件、用户配置及 RC.1 已配置官方工作台保留；未启动实际模型、未采集屏幕/麦克风。**真人可见外观、动作与反馈仍待本人验收。**

## 21:17–21:23 本人第一次观看后的整改（本机待确认）

本人确认主体已是 Stage 9，但动画静止、单击旧按钮、旧任务窗口与右键菜单、旧外观设置仍不符合。未通过完整 VIS 验收。于是对照冻结成功归档的实际文件，而非仅对照 source 的简图：

- Horizon 与正式 orb-motion-contract.mjs 文件本身完全一致；丢失的是 pet.js 正式 renderer 的动作投影开关和 Host /orb-motion-contract.mjs 资源登记。恢复这条原有实际状态投影（包括语音动作状态字段），不模拟任务状态、不改任务授权，旧实验依旧独立只读。
- 快捷区用正式 Horizon 表示层选择 Stage 9 双图标和原样式；不改变 plainRealMode 在任务/回复逻辑里的语义。撤下旧任务和详情默认右键入口，保留真实 Stop/静音/撤权/退出。显式工作台动作仅使用已有 official_workbench_focus，不宣称已经选中某个 Session 或直接到设置页。
- 已有官方 appearance Settings 插件 0.1.0-preview.7-rc1.1（SHA256 e6246af76908a38ddf2f72c140f08c8d2ca5f3097ea0a929341d94e4089c03dc）在本机 8/8 软件测试通过；官方 RC.1 CLI 离线登记，官包中 Schemastery 3.21.0 与插件要求一致。安装有 peer warning，真实 GUI 加载、设置持久写回与用户确认尚未验；不把 CLI 安装当成功加载。
- 本轮 Node 102/102；原生/Host 12 项 11 过、1 条件跳过；第一次 CSS 严格回归和三项旧预览精确源匹配分别失败，保留原断言并补齐正式/历史入口后完整重跑通过。
- 21:20 本人要求先在本机接通，确认后再更新仓库。临时外观查看进程使用实际 Host/原生 Shell、空临时档案并拒绝所有命令，非正式真实配对。此次独立本机提交只有本人确认后再推送；旧根目录清退继续冻结。

## 21:25–21:29 本人第二轮反馈：跨中线跳动、气泡遮挡

本人指出此二问题 Stage 9 已修复，当前主线回归。核对冻结成功源，发现 native/linux_overlay 缺少一整套后期原生 pin/placement/rail 事务及其测试；原主线 still 按屏幕一半决定方向，在未确认的 CSS/WM 位移交替中容易跳。

- 恢复原 Stage 9 _allocated_axis 的测量容量选择、carrier_motion、pinned_anchor_frame、PlacementEpoch、原生实际窗口原点确认、串行拖动及同一 pin 的有界报告恢复。保留本轮现行 nativeFirstControls、NativeMicButton、Stop 及原授权，不迁回旧电脑模式、GuideFollower 或旧 DSH 任务入口。
- 同一原生浮球保持独立 pin；周围 UI 换方向不会重新搬运球。移动/重排时退休旧 native 手势和槽，确认最新实际布局后恢复，避免旧位置上的按压获得新权限。
- 恢复原 Stage 9 从真实浮球边缘计算气泡轨道（8px 间隔）、变高限制与重新布局事件，扩展到当前 Horizon A/C/D，不能依赖旧 plainRealText 判断。无可容纳空间则暂停展示而非把气泡叠在球上；未改变三槽任务事实与生命周期规则。
- 恢复冻结原测试文件 test_linux_drag_stability、test_linux_native_pin、test_linux_repeat_drag_recovery、test_linux_three_brief_rail，并增加当前统一模式同样避让划线。全量本机软件回归 46 项 45 过 1 条件跳过，新增统一轨道子测通过；Node 102/102。实际真人拖动及气泡视觉尚待确认。
- 21:29 打开仅实际 Host+原生 Shell 的已标注合成气泡验证入口（fixed），所有 POST 拒绝，无真实任务、模型、屏幕采集或麦克风。本人验收前仍不推送本次候选、不清退旧代码。

## 21:32–21:36 本人查看：待机动画、Stop、键盘胶囊

上一轮 fixed 合成任务本来呈现待确认/停止状态，不能当正常待机。本人发现动画静止、Stop 常驻、键盘展开旧式输入框。停止合成气泡，恢复真实空档案 Host 的闲置查看；无模型及所有 POST 拒绝。最终视觉 CSS 复用 Stage 9 原单行胶囊、材质与按钮，Horizon 统一入口不再依赖旧 plainRealText 语义；现行真实 GTK 键盘由原 native gesture/ticket 打开，界面改为紧凑输入与上箭头，真实权限和提交机制不变。定位采用已核验自有窗口和球盒，贴近主体并限制在工作区。

本机完整回归 47 项 46 过、1 跳过，另补紧凑输入位置测试通过，Node 102/102。曾设备断开，恢复后复测通过，21:36 启动新的无任务视觉查看入口。本人实际确认、官方 DSH Settings GUI 接线及全面运行功能仍待验；仓库推送继续等待确认。

## 21:48 本人视觉查看确认

负责人明确确认“确实是我之前想要的”。此次仅记录本人对当前本机可见 Stage 9 外观与体验恢复的确认，允许将前几批本机实际修复同步独立分支；不意味着已验收真实 A/C/D、官 DSH Settings 载入、语音、实际电脑操作或性能，不提前删除历史运行路径。

本人新增体验决定：气泡及输入背景不再纯透明，应有可选浅色/深色易读底板；在同一光场/27 动作基础上新增蓝白白洞配色供浅色背景使用；右键保留简明外观设置（配色、大小、动画速度等），避免旧大面板。上述新体验另做小提交与实测，不混淆已确认的 Stage 9 恢复。
