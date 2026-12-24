# 原 DSH 模型看屏请求与真实父授权接缝：独立合同（2026-12-24）

状态：只记录当前架构与下一窄切片验收，不是新增功能，也未调用真实API/设备、未创建 mock 父 owner 或另一个 Host。基线 main `a45c244eb96f4403e71802e0024e4da8840f728e`。原真实首验3ffa及用户对真API的单次批准不扩大。

## 已存在的分层（实际源码静审）

- `desktop/assistant/pet_preview.py::PetPreview` 是原 Host 一个 exact Attempt。prepare/start/cancel 比较 taskId、revision、offerId、Host/profile/selection、原 SQLite 当前性；启动无实际 provider 时只到原 `awaiting_permissions`。原 `bind_scope_veto` 只剪短已绑定的一个 voice Attempt、返该Attempt自身一次性 stop.setter，不能制造父许可、配置平台或真实效果。
- `desktop/dsh_visual/pet_scope.py::ScopeAccess` 是应用配置天花板，**不是用户同意**。原 private scope prepare 仅在合法 mode/原 Attempt 后可采目标身份并形成 offered；不是像素或操作证据。scope/grant/step/presence 分别要求同一原 task/rev/offer/scope/action/presence proof。实际设备/中继需原 live/独立 freshness、目标 Surface、页面 witness、有效的 per-step 批准及 P0 独立效果/读回。旧 30/15/90 秒以及外部 cap 只可缩短，不能通过 renew/heartbeat 延长。
- 原 `desktop/pet/web/task-review.js` 对实际交互做 isTrusted、pointerdown/click 的同一 owner/version/可见焦点核验。`desktop/host.py` private HTTP 还有本机 origin/key/唯一JSON及精确字段约束。**这并非服务端独立证明物理本人手势。** 若代码已经持有私页 key 和 valid token，不能依赖 JS isTrusted 来宣称其无法直接 POST；模型/SDK/普通 renderer 输入不得获得这些凭据、私页路由或父许可创建接口。自动 presence 是 liveness 不是同意。现普通 natural voice HTTP 明确只开放原 voice_capture/attention/Stop，不为 proposal 放开其他特殊命令路由。
- 原 `packages/xk-agent/desktop.patch.yml` 明确禁FS/bash/pwsh/外部资源/工作目录上下文/自动 retry；原 Team 是内部任务工具，不是系统输入。视觉 `scope_relay.py` 的原受信接收方与 frame/geometry/hash/goal/截止/单轮协议要继续保持；普通模型 key 不能派生视觉接收器或新外发。
- 原 `desktop/voice/continuous.py::ContinuousSpeechSource` 具有 pre-token stop latch，start/capture/current 看原具体 source/token/epoch/有限时限；stop-before-start 不触设备且 release_known 有真实未开始依据。普通 ordered_pcm 是本机受控文字，不是 ADC/指认跨模态时钟。`desktop/native/takeover_scope_projection.py::ControlParentView` 是消费 exact 原 input Scope/真实 claim/owner/source/闭合事实的只读投影，不是父授权的创建者。已合 fixture_control_parent 明确 test doubles only，不能转称实际本人授权。

## 计划中的窄接口（非已实现）

A：真实锁 SDK 的明确 fake-only profile 可自主选择 0/1 次 `request_desktop_scope({need:'observe'|'operate'})`，仅有限请求类型；不接受坐标、URL、任务/票、目标文字、权限/接收方字段。仅真实该 root 的工具调用及完整同 task/rev/turn/request terminal 可让原 Host 保存 proposal 事实；模型正文自述不算工具。没有实际父授权，不创建 ScopeAccess/Attempt/设备；显式 fake-only 非 text-only Host 的 `_platform=None` 即使本人通过原 prepare/start 也只能 metadata awaiting_permissions。

C：原可信 native 现场风险确认事实，未来由真实 native 本人交互产生；内部 exact Host/app/project/selection、已配置 platform/recipient、绝对有限 deadline 及单次 offer/owner，不能从普通麦、KWS、文字、renderer/HTTP字段或已有 Scope 派生。范围内临时静音保操作/父权，仅原 source 实际释放后新 capture epoch；exact Stop 只任务、关麦/退出立即父 veto 阻断相关操作。当前真实 native 风险确认 UI、实际设备身份/真实父入口未验，禁止冒称完整可用。

## 独立验收负例（待精确接口固定再跑）

