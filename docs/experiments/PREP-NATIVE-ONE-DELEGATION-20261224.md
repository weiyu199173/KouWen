# 下一轮：同一次原生委托的纵向接通准备

负责人确认当前轮收尾后，开发重心回到一条可体验的 Linux 原生委托：
**听见 → 看见指代 → 同一任务理解 → 一项明确监督操作 → 新画面核验 → 原小黑洞气泡/详情**。
不是新增阶段、第二个 Agent 或另行设计 UI；CORE、七阶段 56 项和 R7 不变。
原 2.2 正式准入仍红，2.7 未签；已有 2.1 发起、语音独立听写、local point、
双图 SDK 回环、受控窗口实际输入/读回、文字/Team 简报、持久观察均只是各自已证片段。

## 先做可见的一条，区分两层证据

1. 独立隔离本机 QA 启动器使用原原生 GTK/WebKit 浮球、原网页/Host/本机 HTTP、
   原实际 Capture/本地 ASR 及已准入同一自有测试窗口指针、屏幕观察和实际输入。
   用锁版 DSH SDK 的固定 127.0.0.1 虚构收件，实际监督一次简单按键/点击，
   自有测试窗可见变化，新画面读回核验，再由同一原宠气泡/任务详情说明实际结果。
   本机替身证明消息路径/权限/操作，不证明真实模型读懂指代或陌生软件泛化；
   实际用户麦克风仍需在明确本地许可后主动开启，普通话语/含糊语句不能偷偷
   转为权限或指认。已有公有声样音测得的 ASR 不冒充真人发话/理解。
2. 以上同一入口稳定后，另由用户明确批准一次真实视觉模型测试。
   限制在这一个自有虚构目标窗的必要确切图像/确认文字，同一次 task/revision/turn，
   不采集真实用户桌面或外部应用，不传原音。不由历史 key、旧文字许可、点证据
   或生产开关推导真实图外发与输入许可。受控且可计数的请求/响应、作用和新画面均
   记录，真实模型理解只在真实回复及独立核验后签该样例；不据此自动签全部 2.7/R7。

## 可复用现有入口与最小接口

- 原 `desktop/host.py` 已有 VoiceController / draft 及精确
  SpeechWitness（普通受邀起声先暂停旧任务），私有一次性 draft 取用；
  Native DSH text-only 模式与原生 voice-only 当前仍互斥。不能仅删去 CLI 安全门。
  QA 显式装配同一 Host、Assistant 独立本机档案、ScopeAccess 和确切可信源，
  不从 HTTP 参数/任意模型临时注册 source/device/receiver。相比创建另一款
  产品，优先复用原 `make_server` / native runner / 私页交互。
- `desktop/dsh_visual/point_sources.py` 的 PointSlot/PointFeed/PointTurn
  已认同 app + task 对象、Capture segment、utterance、时钟、BoardSource、
  Surface 证据；source owner 组合真实 Capture、局部自有指针及原帧来源，
  用实际 ASR 草稿并同一可信明确指认操作形成语段证据。普通起声暂停、
  控制/歧义/改口优先，不能由 VAD/ASR 模型擅定 scope。
- `desktop/dsh_visual/pet_scope.py` 的原 Point scope 仅返回本机图，
  turn.close() 清图，新 scope 同样会退休旧 token。
  下一最小接口需在明确授权内提供**只读临时配对证据接力**：同档案/项目、
  task/revision/turn、来源/语段、确切自有窗代际；无独立观察来源而只有
  合成标识就报告缺失。结束/超时/离开原审阅/换任务或改口清除。新增实际
  外发/输入许可分别由原 Host 私页明确申请；不得沿用 point grant 或仅
  因前台配置已准备而隐性允许发图/输入。所选范围应真实匹配自有窗像素，
  未证明窗口裁取的系统适配器仍不得承诺窗口级权限。
