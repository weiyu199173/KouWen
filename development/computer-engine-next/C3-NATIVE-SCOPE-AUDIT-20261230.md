# C3 原生范围与重复授权审查（2026-12-30）

独立审查基线 `cab5e9f`。当前功能是 X11 selected-display C3，直接语音/认知接收端、DSH 禁用，物理动作及透明屏幕绘制分别校验。本审查不把模型建议或技术能力当作用户授权，不降低系统授权、范围、动作、Stop 或释放核验，不修改真实档案。

## 结论

**用户只需一次知情的、当前范围的明确同意。** 相同档案、接收端、用途、显示器指纹、物理与显示绘制 profile、预算和授权修订号不变时重启、开/关麦克风、键盘发送、改口、更换任务、切换同屏应用与每次原生动作都不应重复弹同意窗。首次、确定的范围变更、明确撤权后重新开启才要求人的新确认。原生握手、动作执行前的实时核对不是新权限确认，也不需要人工干预。

### 实际检查分类

| 层次 / 代码边界 | 实际检查 | 是否额外问人 | 处理判断 |
| --- | --- | --- | --- |
| 安装向导 `native_startup_guide.py::_NativeGuideReview, display_changed, launch` | 用户看到准确接收端、screen/input、所选显示器、schema9、独立绘制 profile 与限制；canonical、数据库档案、revision、撤权 marker 全部一致 | **基线 bug**：已授权仍必须重新勾选 | 本次修复：同一 exact row 显示「已授权此范围」，直接启动不自动打勾、不写新 revision；新范围仍要求真实勾选；数据库暂不可读显示状态重试；恢复实际已选显示器（签名而非旧数字 ID），不是默认强换第一屏 |
| 持久授权 `persistent_interaction_consent.py::InteractionScopeStore, InteractionConsent.enable` | 当前私有档案 inode/path 身份、完整 canonical、approved、revision、负向撤权 marker；不同范围重新审阅 | 仅首次/明确变更/撤销后 | 保留；相同 schema9 row 原本就复用。不要把 scope9 改成新 schema 或增加新持久 token 仅为本次修复 |
| 开/关麦和键盘原始入口 `InteractionConsent.enable/mute`, Host 本机 gesture | 当前本地 owner/activation/generation、有效 ASR final / 用户主动键盘送入；开麦会话明确，键盘独立；旧 source 真实释放 | 用户主动开/关，不是再次授权 | 保留。关闭麦克风停止采集和旧语音代际；已有持久同意与系统选择不因此丢失 |
| Native Owner 创建 `direct_native_launcher.py::_prepare/await_ready/_evidence`, `native_control.py::direct_consent_reply`, Rust `patch_direct_review.py` | 原进程 HMAC 认证、receiver/config/generation、scope revision、真实 display/OS grant、native 版本 capability；直接模式不用历史 company-only consent 文件 | `direct_consent_request` **不是人工弹窗**；可信 Host 在 exact 当前 approved activation 自动回复 | 保留原始独立进程握手，不能简化成 renderer 或模型返回的 true。新 OS picker/系统许可不足时，系统可能要求明确选择；X11 当前有效本机 scope 不需要逐操作确认 |
| Python owner route `first_decision_host.py`, `native_first_application.py`, `direct_owner_bootstrap.py`, `direct_c_scheduler.py` | 当前 exact request/target/ref/revision、旧动作真实释放、当前授权 session、实际当前获准显示器帧；新目标先理解再交接旧 physical | 无新的人工批准；模型提案不是权限凭证 | 保留各真正时序边界；新指令/问答不应被旧物理状态误拒为未授权。最终动作证据不足应返回技术原因并重新观察，而不是重复确认 |
| Rust `Client::c3_pointer_capable, run, safety::check_mode`, `patch_c3_pointer.py`, `patch_x11_selected_display.py` | C3 reviewed Linux Drive、scope full selected display、owner token、目标签名、时钟、允许 pointer 语法、selected display still exists；line seq 与 frame_seq 一致；原映射和所有坐标 finite / 当前 monitor 内 | 无 | 保留。它不需要 DSH 窗口名字/语义窗口识别，不要求截图像素完全不变，核对的是当下同 display 身份与几何。静态共同谓词可以提取一个 helper 避免重复实现，不能删独立 native 最后实际输入检查 |
| X11 物理执行 `c3_pointer_native.rs`, `x11.rs` | 实际按键/鼠标空闲、实际 hit 与根 child、拒绝自有 UI，checked position/click/drag/wheel、滚动上限、成对键/按钮；发现用户干预/焦点变化则释放；native positive ACK/clock | 无 | 保留。不能为了减少延迟跳过物理 held/target/release、把动作未明结果当成功或者盲目自动重试。这里的局部 hit 证明不要求模型识别应用名称 |
| 原生键盘和文档 `Client::c2_arm_key/c3_arm_document/c3_arm_key_nav`, `c3_key_nav_native.rs`, native AT-SPI 焦点 | native receipt 当前 seq/epoch/layout/signature/clock，≤3s，确定同屏正确焦点/非安全字段和导航 profile；短文本长度，实际 held/keyboard focus 每步检查；单屏全局导航约束，有限 Esc/Tab/箭头等；禁止密码、任意快捷键和控制符 | 无；C3 不依赖 `confirmed=true` 的旧泛用保护字段确认机制 | 保留。旧 fallback `types_into_secure()` 无绑定窗口时保守拒绝；实际 C3 正向焦点输入走专用 c2_key 不再套旧泛化密码检查。缺 AT-SPI 证据是技术不可用，不是要求用户多次授权，也不能猜输入位置 |
| 屏幕绘制 `Client::run_c3_circle/run_c3_annotation`, `c3_annotation_core.rs/c3_x11_mark.rs` | 同一 C3 scope、真实 display witness、native negotiated capability、当前 frame/geometry，严谨 primitive 范围、局部密码经理隐藏区域避让、明确非交互 input mask、实际 mapped receipt，TTL/Stop/帧丢失清理 | 无；schema9 已披露圈/笔触/文字公式/擦除撤销 | 保留。展示能力不能扩大真实键鼠输入权限。无字体/渲染器/有效帧是展示技术不可用，不应要求重新授权；现有 native common input-block guard 暂时也禁止绘制，若后续独立无输入呈现设计需改，应单独验证 Stop 和不恢复旧动作，不在本次取消安全门 |
| 急停、scope invalidation、handoff release `Client::release_is_unknown/input_blocked`, `owner_scope_current`, `poll_user` | 确认泄漏/held 或未知 release 时不能开始新 physical；用户 Stop/revoke 优先，cleanup 不以成功效果替代 release proof；scope 明确变更则停止旧 owner | 无额外授权（明确 revoke 后重新允许才 review） | 保留。临时技术 unknown 不等同永久撤权，也不应封锁只读模型理解。已经同意的 scope row 继续存在；不要制造自动同意或让用户重复勾选消除技术错误 |