1. 不配置父 grant/无实际本人风险手势，即使模型提出 observe/operate 或 ScopeAccess 天花板已配：最多“待核对请求”。0实际 scope/私票泄漏/device/模型图外发/输入。父许可不能通过 renderer status、HTTP 字段、同意文案、普通 voice_capture/attention、heartbeat 或 fake token 兑换。原 metadata-only private review 不等实际开窗取像素。
2. SDK tool exact root 与同一 current one-shot request；错 mode、extra coordinates/URL/recipient/IDs/授权 bool、未知 tool、子会话/非root、同调用重放均拒。模型文本仅自述需授权或已完成，不产生 proposal/许可；真实完整允许的 tool observation 与当前终态独立验证，禁止把等待/错误/不完整/无法归属当真实请求。
3. late terminal 或旧 task/rev/turn/request、改口/Stop/parent.close、接收方/平台/selection/profile替换、绝对时限过期，不能更新当前 proposal 或旧 Attempt/Scope/step；确保在 current 验后到 publish/设备使用之间再核 exact 独立 veto。原私票不跨根、不可重用、不进入 SDK envelope/文字。不能为无设备 proposal 放宽原 natural voice HTTP 全路由。
4. 真实父 offer 已显示但取消/过期/替换或关闭，晚确认即使格式正确也不签真父对象；前置 source request 后尚无token时关闭，原 source start/late-open 必须被 one-way latch 否，0真实麦。外部 current callback 失效或未知不可续用；绝对 cap 及 Scope 自身15/90秒都不可因页面读取/新提议增长。
5. 既有有效父权内：旧 source epoch 撤而任务仍在，不自动结束；release 未知时禁止启下一源，旧 resume/老 ASR/旧画面或晚输入回执不能恢复权限。exact task Stop 不误撤父权/其他任务；彻底关闭父许可立即先撤相关尝试/源，再做独立 release/效果核对，不能虚报撤回已送达内容。

本文件只是方向/可复现实证口径。待 A/C 精确源码冻结，优先原模型工具实际本机 SDK 回环、小型原 Host/父事实反例；如果缺真实 native 要求则明确未验，不构造另一个 fake owner 冒充本人或要求用户重复真试。前期 SDK/语音/历史/三泡已经有证据，不重复整套。当前云 offline，不为静审重装依赖。

## 两个已冻结独立组件：原失败与修后实证

### C：内部父风险事实，不是本人真实许可

原 `25ec5893489d5eef39b67301d13ab651ad68e612`（native_parent_risk.py blob `c92a0223529d2a9c85f0bb9a6a40a46b8c946323`）。主体 exact owner/creator-thread/displayed offer、取消、deadline、event veto、配置与接收方边界静审正确，但原档案身份缺口真实复现：复用 C 原 test-only native owner 与实际临时 Host/SQLite，复制虚构SQLite到同目录另文件再原路径 os.replace，原 Assistant 对象保持但 `_profile_file_current` 从 true→false。旧 risk fact 仍被 read_current 返回、withdrawn=false；真实设备打开/lease/model构建均0。没有把此红误称已实际赋权。独立可复跑测试 `desktop/assistant/test_native_parent_risk_profile_independent.py`（blob `863ee46b107b95bee3995ff407b25a7acb0419c0`），直接复用既有合成 fixture，不创建另一个模拟 owner。

修订 `bed7a3a9c476780edfd8db1de2beaebb0e2aa433`，原 path/dev/inode 与 `delegation._scope` 每次检查并保守否决。生产 blob `cacc37c137b871d3bea5b79b37a7a014340ab044`、原专项 blob `0f4e51924e50ae2422ea42cffb86b9dd15ee5aad`。独立从精确 Git archive 执行原12 + B替换反例，**13/13 通过 0.112s，0 fail/skip**。原反例确认已撤回且不能重开旧事实；原项目、receiver、owner、thread、display/offer、时限、停止与关父分离仍通过。真实 native 风险确认界面/真正用户/父权/设备尚未接，不用合成回执充当人本人。

### A：官方模型工具 proposal-only 的独立元数据门

精确原 gate `5908dd9fe34357235dc0caccf4ef09ce6d5696b8` / blob `98e000006129f634c0330d300f76fe0b3df46229`。独立 `packages/xk-agent/desktop-scope-request-independent.test.mjs`（冻结 `7c2830c8515bf16de291b0630121007dd23004eb`，blob `a034639acac72d64a5a5af3dd8e048f9fe82b998`），实际原/修后纯 Node 24.24.0 使用已有锁 SDK 依赖只读，无网络/模型/设备。

原 **5/11**，六项真实反例（合成 exact事件形状，不是实际SDK伪造的记录）均错误返回 {need:'observe'}：
1. 无首根matched receipt。
2. root初始receipt/step之间序号重号。
3. 先前error终态被随后completed覆盖。
4. 已completed后另新step/public message/end。
5. finalResponse不等实际最终公开text。
6. 终态后新的根inbox。

修订 `eae93b481314071cffdc5458cf8bda0c16e1417d` blob `db876aed50cc189f86c4467ab30df064474cbbec` 借用锁rc4 Activity.record 确认的实际同根 wire order/首receipt/最终 last assistant text，真实独立同合同 **11/11 通过 243.875ms，0 fail/skip**。合法直接文字自述返回 {need:null}；真实exact一次工具成功且两stream才返回only need；额外权限/坐标/URL/ID、错误root/definition/root call/token、abort、重复/未settled/错ACK、坏原始JSON重复key、错误toolCallId、未知不完整终态均拒。无关后置idle不创造/破坏已证结果。此仅纯 gate/terminal 验证；A实际锁SDK合成服务测试另存，不混入本11。尚须独立核原 Host 同root/rev/turn/私管 request 及旧 Stop/late/no actual parent 时绝不起 Scope/Attempt/device，不声称已真实操作或授权。