- 继续用原 `run_linked` / `supervised`、BoundScreen /
  ForegroundScreen 与 DispatchReceipt 输入账本，原私有页面新鲜 presence、
  确切 owner 50ms 窗、持续 scope、逐步监督和独立读回。需接通
  `packages/xk-agent/reference-pair.ts` 的 speaking/current 角色证据
  和既有官方实际双图回环；当前正式 VisualModel/_Receiver 的单帧闸
  不能以另加图片 JSON、复用旧票或弱化现有白名单而绕过。实际双图、
  后读帧分别有明确传输范围和当前许可，最后出站字节与净化像素/角色相符。
- 真实作用的独立新帧不能复用历史指代图或模型自报。只有确切输入账本、
  作用后真实新画面、目标级监督确认的事实进现有气泡/任务详情；
  X 只关闭简报而非撤权、Stop/改口后迟到不得新增图或输入。既有
  流式简报最多三条、固定终态规则不变。失败、断连、可能已投递或账本
  写入失败按既有未核实语义，不重放；观察历史不能恢复执行许可。
- 优先最小一次正常目标、一次 Stop/改口反例。未观察到目标效果就
  明确未通过，不以 mock 合成回复或测试数量推断真实产品闭环。

## 当前官方视觉目标与成本/权限门（2026-12-24 核对）

[Vision](https://api-docs.deepseek.com/guides/vision/) 与
[Anthropic API](https://api-docs.deepseek.com/guides/anthropic_api/)
确认当前 `deepseek-flash` 支持用户/工具结果中的 image block（base64、URL、file）。
官方已由最新 Flash 接替旧 vision-exp 模型名；文本单项实测不证明视觉。
[Files API](https://api-docs.deepseek.com/guides/files_api/) 指明 Anthropic
路径 `https://api.deepseek.com/anthropic/v1/files` 与
`https://api.deepseek.com/anthropic/v1/messages`，文件引用需
`anthropic-beta: files-api-2025-04-14`；
[Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing/)
与 Vision 文档确认图像作 token 一并计费。锁版 SDK 0.3.0-rc.4 的
已有实际隔离双图能力仍须连接上述原 Host 严格接收方/实际最后写入核验；
同域 Files 与 Messages 均明确展示，不能以停止撤回已送达内容，
不宣称留存时间或实际金额硬上限。首次真视觉的具体允许张数、
请求次数/输出 cap、时间、收件方、输入动作和文件留存知情需单独用户
同意；key 必须由用户在本机私有受控入口输入，绝不进入对话或公开库。

本轮仅规划，未启真实服务或设备，未调用 API，未改变正式默认。

## 第一接线步（非完整闭环）

锁定当前已合并的 main `248de740868ece5dda063f0e3c5f9c26d7cc2d19` /
tree `d909311d5bfa00084d5329e33a4270183ab227e4`。复用独立点源时钟
8dd250d、原本机双角色组件及非阻塞私页准备 4849508；旧原生历史 4d55eeef
和官方调度223442证据保留，不把它们当本轮组合成功。

原私页明确选择双图核对，真实 HTTP/原 pet.js、bridge.js、task-review.js
和两页原权限挑战（测试DOM，不是实机）连接原 PointPairReview；
第一次未通过：原桥漏了本次确认的已知 ACK 命令，既有两张图出现但没有
得到终态，窄补后同合成点源正常得到本机确认、2渲染/2借用、真屏和输入
租约为0。普通 point 原正例独立仍通过。原准备的组件12/12与JS
受影响66/66，另新增 exact-visual-terminal 简报测试28/28（选择集重叠）。
合并后的原 Host 和 Scope 组合41项因本机依赖链接在保存工作后未恢复而
8项未运行（33通过+8跳过），恢复原锁定依赖后仅定向真实SDK的 Files send、
同图内联 input和逐步拒绝3/3；不计未跑的5项通过。没有真人、真实模型或
真实设备验收。本次新 handoff 仅显式受控 QA ceiling，可从同一私页已确认
本机点证据申请另范围、独立 scopeId/截止/原自有窗见证，不复用旧点许可。
未来源 owner 组件完成后才实证其 Capture 确实释放、同一原 Host
的后续独立监督点击/读回实际接通，与仅本机两图角色核对区别。