### 重复检查与错误归因

1. **人层面重复**已定位到向导：`gates/launch` 原先强制 checkbox=True，`commit` 即使 store.matches 也先要求 confirmed。正常运行的 `InteractionConsent.enable` 已经正确复用旧匹配 row；直接原生 Gate 自动握手无需再弹任何第三个确认。修复只改变向导显示与精确复用入口。
2. **同一 API 调用内重复的逻辑谓词**可以后续收敛为单个只读 owner snapshot/helper：`DirectNativeLauncher.ready` 调 `os_permission`，`os_permission/_capability` 各查 `selected/_evidence/_base_current`；Rust 各 C3 handler 重复 owner/mode/capability/guard/frames held/input_blocked 检查。共享一次无 await 的证据快照可减少重复 I/O 与状态不一致；但启动→发送→claim→native post 的跨 await / OS 变化后的复查是独立 TOCTOU 边界，全部保留。此次没有修改这些运行时安全检查。
3. **技术失败被误叫作未授权**：`owner_scope_current/current` 当前把 `store.current` False（底层有 busy/unavailable/mismatch）及 `_preflight_matches/_ready_matches` False 一并报告 scope changed/authority lost。应分为实际范围明确变更/撤权 与 临时无法核对/owner 技术不可用。继续 fail-closed 禁新物理即可，必要时退场保留 durable row；不能因为临时锁忙就写撤权或让模型认定用户没有同意。另 `FirstDecisionHost._complete_multi` 的 `tx.accept(None)` 一律 route_not_authorized，可能是 stale task/ref/veto/状态比较，不等于 scope 拒绝。此部分由原 Host/Engine 修复线处理。
4. 已修复两处 GTK 键盘 admission 通用提示与麦克风 busy 提示：显示入口/会话正在准备、文字尚未接纳或状态核对，**未接纳不等于撤权**。如果真正 scope changed，走独立标准 native review，不用通用失败文案要求用户猜测授权。

## 验收建议

- schema9 首次确认，与旧 schema8 / C2 不继承。
- 同一显示器/receivers/presentation scope 重启、关麦开麦、键盘口述、跨应用操作不再勾选；多屏重启仍选实际同一已批准签名。
- 用户选另一实际显示器/改变 scope、撤权或更换档案后不能复用；陈旧 review snapshot 或 marker 变化时 launch 必须失效；服务暂时不可用只能提示重新核对。
- 实际 Stop/release unknown、密码/无法证明真实焦点、坐标越界、native receipt 错误均继续拒绝物理操作且准确说明原因。不能由模型绕过这些真实 guard。
- 未执行真人桌面验收，此修复仅软件回归。保持 schema9 与原始 native 协议、main、已保存里程碑不变。

软件回归：原安装向导、麦克风投影与持久授权三套共 **52/52**。含 schema9 同一范围无需新勾选、保存 revision 不变、另一显示器拒绝无确认、历史撤权 snapshot 与新撤权 row 不能复用、保存显示器按 exact canonical 恢复；已有 Node 24.22.3、纯软件测试，未开启真人应用与麦克风。
