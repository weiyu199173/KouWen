# 2026-12-25 · A 功能线日终归档 / 最小先进合入建议

**负责人 11:49 要求今天成果归档、该合入的合入并继续后续规划。** 本文件只给主控实际 Git 路线和证据边界，无 main 修改、无用户机操作、无真实 API、无设备或包发布。核对基线 `73bd047c3f4b1edd66eeb71df967dcd92d8e620b` 的 START-HERE、CORE、TASKS 及 PROJECT-STATUS；产品仍 CORE 唯一合同、TASKS 唯一开工编号、PROJECT-STATUS 实证索引，断点 2.2 / 2.3 局部工程、R7 未验。CORE 在 73bd 与 046a 的实际 blob 相同 `222a2867acaf8d3b5ed9b398d66cd9937073587b`；7×8 不改。

## 生产功能先进基线（保正式官 App、原小黑洞、既有权限）

从 73bd 到 P7 [76853d576ac4f821e927be5d6bf2e0e05c236dfe](https://github.com/weiyu199173/KouWen/tree/76853d576ac4f821e927be5d6bf2e0e05c236dfe) 实际 `git rev-list --left-right --count 73bd047...76853d` 为 **0 21**；P7→[046a4d9aab7704236167b69088def921720ba0e6](https://github.com/weiyu199173/KouWen/tree/046a4d9aab7704236167b69088def921720ba0e6) 0 1。两者非兄弟，046a 含完整真人官 App 的安装、旧失败/修复、真实单句及软件 UX 路线。建议从当前经核主线非强制先进到 046a 或 C/B 已精确审查的以此为祖先的结尾组合，**不拆散、覆盖旧历史**；若 main 已前进则主控先真实 merge-base/差异复核，绝不强推。不启真实接口，不自动改正式安装。

- 真实 12-25 06:40 Preview4 e62246ff：原版官 Desktop alpha.1 Linux，本人已配置官方 Key，同原球原 Host 真实新文字任务，1 次 model Messages，完整 6 阶段、真实答复；06:49 本人确认工作台对应新会话/工作区。旧两次失败未知或未闭环保留。无真实屏/输入/音频、没有实测账单。
- 09:31 P7 本人明确确认真人语音与 DSH 接通；原 profile 签名 provider-ready、本人确认原开麦授权并主动自由语音；原真实 Host 临时 SQLite 同 task/rev1/turn1 六阶段 reply，非文字代发。未逐项观察真实 ASR/模型调用次数、账单、语义准确率或持续改口；本人看到答复时明确不接受旧气泡冗余包装/按钮。仅真实**单句**官语音，不是实时听看操作。
- 046a 正式共享 typed/voice 内容优先简报和仅 mic + keyboard 细玻璃快捷栏的软件回归 80/80。官方 P7 包原身份/cap 保持，非全部真人 UI 验收，试验 Three 或临时只读样板不能替代正式原生球。C/B 原生几何/美术候选另核实际用户反馈及最终代码，默认视觉及原真实权限不凭实验全开。
- 046a 页面首 README/TASKS/PROJECT-STATUS 仍有 07:03 以前旧断点，**不能全量覆盖今日恢复记录**。先实际查最新合并树再同步当前页首的实际日期/事实，保历史及原失败；补 09:31 真实官单句/旧泡反馈、当前视觉试验边界、待验连续语音、实际视觉操作和下一步。已有独立恢复档 [e9ebecb](https://github.com/weiyu199173/KouWen/tree/e9ebecba2131326616deff28c342cdcca44c8f76) 给 main 的新增事实，适合按内容合而非整文件还原旧版本；当前正式规则不变。

## 连续改口独立线（不混入生产包）

已在云对公开真 commit 逐项 `git rev-list --left-right --count X...Y`，下列每个箭头均 **0 1**：

- 046a → [5076623018a1ab3a6829b15ccee04c87ab21096a](https://github.com/weiyu199173/KouWen/tree/5076623018a1ab3a6829b15ccee04c87ab21096a) 官实际公开软件、同一 Session/两次 revision；前旧取消及新 request 有真实运行软件证据，不是用户真 API。
- 507 → [5e2c748d858cf7d5e8d9df017aba64a3279e1ae8](https://github.com/weiyu199173/KouWen/tree/5e2c748d858cf7d5e8d9df017aba64a3279e1ae8) 原 native Source 两自然段软件 / scoped ASR 替身 / 原双票；无真实用户录音。
- 5e2 → [8c0baa7050fd39eadb207c81b2e6bb229d554328](https://github.com/weiyu199173/KouWen/tree/8c0baa7050fd39eadb207c81b2e6bb229d554328) **旧红历史** → [ec4eb7b797f97316db986e6631165544ab5fd758](https://github.com/weiyu199173/KouWen/tree/ec4eb7b797f97316db986e6631165544ab5fd758) 原 Host / SQLite 同根两修订实际软件，旧 reader/pause 与 commit 后 bind 失败的 unknown Stop 真实竞态收窄；原 P7 单句不扩大。现 Preview8 仅显式 owned fixture，不冒称官真用户运行。
- ec4 → [2852709397f4f774771720d8cc5ef4ed2dceeb8e](https://github.com/weiyu199173/KouWen/tree/2852709397f4f774771720d8cc5ef4ed2dceeb8e) B 原自动 worker/断开及两个独立实际红终修 **4/4，4.359s**；ec4 → [72c109853b0fe34c6ca0bf435b8431f329dc8a12](https://github.com/weiyu199173/KouWen/tree/72c109853b0fe34c6ca0bf435b8431f329dc8a12) 实际隔离官 Desktop/Unix runner 准备，A/B 软件各8/8，真实完整AppReady/Unix隔离待验。**285 与72c 是同父兄弟，非彼此前后替代。**

保留所有远端候选，先实测72c独立隔离（官全新临时 profile、owned fake 服务、合成两段、原实际 private Unix/官方运行；不动已登录 P7、不调真 API/麦/屏）。成功后另核本人明确同意的有限自然两段、同根改口、无天气硬编码、关闭/Stop/源退与旧结果否决。不得把 Preview8 manifest 安装成默认生产，不把已验证的旧 P7 语音真验收混入双句。

## 真实看 / 操作 / 独立核验独立线（代码与合成证据保存，正式路径未进）

- 正式旧 73bd → [549be99b727170c9589560d0b28ccc934483e909](https://github.com/weiyu199173/KouWen/tree/549be99b727170c9589560d0b28ccc934483e909) → [12a0eebec4a7a22a05a8922c9e758f543956e4ac](https://github.com/weiyu199173/KouWen/tree/12a0eebec4a7a22a05a8922c9e758f543956e4ac)。73bd→12a 实际0/2，与 P7/046a 分支独立。官 NativeClient/guard/AbortSignal 4/4，原 Host 22/22；原 source 内单次实际官工具 + 原 Scope/SQLite/DispatchReceipt + 独立新帧软件 A33/33、B新6/6，未获活跃官 pair 的现 scope，不宣称正式接线。
- 046a → [f8d821ccf419c7987c30f735f6fe555e88906399](https://github.com/weiyu199173/KouWen/tree/f8d821ccf419c7987c30f735f6fe555e88906399) 实际0/1；精确抽取12a的原 source 内一步，再接现 active pair 的实际原 Host 私有 Scope、已受理原 task/rev/session/epoch、current tool 一次 proof，原本机 effects/readback；只 Linux **独立 fixture**，A30/30，首断连两个真实 intent unknown 旧红保留后局部有界清退，现工具/真实 Unix 测试4项明确 skip（空云，公开锁 npm DNS 失败、AF_UNIX EPERM）。没有已安装官方 Desktop 插件实证、实际云 API 或真实设备。不可默认为正式scope/device、不能把新帧作已完成：原实际 Linux owner/clock/source 未证，默认 deny。普通 P7 零 tools 不放宽。
- 实际 `git diff --name-only 046a..ec4` 与 `046a..f8d` 交集仅 **desktop/host.py**。将来若合双句与活动 pair，不能把两边整个 Host 文件覆盖，必须按原共享 task/Stop/unknown 的受审窄 hunk 组合、真实软件回归，并重新审新的权限界面。f8d 已抽取12a的 Scope/linked_step，不能再重复整个12a source；维持其独立实证档与测试即可。今天新活动pair和未验官工具/Unix入口建议仅保存独立分支。

后续主线仍按照 CORE / TASKS：以 P7 已真人成功的唯一完整官桌面为应用主体，成熟 Freefall/NOCA 原传感与效果末门，不增加第二 Brain 或天气脚本；完成真正同任务的安全 screen 捕获 -> 真实输入 -> 原独立新帧核验 -> 同一气泡结果，再以不同真实界面复验，保纯视觉路径。真实应用权限、数据接收方、原音/图像、费用和 Stop 的新范围须本人决定，不能由以上软件/旧 Key 自动推出。Stage 2.2–2.7 尚未正式完成，Live 下一版本，Win/mac/Linux R7 各待真实验证。

本文件为 A 功能候选复核备忘，不替代主控更新最新 README/TASKS/PROJECT-STATUS 的唯一恢复卡，不自行合入主线。
