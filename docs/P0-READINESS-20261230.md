# P0 首决策与麦克风整改

## 2026-12-30 P0 首次真人键盘入口阻塞（RC.1）

- 本人完成图形向导后，实际点击键盘得到“首决策服务或本次授权尚未就绪”提示，未进入编辑框。官方配对进程存活；只读布尔检查发现 native-listening-provider-status.ready=false、没有 recipient。实际 A 回答尚未发生。麦克风仍关闭；本人另反馈实体麦克风按钮配色异常。
- 代码定位：InstalledDirectLauncher.selected 要求经签名的原官方 ASR recipient，即使当前键盘 P0 禁用 D。桥之前在 appReady 仅探查一次，且初始化阶段任意配置刷新会永久撤销从未发布正向证据的 speech lane。该代码缺陷是可复现的候选原因，不能断言就是本机唯一原因；官方 API 配置等仍须复测。
- 修复候选：先于任何正向签名状态，在同一原官服务做限次元数据等待（2 秒/最多 30 次，无 ASR、无密钥解析、无额外模型请求）；配置变化使旧未完成探查失效。已发布正向状态后原撤权严格保留，退出始终撤权。严格 recipient/地址/原官模块校验不改。本地插件 preview.9 仍锁 rc.1。未将键盘伪装为已授权语音，也未绕过原有 Host。
- 原生可信麦克风 GTK 控件去掉旧金色独立皮肤；由同一 VIS CSS provider 负责四配色 × 深浅模式、开/关/等待/未知以及系统高对比，保留手势校验；提示按钮本地化。软件实测 GTK 与 Host 回归 99/99，Node 27 项 26 通过/1 可选跳过。真实安装、签名就绪、键盘 A、开麦、输入、耗时均待再验。此工作在独立测试分支，不合 main。

## 第二次真人复测及独立键盘授权

- 更新桥后，真人键盘仍被相同就绪条件挡住，官方 ASR 签名状态仍未就绪；负责人确认叩问自有 API 和官方 DSH API 均已配置。API 配置本身不是已证实的失败原因。
- 真正纠正入口依赖：限权 P0 使用显式 `--native-keyboard-only`，同一直接首脑和原生 Host，不另建 Brain。持久授权 schema 4 明确 audio_receiver=null、microphone=none，只允许不带输入、不带 D 的范围，保留已选显示器和原生系统许可。旧 schema 1–3 保持原有编码和真实 ASR 前置条件。新范围绝不能授权真实 ASR 或复用为开麦授权；真正语音阶段仍须真实 ASR 接收方。
- 原生键盘独立使用已配置的叩问 DeepSeek API，不依赖 DSH ASR 或 DSH 模型凭据；不调用 DSH Session，麦克风控件本轮禁用。官方配对/实际原生 owner 仍须真实启动。模型回答与实际费用、延迟仍待真机验收。
- 软件回归 52/52，包括真实 Host + 合成原生 owner 的 ASR 缺失时键盘接纳、授权 schema、禁止输入/D/开麦、撤权；旧语音权限及首决策回归未降低。真人复测待继续。

## 首次真实 A 路与当轮整改（第三次测试）

- 两次真人键盘：匿名 Host 计数 admitted=2、reserved=2、requestWritten=2；首脑实际 HTTP POST=1、完整 SSE=1、A terminal/published=1；第二次未获终稿。第一次接纳至 A 发布约 3009 ms（单样本，非 P50/P95 性能结论）。无语音、D 派发或电脑输入。第二次故障独立整改，不能视作真实连续问答通过。
- 负责人明确：叩问独立首脑 API 与 DSH 用户可选的工作模型配置严格解耦。用户在引导最后一步确认的精确接收方与屏幕范围直接写入现有原生授权表；同一次启动的 Host 使用相同 canonical scope、版本和撤权标记，不再出现重复确认。仅允许真实可信 GUI 复核；CLI 参数/渲染器不授予权限，选屏变化或撤权竞争拒绝，系统许可及真正语音/输入授权不受影响。
- 本次单独授权整改 22/22 软件回归通过，包括已确认引导后实际原 Host 无二次对话框、零开麦、复用同一持久授权、显示器变更和撤权竞争。真人复测待进行。

### 原生 GTK 可见界面整改

真人截图发现原生输入框 CSS 圆角外仍有矩形边、发送按钮过重、外观子菜单背景异常。复用统一 VIS token，实际顶层 GTK 输入窗口、向导、通用对话框及每级菜单 popup 使用自己的圆角边界与点击区域；发送箭头采用低饱和强调，未选菜单用实体阅读底板、选中才加色调和对勾。目标机 GTK 样式、圆角区域及原有手势/向导测试 30 项，29 通过、1 跳过。无授权/任务逻辑修改。用户真实视觉待复验。

X11 轮廓补验：GTK 自报 shape 不足以证明服务端显示边界，进一步接入原项目 XShape 并验证真实 X11 bounding/input shape 四角不覆盖、中心和边缘中点保留、最大化恢复矩形。回归 30 项 29 通过/1 跳过，仍待真人目测。

### 回复气泡、可读详情与持续动画

- 原首决策气泡误走 tasks 路径（当前设计重定向官方工作台）。改为点选同一真实回执的本地只读详情，完整正文可滚动，普通回复/本地状态只显示正文不显示内部序号；不影响三槽、任务身份和关闭按钮。拒绝提示明确是叩问本地状态，不冒充模型回答。
- 原 VIS 状态不认识真实 A 完成回执的部分投影，进入 uncertain hold 后停止调度。仅精确匹配的真实 A 终稿映射原完成/待命状态，未知仍未知但保留低频环境动效；真正 Stop/隐藏/减动态语义保留。不冒充成功。
- Node 109/109；目标 Linux 离屏实际 WebKit 加原生几何脚本核验气泡、滚动详情、关闭三处热点与正文；八主题回归通过。原 canonical 光学模型未改，生成器复跑无产物差异，27 状态/216 边框/181 视角/3 旋转通过。真人视觉待验。

### 两次连续键盘的本地帧租约竞态整改

- 定位并用原 Host/NativePipeOwner/ComputerSession 精确复现：首次 A 正常，第二次保留屏幕帧到实际发送之间收到合法新帧，旧 lease 失效，第二次在 provider.stream 之前返回未接纳。这与真人计数一致，但原真机未记录局部拒绝类别，未知是否为唯一原因。
- 在原 v2 同一输入、同一范围、原 deadline 下，仅当已证明未进入模型流的帧失效，可一次重新保留同一映射/代次的新帧并取得 Host 确认；不重发已开始模型 HTTP、不可重用旧 nonce、不无限重试，精确 Stop 跨续订仍有效。第二次换帧则拒绝，保持授权和真实核验。不增加正常路径模型往返。
- 软件红转绿：两次各一次合成 POST 和严格 SSE 终稿；第二次新帧字节正确，旧图不发。68/68 原链回归与 33/33 Host 扩展共 101 项通过。新增匿名 prePostFrameMiss/prePostFrameRenewed 计数。联调环境离线重建轮子，与旧轮比较仅四个已复验模块不同，已安装并逐模块核验实际 import 内容，旧轮保留回退。未实测第二轮真实服务、画面与延迟，待本人复验。

全部上述改造整合后，在实际已安装的联调 Python 包上运行引导、GTK/X11、离屏 WebKit、原 Host/owner 联合回归：32/32 通过。首次未加入测试夹具目录导致一个 import 错误，按实际包先导入、仅附加测试夹具目录后完整复跑通过；未降低标准。正式向导已重启，等待真人连续不同问答、完整气泡、动画、授权与视觉验收。main 未合入。

### 中文输入法

真人发现键盘框无法切换系统输入法。真实环境仅检查标准输入法变量：引导含 GTK_IM_MODULE、QT_IM_MODULE、XMODIFIERS，隔离 Host 缺失三项；目标机 Fcitx5 和 GTK 插件存在。将标准系统 IME 选择/会话变量纳入严格桌面 UI 子进程白名单，保留私有档案 HOME、密钥隔离；不透传任意 GTK 插件路径，不修改用户输入法。19/19 软件回归；实际新隔离环境下在未映射 GTK 窗口选择 IMMulticontext，返回 fcitx。真人切换、组字及发送仍待确认；不重装系统组件。

输入框关闭行为：原 GTK Dialog.run 强制模态，阻断右键菜单和外部窗口交互。改为原生非模态单草稿，Esc、切换焦点、点击黑洞其他区域/右键菜单、重复点键盘、父窗口关闭均只取消未提交 ticket；右键仍进入原菜单。短暂焦点往返不误取消，IME 预编辑期间不误发送候选词或把 Esc 当关闭。明确一次发送仍要原可信手势/Host 校验，无全局钩子。21/21 软件回归通过，真人外部点击、组词、右键及连续问答待复验。

## 真人键盘 A 与真实桌面感知通过

- 本人确认三种不同自然问题（问候、常识、桌面感知）显示和答复正常、实际桌面识别正确，点击气泡可读详情。匿名本机退出计数共四次独立文本接纳、四次 HTTP POST、四次严格 SSE 终稿、四次 A 发布；零失败、零重复 POST、零开麦/ASR、零 D 派发、零原生电脑输入。
- 四样本真实延迟：接纳到 A 发布 P50 2.119 s、P95 3.133 s；模型发送到首 token P50 0.937 s；压缩帧中位 14,998 字节。小样本基线，不能推出性能目标已完成。
- P0 键盘真实 A/只读桌面感知阶段通过。语音、C 路输入及效果核验、D 路真实 Session 和多任务尚未真机验收。详情仍需改进阅读层级与点击气泡后的自动收起。

### 详情阅读交接

点击首决策简报后仅收起该卡片，不取消任务；在原唯一阅读面板以紧凑标题、轻量圆形关闭按钮、明确「你 / 叩问」角色与可滚动正文区阅读。问题取自同一 Host 已接纳输入的内存回执，不使用当前编辑框内容，不加入持久日志或模型上下文；权限范围轮换立即清空，原任务权限和三槽不变。实际目标机离屏 WebKit 验证卡片退场、问题/答复字面显示、标题、关闭尺寸、滚动与 native hit-shape；97/97 Node、14/14 Python 通过。新样式本人待复阅。

### 主线验收范围

01:23 负责人授权小阶段合入。以最新 main 4e388f1 为底，仅整合上述 P0 键盘、同范围原生授权、输入法、非模态编辑、统一 VIS、详情及一次未发送帧租约续订；不合并 RC.1 官包/桥适配、ASR 预热实验或自适应噪声底。保留 main 原版锁及原历史证据；实际 RC.1 环境与测试分支独立保留。此非 R7 或整套统一语音闭环验收。

隔离 main 整合树复验：109/109 Node、141/141 Python（实际安装引擎包、原 Host 与合成 native owner、GTK/X11、离屏 WebKit、原官包锁断言）。无真实云请求、无真人输入或设备操作；主线未引入 RC.1 独立兼容代码或改变原音频能力默认值。

### 真人详情复验与下一阶段

01:30 负责人人工确认新版详情与 P0 整体通过。实际只读视觉答复及原输入分别在详情展示正常；该轮匿名计数 1 次文本接纳、1 次实际 POST、1 次严格 SSE 终稿和 A 发布，零语音、电脑输入及 D。加上一轮 4 次，连续两轮共 5/5。
01:31 明确下一轮同时保留键盘和语音，统一首决策；静音/关麦不得使键盘不可用，不切换手动语音/键盘模式。先在只读屏幕、禁 C 输入与 D 的范围内核对真实 ASR 及持久授权，真人主动开麦；安静、短问、停顿续说、连续问答、静音时键盘、恢复、回声和撤权依次验收。不以键盘成功替代真实 ASR 证据。

01:42 负责人确认真人拖动、气泡与详情全部通过。原生周边界面改为以实测黑洞边界定位，空间不足时自动翻转周边而不移动黑洞；阅读窗与三槽不会覆盖主体。48/48 本机软件回归后真人复验通过。独立语音联调候选继续保留；退出向导整改和 ASR 仍另验。

01:42 负责人确认上一版真实拖动、气泡、详情和键盘阶段通过。最新一轮匿名退出日志又有 1 次真实 A 终稿（累计三个测试轮次 6/6）。另反馈用户主动退出叩问后启动向导自动弹回。实际之前退出码为 1，旧向导将任意非零码解释为启动失败，即使用户已经正常使用；确切退出清理异常仍待进一步核实。修复为原生菜单/窗口关闭明确报告可信本机退出意图，向导收到该意图后不弹回；真正启动失败仍可修复重试。原进程退出码单独保留、不把退出意图当作硬件/租约释放证明。35/35 软件回归通过，实际主动退出闭环待复验。

## 真人语音 + 键盘并存 · ASR 预检

- 负责人确认进入 ASR 阶段；现有键盘和只读视觉不得被语音模式取代。实际官包 RC.1 已配置 API，先做零采音、零模型提交的配对预检。
- 新 bridge preview.10 仅显式诊断时记录固定就绪阶段，不记录原异常、凭据、原音、内容或身份，现有签名 recipient 和原授权不变。实际离线安装通过、18 个文件与源字节一致；Node 28 项 27 通过/1 既有可选跳过（新增诊断负例无 resolve 调用）。
- 目标机真实官方工作台配对预检得到 services_missing，未得到签名 ASR recipient。已校验 RC.1 官包自带语音输入 bundle 中文 README 明确该功能默认禁用，需在官方插件管理启用「语音输入」，已有 API Key 可用云端识别。下一步启用该官方 bundle 后重新验证真实 recipient；不下载本地模型、不凭此宣称已开麦或转写成功。

## 负责人确认 · 独立 ASR 直连及中文自然表达

01:51 明确接受移除 DSH 工作台语音中转，叩问使用自己的 API 直连官方 DeepSeek `/v1/tools/asr`，专业 DSH 保留独立；01:55 认可同一次首决策理解中文口语、重复、明确改口，保留否定、数字、时间、人名及约束，影响目标的歧义才澄清。历史工作台 bridge 诊断保留用于恢复，不作为新 P0 语音默认入口。

- 实际已校验 RC.1 官包公开 provider：单完整 PCM16/16k mono WAV multipart file、固定 `/v1/tools/asr`、30 秒 timeout、64 KiB 响应、`text` 与可选 `duration_ms`；旧 fixture 的 request_id 不是官方必要字段。新独立直连严格 TLS/固定 SNI、无代理/重定向/重试，实际封存段和原 source lease 仅一次请求，撤权和静音关闭当前尝试。原始转写仅由既有 ContinuousSpeechSource 生成精确 ListeningFinal 并由原 Host 接纳；无本地音频落盘、无额外模型规划。
- 复用原 CompanionHost、原 NativeFirstApplication、DirectNativeLauncher、Capture/VAD、唯一 native owner、HostFirstIngress。独立 P0 exact gateway=None、不启动官包、不需要 DSH 正常退出或安装就绪；公共旧 typed/voice、D、真实电脑输入保留关闭。真实一次范围授权含 ASR + 首脑 + 已选只读屏，默认不开麦；键盘随时保留，静音不取消已接纳任务；原 paired/D 路历史入口保留但不默认使用。本轮限制仅是真机阶段，不是最终产品边界。
- 两种原首决策契约统一加入同次自然表述理解规则，不改变输入原文、route JSON schema、任务归属、首帧租约或模型往返次数。实际引擎轮离线重建，和此前轮仅两合同模块及 RECORD 不同，SHA256 83891070dc5f7d9cc453c1f34ed352b0ac0b5aab89e831a4d34936776b1552a3，精确实际 import 已核验。
- 关键软件回归 26/26（原启动向导、真实本地 TLS、原 Host/owner standalone、同一 owner 的键盘与语音、静音和恢复）。真实本地 TLS 6/6：两段各一次 POST、静音零请求、严格响应、不重试、撤回/释放；新原 Host 2/2，未调用真实 ASR、麦克风和电脑输入。待真人验证真实 API Key 兼容、VAD、ASR、中文改口与全链路时延。

01:58 实际已安装引擎包扩展回归 181/181 通过（先前 162 项执行中仅原夹具 tests import 缺路径，补原测试夹具路径后全量复跑；未修改或跳过失败标准）。已启动独立语音＋键盘新版向导，不自动开麦、不启动 DSH，等待负责人用真实 API 和真人语段复测。

## 02:04 首轮独立真人 ASR

- 本人报告第一句自然语音真实转写且得到回复；首次键盘发送弹出本地未接纳，随后两次中文改口尝试看似没有答复，仍显示聆听。退出匿名汇总（非逐句归属证据）：语音 9 次接纳、9 次实际首模型 POST、9 次严格 A 终稿且发布，0 次 DSH 启动/派发与电脑输入；键盘接纳 0。最近一次开麦 8/8 语段封口、ASR 及 Host 接纳。不能倒推用户的每次指定改口都被正确合成或回答。
- 当前基线：最近开麦最后有声观测至封口 P50 774 ms、P95 808 ms；ASR P50 1.771 s、P95 2.356 s；全部 9 样本语音末次有声观测至 A 发布 P50 4.721 s、P95 6.623 s。小样本绝对值，未宣称相对历史目标完成。真实退出意图 marker 出现，进程不再存在；实际退出码仍为 1，未证明清理无异常。
- 真实 ASR/首脑计数无失败，发现可复现显示堵塞：原三个固定 A 气泡一直不腾位，即使其对应回执已退出 Host 最新三条窗口，后来已发布答复在队列积压。只让离开 Host 当前回复窗口的旧普通 A 视觉卡退出，仍保存原局部详情可读；阅读/悬停保留布局，C/D 固定事件不自动撤回。100/100 Node 与目标机实际离屏 WebKit 通过，九条连续 A 的最新卡均显示并具有有效原生点击矩形。真人复验未完成。
- 中文停顿合成回归：240 ms 停顿同段合并，长语段尾部 780 ms，600 ms 超过短句 570 ms 可能分两段且两段依次完整接纳，不需重新开麦；原测试 40 项 38 通过、2 既有跳过。尚不改阈值。原始语音不上传、不落盘。

### 键盘首轮本机启动整改

真实文字未进入 Host；启动计数 scopeAccepted=3、newOwnerAttempt=2、reuseOwnerAttempt=1，却仅 generationLaunched=1/typedGateReady=1。第一次键盘冷启在原生 owner 准备阶段未成功，实际具体失败类别此前未留证，不能声称已证明唯一原因。增加固定匿名 owner 启动阶段计数。仅独立只读 P0 中收到原 OwnerGeneration 的明确 typed early-exit（真实 brain 已回收并 drain、尚未创建原生客户端，也未提交模型）且原授权仍当前时，允许一次全新代次的安全恢复；任意 RuntimeError/超时或未核实状态不重试，撤权仍拒绝。源码 94/94 回归，新测试覆盖真实惰性子进程退出证明、冷键盘恢复、无证据失败不重试、撤权不恢复。离线重建已安装引擎轮与上一轮比仅 owner_generation.py 及 RECORD 不同，SHA256 3efa6c146ac2761b3bacfa6f44b2d5dc34b9b14703cc0b57023153b935000aa9，实际 import 已核对一致。真实下一次冷启动待复验。

02:10 实际安装版复跑 116/116 通过（原冷启动/权限、直连 ASR、停顿、实际离屏 WebKit、新回复窗口）。新版向导已启动等待真人先冷键盘再开麦，不自动开启或执行。用户询问语音直接答复；已核实官方公开 ASR 文档为整段音频转写，Flash 文档为文本+图像，暂未公开同一音频+图像推理接口，保留可替换传输边界不臆造能力。

## 02:16 第二轮独立语音 · 重复问题定位

负责人确认冷键盘仍弹未接纳；语音只出现第一次输出，关麦再开、同一普通问题仍没有新气泡。匿名退出再次确证语音 9 接纳/9 真实首模型 POST/9 严格 A 终稿和发布，文本 0 接纳，0 DSH、输入操作或 D；本轮实际键盘启动分类 ownerLaunchOtherFailed=1、ownerLaunchSafeRetry=0，其余早退/超时/配置/OS 类型为零，需细分实际启动中的 RuntimeError，不猜测重试。最新开麦 1/1 ASR（1.412 s）、封口 800 ms；全部语音末有声→A P50 4.638s、P95 6.494s。无逐句归属或正文证明。

显示独立整改：真实渲染代码仍可能在旧气泡 hover/焦点残留、已打开详情时长期停止任何新 A 卡准入。native 首决策路径不再因 hover/focus 冻结新 A；有空间时详情窗与气泡并列使用已核验 rail，无空间时详情顶部显示「新答复」，只在本人主动点击后切换到新的精确回执，不抢走正在阅读的正文，不影响 C/D 停止与固定事件。新增 opt-in 2s 单次异步 native own-page 诊断，严格整数白名单：Host 可见 A/投影 A/已实际准入/已绘制及冻结原因计数；不含 requestId、正文、坐标、密钥或原音。102/102 Node、22/22 本机离屏 WebKit/原生几何回归；实际 WebKit 混合九次语音 listening/ASR busy/waiting/provisional/A、长短答复和 sticky hover 测试 host/projected/admitted/painted=9/9/9/9，打开旧详情后第十次提示并可打开新完整正文。不把软件证据冒充真人闭环。

冷键盘第二轮整改：真实类别 ownerLaunchOtherFailed，不能证明具体 RuntimeError。细分 brain spawn/wait/drain、native spawn/construct/open/close、native 前后 activation 失效，及授权本地 veto、scope、SQLite BUSY/不匹配的固定匿名计数。独立软件真实 SQLite 排他锁复现冷键盘启动被展示轮询误撤销、后开麦才成功。窄修仅首次未 promoted preparation 的 status BUSY 报未知、不因展示读忙不可逆撤销；authoritative starting_current 在同一 activation 仍有效且无 owner 时最多 60ms 重读，必须正向验证实际同一授权，持续忙/真实撤权/不匹配/已接纳 owner 的原严格行为保留。无未知启动重试和重复模型请求。原 native child cleanup 未确认时保留确切 handle 等实际退出，禁止另一 owner。32/32 源码回归。引擎轮与上版仅 native_owner_process.py、owner_generation.py、RECORD 不同，SHA256 52242f765bf20ec2ce988d6000d2b231f389a3714230a16e9c7055db1e2dba45，已安装核对实际 import。现场是否即此根因仍待新计数，不宣称真机修复完成。

02:24 第二轮整改实际安装版 120/120 回归通过，独立分支推送。新版向导曾实际启动，尚无新的真人退出指标；需本人复验，不提高真机通过状态。

## 02:29 负责人新决定 · 统一对话与临时通知

- 对话详情不再是每个气泡独占的任务窗。键盘与语音统一记录到一个按时间顺序的对话界面，右键主体也可进入。气泡只展示最新输出，按生命周期自动消失；点按、超时、悬停、关闭详情都不得影响接纳、执行、停止、核验或对话记录。详情保持已有 VIS、滚动、拖动与四配色；普通问答不挤占独立任务状态。
- A 保留实际输入及实际答复；D 显示真实任务状态及可核验的官方工作台入口；C 仅展示真实操作结束状态与已测执行时长（没有证据不得编造），不在对话记录中展开原始输入、动作或屏幕内容。独立真实任务权威、Stop 和原三槽任务事件的底层记录保留，UI 不再要求用户逐条关闭普通答复。
- 优先复用现有 Host 作用域内的实际回执与内存记录。不得将用户语段、答复、截图、密钥写入诊断日志或上传仓库；跨重启长期正文保存及清除策略不是本轮默认新增授权。保留隔离、撤权与原归属校验。
- 键盘冷启动拒绝独立整改：前两轮真人数据均为 text admitted=0，而 voice A published=9/9，故不能仅以气泡改造解释文字入口故障。新版尚无真人退出指标；不把软件通过视为实测通过。
- 验收：连续至少十次真实/合成 A（软件、真人分别标记），通知自动退场、后续可见、历史逐条可读，打开旧对话时新回复正常进入而不挡任务；静音、恢复、撤权与冷键盘均可验证。C/D 未接通正式真人前只做契约测试，不将占位演示视为执行成功。此为新整改方向，尚未验收或合 main。

02:34 负责人进一步明确：键盘只是在 ASR 文本入口之外的另一种文本来源；两者必须共享首脑、授权范围内的接纳、任务权威、统一对话和后续呈现。当前阶段的新对话列表是只读呈现，不等同于跨轮模型上下文已打通；真正的跨语段改口、同一 A 对话上下文及 C/D 多任务后续仍须按实际模型和原任务链独立验收。

### 统一对话实现与软件证据

- 原 Host 在同一已授权 scope 内提供独立 `nativeConversation` 只读投影；最新简单 A 通知的退场不删除完整问答。当前会话最多 100 条且 128 KiB 记录预算，淘汰完整旧条而非截断正文；退出、范围变化和撤权不留跨重启新正文，临时 SQLite 读锁仅隐藏视图，必须重新正向检查原授权才恢复。A 原 SSE 流式预览仍保留，正式结果才进入历史。C/D 通知及对话都只传状态；C 整任务真实终态才可能携带 Host 单调时钟耗时；D 仅已可用的原工作台入口，不假造精确 Session 深链。
- A 普通气泡仅最新条，8 秒自动消失，点击立即收起并打开同一聊天窗口；右键主体可重新打开当前会话。正在读旧消息时保留滚动位置，新消息可明确跳至最新；旧原生三槽 C/D 安全状态和独立 Stop 不丢弃，满槽时 A 的记录仍进入对话，通知可自行过期。当前 P0 禁真实 C/D 输入与派发，未来真实多任务通知体验仍需验收。
- 独立后端 55/55 通过，包含 6 次文本 + 6 次原 VAD 封口语音交错 + 静音后 1 次文本，13 条准确同一 scope，只一原 Host/原生 owner/范围授权，无实际硬件音频、真实云端或电脑输入。使用合成 PortAudio 帧与离线服务替身；另含真实本地 TLS ASR 软件测试。
- 全套桌宠与原生 JS 357/357，实际离屏 GTK/WebKit 及匿名诊断 3/3；保留六点拖动/详情滚动/原生点击几何，九轮合成语音中间状态和 10 条完整历史、8.2 秒模拟时钟过期、点击即收起、关闭后原入口恢复、范围轮换不泄漏。未声称真人目测通过。
- 冷键盘单独安装版离线验证：独立网络 namespace 仅 loopback、无真实桌面与麦克风、dummy key、真实首脑和原生二进制启动及 source=none 的 typed Gate，单次本地接纳前截断、零模型请求、双子进程回收。单样本 scope→typed gate 3.066s。目标机无 Xvfb，完全隔离的虚拟 Xwayland 未能连通，未借用真人显示器或装机依赖；实际选屏和冷键盘服务复验仍待本人。

02:38 真实安装引擎与当前工作树集成扩展回归 172/172 通过（先前只读执行未获得临时目录，使用正常离线夹具权限全量复跑，无降低测试标准）。统一对话实现已独立推送 e14f868，未合 main；02:40 新版测试向导实际启动，等待真人未开麦键盘、开麦语音、自动气泡消失及右键对话复验。

## 02:53 真人统一对话复验及下一步

- 负责人确认连续语音转写、气泡与统一对话历史正常显示；两句「先查某城市、改查另一城市」分为两段是认可的快速断句，暂不更改 VAD/两段转写。希望对话详情改为独立可移动窗口，不再附着黑洞。
- 本轮真实 6 次语音接纳、6 次实际首模型 HTTP/完整 SSE/严格 owner 终稿；4 次 Host 确认且发布 A，2 次 Host unknown（nonterminal=0，取消=0），用户观察后两次临时屏幕感知答复退回，而浏览器中成功保留。不能断定是 Codex 界面造成模型拒绝；需定位 owner 严格终稿传到 Host 接纳的边界。无 DSH、C 或真实电脑输入。真实 4 个已发布答复末有声至 A P50 4.274s、P95 5.331s；最近开麦封口 772ms、ASR 1.483s（单样本）。当前 UI 诊断 host/projected/admitted A=4/4/4、painted=3，打开历史时有视觉布局限制，但 2 次 unknown 不是 UI 关闭造成。
- 冷键盘仍然 0 接纳；本次精细匿名指标首次确证 ownerLaunchActivationBeforeNative=1、ownerActivationVetoed=1、ownerActivationLocalMute=1，SQLite busy/mismatch、OS/配置/brain/native 错误均为 0。原独立键盘验收是真实有效；合并语音后的启动生命周期存在回归。将按实际调用链复现，不扩大权限、不自动开麦、不加盲重试。
- 统一历史和短期通知的真人体验已有正向证据，但键盘＋语音整体仍未验收；本分支待修，main 不更新至该阶段通过。

冷键盘根因红转绿：原 `NativeInteractionConsent.enable(text_only=True)` 没将键盘准备和真实麦克风准备区分；`project_native_mic` 错把冷键盘投影为正在启麦，键盘打开/浮球布局使原生麦克风槽消失超过 .75s 后，既有真实录音保护调用 mute，把未创建 native 的键盘 owner 准备撤销。原 Host + 原 NativeMicButton.refresh + 实际 .82s 计时软件复现失败，增加严格 transient text_only 目的标记，键盘准备显示 off，不触发麦克风失槽静音；明确禁止用 text_only mint ASR。修后冷键盘 v2 A 回执一次 owner/一次合成模型、零录音，真实开麦启动失槽仍撤销，已开启实际软件 source 失槽仍释放且原 brain 保留，3/3 针对性测试通过。权限、撤销和真实 mute 不降级，不增加重试。

键盘整改扩展：当前源码引擎优先、原实际安装 venv 及 RC1 Node 的 9 组共 164/164 通过，包含显式 mute/revoke、真实软件 source 失槽保护、text-only 无 ASR mint 及旧链。

回执传递红转绿：原实际 Host + NativePipeOwner + ComputerSession + 严格 DeepSeek HTTP 离线替身，385 个合法中文 SSE 文本分片（整答 <16KiB），有序 relay 缓冲后集中交付；原 128 槽队列按分片数溢出，模型 strictVerified 仍为 1 但 Host 无 A 终稿。修复两端统一有界 FirstReplyQueue：只合并相邻、同版本/request/nonce/header/targetSet 的已验证文本 delta，单段最多 4096B；控制帧严格 FIFO、总正文 16KiB 校验和完整 stream/terminal 匹配不变，真实 Stop/撤权不等待队列。绿测同一严格 POST=1、strictVerified=1、Host routeHint/terminalA/publishedA=1/1/1、unknown=0、无损完整合成正文、queueDeltaCoalesced>0、queueFull=0。真实本机历史两次 unknown 的唯一确切根因仍待下一轮新分类指标，不宣称针对某应用的模型拒答。新增固定匿名 Host/owner 队列、wire 拒绝、终稿/发送、authority/deadline 分类，零正文。源码 92/92 加专项 24/24 通过，包括原三步 C scheduler 与 Stop、D 双独立/原 Session 归属等离线夹具。新引擎 wheel 仅四 runtime 模块 first_decision_ipc/session/native_control/direct_timing 及 RECORD 不同，SHA256 f412470e154ccc498e2804165d574d02eb28c12c8e0764f7147b3d2cf21700e8；已实际安装并与源码逐模块字节核对，上一轮 wheel 保留。

独立对话窗口：原 Linux native shell 新增唯一普通 GTK 顶层只读窗（默认 500×620、最小 330×270，可移动/缩放，不随黑洞拖动、不固定置顶，初次展示不主动抢焦，重复用户打开呈现同一个窗）。复用原 WebKit 已验证同一 scope 的只读 snapshot；仅窗开启时单一在途 400ms 异步读取，无第二 Host/Brain/WebKit/服务请求。与现行 VIS 四配色和深浅共用 native token；右键和普通气泡点击打开同窗，不再展开浮球附着详情；关窗不停止任务或麦克风，原页面关闭/撤权/授权域更换清除窗；仅真实 D 状态及原可信工作台导航可用，未添加授权/控制入口。91/91 Node split DOM，真实 GTK/VIS/WebKit 11/11、离屏 WebKit→独立原生窗口消息与连续记录 3/3（未映射真实桌面）通过。位置、拖动、缩放与体验待真人。

03:03 整合安装版（先实际 site-packages 导入原引擎，再加测试夹具路径）22 模块 274/274 通过、零跳过；覆盖新 GTK 独立窗口、原键声/ASR、授权撤回及原 C 三步与 D Session。原 C 三步合成设备指标 1 首决策+2 continuation+3 independent effect / 3 ACK，非真人操作。追加真实安装子进程 cold keyboard 离线无屏验证：独立网络 namespace、假档案/dummy key、无实际麦克风/画面/API/DSH；scope→generation 622ms、typed gate 1503ms，期间原 refresh 11 次，其中 >.75s 的 text-only 隐藏槽 6 次无误 mute，单本地接纳，两进程确认回收。真实选屏仍待验证。显式 test_*.cjs 套件 345/345 通过。（首次匹配 *.cjs 误带需独立 Host 的 replay 入口，停止本次自有测试进程后按实际 test_ 文件全量复跑，不视为测试失败或跳过。）三项修复已独立 push 299232b；03:04 新版向导已打开，等待真人冷启动键盘与语音屏幕问答复验。未合 main。

## 03:18 真人联合体验通过（匿名汇总待退出）

- 负责人确认新版同一运行中键盘输入、真人连续语音/ASR、A 路输入输出、真实屏幕感知及独立对话窗口正常；包含短问候、可见文字定位和开放式普通问答。屏幕内容已被真实识别，但其中一次具体标题未正确定位，怀疑中文同音转写偏差；不宣称语义定位准确率已达标。
- 后续完善首模型中利用当前有效视觉证据理解口语、省略词和同音转写；不硬编码标题、不添加独立改写模型往返，不牺牲原始转写及真实权限边界。当前用户已认可快速分段，不因此放慢断句。
- 本轮本人体验通过，进程尚运行；退出才持久化匿名耗时、接纳数、完整 SSE、终稿发布及拒绝/未知分类。不要把上一轮的 4.274s/P95 5.331s（4 样本）或 772ms 断句、1.483s ASR（各一最新样本）冒充本轮数据。上一轮首模型首 token 中位 1.049s，终稿中位 1.463s，帧中位 39425B。
- 后续按主控 DOT-DEVICE-PLAN：先复验连续监听安静/静音/恢复/撤权与回声保护；选屏和真实输入租约校验后，键盘在可丢弃页测 C 单步滚动、独立画面效果、Stop，再真人语音同场景；然后 C 多步/改口/停止与 A 并行、D 官方真实 Session 与多任务归属、完整 VIS/反馈；最后同机同场景每组至少 10次冷热基线及优化对照、替代品验收后清退旧入口。保留独立产品主脑、同一次 A/C/D 首决策、系统授权和真实效果核验。C/D 尚未进入此轮真机验收。

### 03:20 退出匿名真机数据：联合 A 闭环通过

| 范围 | 样本 | P50 | P95 |
|---|---:|---:|---:|
| 最后一次开麦、末有声→封口 | 2 | 549ms | 600ms |
| 最后一次开麦、已完成 ASR | 1 | 1756ms | 1756ms |
| 首模型 HTTP→首 token | 6 | 1157ms | 1338ms |
| 首模型 HTTP→严格完整终稿 | 6 | 1485ms | 1705ms |
| 语音封口→首路由 | 5 | 2880ms | 3216ms |
| 语音末有声→Host A 发布 | 5 | 3994ms | 4228ms |
| 键盘接纳→Host A 发布 | 1 | 2435ms | 2435ms |
| JPEG 内联字节 | 6 | 22757B | 44404B |

- 实际 text admitted/published A=1/1、voice=5/5；真实首模型 POST/headers/严格完整 SSE=6/6/6；Host unknown/rejected/nonterminal/cancelled=0，Host/投影/准入/绘制 A=6/6/6/6。回复队列 delta 合并=6，满队列、wire 拒绝、stream mismatch、终稿前退役、等待超时/权限丢失均 0。冷启动仅一次 owner、一次 typed Gate，scope→gate 1635ms（独立冷启动段，不与接纳后分位数相加），local mute/veto 0；原 owner 三次复用、三次 capture armed reused。真人反馈对应体验通过；不把六次统计与具体正文一一绑定。
- 最近一次开麦两个封口中，仅一个 ASR 接纳计入该 activation；全轮五个语音接纳全部 A 发布。未完成/退出时在途样本不算成功；安静五分钟、静音释放、撤权及回声隔离仍需单独验收。首次 ASR/模型耗时不是分位数相加后的完整耗时，不声明总体 20–35% 优化目标已达成。
- DSH 官方进程、D 派发、C 首动作、原生 input、ACK、独立效果及 continuation/verify POST 均 0；只读视觉不是实际电脑操作。退出为显式 user_exit，进程返回 1 仍是后续清理诊断（没有证据将其等同于 A 失败）。
- 本机匿名资源基线（进程根，非 WebKit/GTK 子进程及全系统总消耗）：开麦无首请求时 host/brain/native RSS P50 为 215/53/9 MiB，分别单逻辑核 CPU P50 39.9%/1.0%/19.0%；未开麦且无首请求 241/54/9 MiB，CPU 25.5%/0.5%/7.0%。不同阶段独立样本分布，不能相加分位数或认作整机实际占用。
- 本轮联合 A 路（键盘、真实语音、桌面感知及独立窗口）为真人通过里程碑；可靠性扩展、C/D 真实链与最终 R7 仍待测试。保留完整证据和原有权限边界，主线合并需按当前 main 定向审查，不盲合其他 RC1 候选。

## 03:24 负责人批准 A 联合里程碑定向合入 main

- 当前主线父提交 `03944b4968b4f0069aa2fc367a5bccfd299c18e6`，独立真人证据 `c0d92eca10da7b8764e3ac9a1847d2dc3d8141a7`。从已验收 01:42 主线树做独立集成，不整分支合并。保留原 alpha.1 AppImage 版本/大小/SHA512 及完整 DSH bridge（相对主线零文件变化）、官方探针、历史冻结档案、旧固定 VAD 与全部阶段签核。RC.1 专业版兼容与 opt-in adaptive energy 实验不随本次 A 合入；独立 A 的真人数据不依赖 DSH。
- 三位独立原生审查覆盖 host/engine 权限、Stop、原 C/D 归属和原生 VIS；未发现需要扩大权限才能合入的 A 改动。SSE 分片合并仅限同一已验证绑定、最终长度/文本/权限等严格校验不变。原 C/D 卡打开统一历史前再核实确切 requestId/route 存在，缺项使用原精确只读回执，不跳转其它记录。新增软件断言，不声称 C/D 真人通过。
- 隔离主线复验：Python 31 组模块 349 项，341 通过、8 因未配置 exact verified official speech modules 的历史官语音夹具跳过，0 失败；实际已安装引擎八个变更 runtime 模块逐文件字节一致。包含真实本地 TLS ASR、键声冷启/交错/mute/revoke、真实 GTK/WebKit、原 C 多步严格 ACK/独立核验、D 原 Session、原官方锁及负例。Node 桌宠/原生 346/346，原未改官方桥接 21 项 20 过、1 同类原官 fixture 未配置跳过；未伪装真实设备或服务测试。审查明确不降低原测试标准或验收门。
- 当前里程碑仅 A 的真实键声、只读视觉、对话 UI。下一步完成安静/静音/恢复/撤权/回声可靠性，再测 C 键盘单步、Stop、语音、连续操作，D 后续；R7、完整性能目标及正式发布仍未通过。所有旧主线历史由父提交保留，可回退而不重置用户资料。

## 03:40 最新 main 同树真人累积复验（独立 C 前置分支）

- 起点主线 `71b801b6c29263e2b09d2e61b206a21eeb5c350c`；本机实际树 `85cdf87f545a1b8d38ded117490618390da8b82a`，延续原真实安装引擎和个人档案，无另设 Brain/自动开麦。负责人明确要求 C/D 每轮新增能力都累计重测已通过的键盘、语音、只读视觉和对话，任一回归失败即不进入下一档。
- 负责人确认所有答复通过，但最后一次提问前曾意外断麦一次。实际退出统计 text 2/2、voice 4/4；首模型 POST/响应/严格终稿/Host 发布/气泡绘制 6/6/6/6/6；unknown/rejected/cancelled/queueFull/streamMismatch/wireRejected 均0。一次未发送帧租约续订，没有额外首模型 POST。一次 generation/typedGate，三次原 owner 复用及 capture armed，未出现冷启 veto、错误或重复首脑。未启 DSH、无 D 派发、无 C 输入或续规划。
- 语音末有声→A P50 4.121s/P95 5.944s（4）；键盘接纳→A P50 1.965s/P95 2.325s（2）；首模型首字 P50 1.135s、完整终稿 P50 1.479s（6），JPEG 中位37463B。最新开麦一段完整 ASR 1.650s、末有声至封口 773ms。对话正文按现行授权会话内存呈现，退出后不凭空恢复原文，不保存原音或屏幕内容。
- 旧诊断仅当前 activation，不能证明哪一次源在何原因退出；开启三次并不说明三次是故障。正常关闭和原生停止入口丢失保护均可能关闭；采集帧停顿/驱动失败/待解码队列溢出也可能。先查实际 UI 失槽与源终止类别，不关闭 watchdog，不自动开麦、不改变 VAD 阈值。长时安静、回声和独立撤权仍不据汇总自动签核；C 实际输入仍关闭。

- 新增 opt-in 本地匿名 `micControls`：仅固定 enable/mute/revoke 及 missingSlotMute 的 attempt/accepted 整数；失槽保护仍调用同一个权威 mute 方法，未改 .75s 阈值或手势。实际 Host/NativeMicButton 软件 9/9，专项复开原 owner、明确关麦与失槽分别计数且键盘仍正常。该计数用于下次真人定位，不回填历史原因。

- 新增退出时 opt-in `voiceActivations`：仅对实际麦克风采集代次保留最近16个已经确认停止/释放的数字汇总和当前源，只按固定 reason/failure 分类；累计终止计数不因旧行淘汰丢失。没有原始 ID、媒体、语段、绝对时间或私有文本，不用于权限。合成 PortAudio 真实原有源验证：正常静音、1秒无帧 frame_stall 后显式复开原授权、队列超载 decoder_backlog 独立分类；未知字符串/NaN 不进入汇总。原 Host/GUI 与控制层接入后专项 17/17 通过。可能的非 UI 断流原因仍需后续真人分类，不能把旧历史归因给其中任一项。

### C 单步前置设计审查（尚未开放输入）

- 继续同一官方 DeepSeek 直连首脑、独立 ASR、原 Native owner；D 禁用；默认读屏 A 不改。以可信本机 developer/test 选择明确限制一次键盘触发的滚动校验，需真实选屏和新的输入授权范围，之前只读 A 的已存授权不能提升 input。语音仍保留真实 A，只在键盘 C 验收后再明确准入语音 C。无关键词脚本/硬坐标/重复规划，视觉模型提出首动作。
- 真正输入前须原选屏/指纹、X11 native scope/lease、时钟与 XTEST 释放证据、原 Stop 可达；首动作限定 scroll 及同请求同权限、物理输入计数最多一，后续任何 ACTING 输入应在原 gate/ledger/wire 边界被阻断。ACK 后实际独立新帧验证，未知或未验证不声称成功。保留撤权、系统许可、原效果核验和清退保证。
- 在首决策排队/流中、已接纳未输入、ACK 后核验四时点都要存在原请求精确 Stop；不能假报未分类请求是 C；不因用户关闭麦克风而取消已接纳 C 或其它 A。真正 C/D 动作前先红绿验证这些门与拒绝未知、越界、重复动作、错误目标及错误修订的反例。现软件 C 多步证据仍仅合成，未进行本机物理输入。

### 快捷栏实际几何红转绿

真实离屏 WebKit 与原 native hit validator 复现：原 `syncOrbPin` 只平移黑洞而快捷栏仍在旧 flex 坐标；例如 80% 右下锚点，麦克风与黑洞实框重叠，原防重叠拒绝按钮。540 个 active mic/尺寸/边缘/回复/焦点组合中 118 失槽；持续超过 .75s 时原 watchdog 会主动静音保护。修正 Linux 原生锚定中的原快捷栏以实测球边界排布，优先原方向、空间不足对侧或垂直，垂直为原气泡轨道留空间；真实无空间仍拒绝，停止入口、native validator、范围授权和 .75s 不改。原540→0，扩展 Stop 与四配色×深浅 572/572 均有效；独立原生/UI 36/36、集成33/33 软件回归。此复现不是对之前真人断麦唯一原因的证明；实际慢拖中暂时失去可信按钮仍会保护关麦，另行测试，不通过取消保护伪修。

### 03:45 负责人要求麦克风与键盘简约统一

- 目标机实际 Python GI 缺可选 Cairo foreign converter；旧 `Gtk.DrawingArea` 的 Python Cairo callback 可能根本无法画麦克风。原可信 Gtk.Button 内用系统既有 SVG loader → GdkPixbuf → Gtk.Image，固定本地矢量、自有颜色白名单，未新增依赖、第三方渲染器或动作通道。两键28×26、18px 清晰图标、轻薄独立实体底和统一圆角，去掉双重玻璃底；开麦使用主题实色（高对比），关闭斜杠、等待小钟、未知问号。四套主体配色×双阅读主题共用现有 VIS。原 native 手势验证、麦克风权限、键盘入口、Stop、位置及 .75s 失槽保护不改变。
- 修复原 NativeMicButton.close 残留访问未定义 self.css（实际共享 provider 位于壳级），关闭幂等并清除图标、手势及槽，不误移除共享 CSS；原目标实际 GTK 父窗先 destroy 再 close 两次通过。旧退出码 1 有此可能原因，仍需新真实退出确认。
- 独立真实 GTK 8主题×4状态像素非空、状态指纹不相同、图标对比不低于4.5:1；实际 WebKit 同两键尺寸、统一18px和实底，572/572 原生组合无失槽。集成21/21（GTK/WebKit/微控/真实软件 cold keyboard/失槽）、全 JS 346/346，前置 A/原 Host/权限/ASR 111/111（首次未加入引擎测试夹具路径导致2 import errors，按实际安装优先及原夹具路径完整重跑，零失败，测试未放宽）。保持 03:40 真人 6/6 既有验收，不把新按钮软件证据冒充真人。等待负责人看新样式、拖动时保持开麦、主动静音及复开；C 输入暂不开放。

## 03:56 真实拖动断麦因果确定；负责人要求下一版同时进入 C 单步

- 本人明确发现真实开麦后拖动黑洞即导致 native mic 按钮消失并停止监听，切换应用不会；已正常退出。匿名新分类：enable 2/2、missingSlotMute 2/2、普通 mute 0、revoke 0、captureFailureCounts 空；两代均真实释放并 join，withdrawn 2。第一代1次启动 ASR 未接纳、第二代1/1接纳，唯一有效 A=1/1、无重复、发布及气泡1/1；本轮没有文字接纳，不冒认新一轮完整 A 通过。真实退出码 0（之前关闭清理问题已不复现）。这次实测证实是 UI 失控按钮保护，不是硬件/ASR/模型故障；修正常见拖动保持有效控制槽，不绕过真实失控保护。
- 03:57 负责人要求下一次真人将修复后的拖动、A 回归与 C 真实输入一起验，不再单独反复启动。继续在独立分支进行有限 C 单步预览，任何新权限需实际用户选屏输入范围；保持默认 A，D 禁止，不声称 C 真人完成。
- 精确 pending Stop 软件接缝：仅私有 C1、键盘、真实新绑定且允许独立 C/new 的排队/流中指令，真实 native UI 提供“停止本次待判别指令”的本地撤回，不冒报模型已选择 C。点击时验证原 scope/owner/ticket；仅同一 requestId/修订若正好已成为 C 可继续同一原精确 Stop。其它 A/语音/旧 route、权限丢失、过期、错误目标不候选，取消 exact 待判别输入走原 ingress.stop 而不是猜测物理停止。3/3 本机软件接缝已过；待与有限 C1 实际绑定/引擎/真机一起复验。

### 04:03 真拖动失槽的修复

- 旧 6abae5c 软件以真实离屏 GTK NativeMicButton、原 native `_run`/shape/refresh/watchdog 和受控 WM/时钟复现 stationary hold+DOM report、无 DOM report 的 pure carrier translate、边缘 reflow 三种慢拖场景，均实际调用 missing-slot mute（3/3 红），对应真人 2/2 失槽。
- 修复：只在实际 same carrier 局部 shape、真实分配、当前 scale/pin、GDK 原点一致且正向核验后保留当前麦克风按钮；平移时撤销旧按压候选、拖动开始/结束 invalidate，真实当前新布局可在拖动中恢复。拖动或未确认移动时不可启麦；已开麦的真实关闭按钮仍可操作。未确认 WM 超时、未知原点、缩放/确切槽无效、真实 GTK 未分配继续退休并过 .75s 自动 mute，时限不延长。真实 reflow 不复用旧坐标。原 keyboard/Stop 手势独立审查不变，不因 A 的 UI 变化扩大 C/D 权限。
- 独立软件 46/46（含真实 GTK >2.5s 慢拖/四角/WM ACK 超时/真失槽、8主题及独立详情）；实际工作树 41/41，含原 A cold keyboard、原保护关麦、预判令 Stop 与真实 WebKit 572/572。负责人已决定和 C1 同轮真人复测。新增无脚本、无网络/个人数据的本地测试页 `desktop/qa/fixtures/c1-scroll-page.html`，只提供可见位置标记，不含输入脚本或预设坐标；由本人明确下达真实滚动指令。

### 04:08 C1 实际安装版候选

- 显式开发联调标志 `--native-c-trial keyboard-scroll-once` 贯穿原向导、原 NativeFirstCapability、同一 CompanionHost/ASR、原 owner generation 与 DirectOwnerSelection。默认仍 A only，真实选屏 C1 专用持久 schema5，独立于旧 schema1–4、之前只读 A 或同显示器完整 C 的宽泛授权；不能互相继承，完整 C 后续必须再次明确授权。向导、原生复审均披露仅键盘新任务一次滚轮/无 D/语音仅 A。原音频/模型接收方、X11 指纹和现有独立首脑保持。无第二 Brain、无重复 ASR 或临时 DSH 启动。
- C1 私有选择仅入 brain 的受控环境，不进入原生 owner、renderer、model 或 HTTP；无精确 Drive/选屏/签名/clock/真实 X11 源拒绝。只允许文本 + v2 + C/new + 新 exact target，最多一待判别 C；未知或未证实结果保留阻断，不重试；有其它 A 仍能答。用户每次真实明确新指令才可候选、前次 C 必须精确 verified。首模型仅可原样给出垂直单刻度 scroll X Y 0 ±120，由视觉模型自行选原图坐标；不进行固定坐标/应用脚本/替换模型命令。首动作进入原 scheduler，最终软件 gate 只准首次真实指令，真实 ACK 之后新帧独立核验；max_turns=1 约束只在本次原 brain 任务，不改正常 owner config；无足够效果证据就 unknown、无自动 continuation。旧 C/D 实现不被试验替换。
- 新独立软件证据：原 scheduler 首请求1、滚动意图1、ACK1、独立效果1、核验请求1、continuation=0（合成设备和 MockTransport；没有实际用户鼠标）；9个 C1 引擎专项（含错误动作/方向/幅度、无图/clock/voice/D/旧目标、Stop、两次明确新任务）；实际 Host C1 独立 scope、声键、旧授权双向不继承与无第二 owner 回归；实际 Host pending UI Stop 单独通过、精确取消待判别候选保留其它 A。新 wheel SHA256 `c4aee38ab9ceaea222a1c84d3bbb40aa72b90194720a0d841f92b339c2bf5973`，与上一轮轮文件仅四 runtime 模块 direct_owner_bootstrap/owner_generation/first_decision/direct_c_scheduler 和 RECORD 不同，实际安装后逐文件字节确认。原轮保留。
- 实际安装引擎 81/81：初跑旧 scheduler synthetic permit 未声明新增 private runtime.selection.c_trial（真实 DirectPermit 有该字段）造成6个 blocked_visual，显式在旧合成夹具声明默认 `None` 后全量81/81；原 action/ACK/效果/Stop 断言未改变，未给生产 gate 加任何宽松 fallback。原 owner generation 历史测试的旧错误文案在未改基线也失败，改为精确 BrainStartupExited 类型，仍验证只启动一个真实合成子进程并回收 exit2；新增 private env 只入 Brain/非法 mode 无 spawn。尚无真实 C1 设备证据；亦不把一次合成成功宣布性能提升。
- 安装版联合 23 模块首跑305项：299通过、6个旧默认 C synthetic permit 缺字段失败（同上，修正后在81项原引擎完整复跑中全部通过）；无其他失败或跳过。补加实际 Host C1 pending Stop 1/1，并行已排入 A 正常完成。最新全 JS 346/346；真拖动软件41/41、572/572位置组合。独立 agent 扩展211项一次旧 D Session时序用例失败后原样单独复测通过，未改变阈值；本机联合该 D 相关路径未出现额外失败。不把联合首跑错称305/305，不降低验收标准。
- 下一版提供 `--native-c-trial keyboard-scroll-once` 的明确原生向导，仅供负责人主动选择实际显示器并确认范围；本地无脚本测试页由本人针对其实际画面提出「向下滚动一点」等自然指令。先键盘普通问答＋开启语音普通问答及拖动（不得关闭监听），再键盘单次 C，观察真实页面位移及状态；停止检查仍按实际操作/回执，不允许重复输入修补未知。退出匿名汇总分别记录首模型、原输入、ACK、独立效果、核验、continuation 及 A 回归。C1 真机未签，后续语音 C、多步、D 仍待逐档。

## 04:15 C1 真实启动：A 回答阻断，云端认证待确认

- 负责人要求 A 必须保留、指出一次键盘问候显示结果待核对，语音问答显示转写未确认。实际这轮未执行 C；text admitted/reserved/requestWritten/submitted=1/1/1/1，nonterminal=1，routeHint/published A=0；owner first POST=1、HTTP headers=1、完整 strict SSE/exhausted=0。绝非之前本地键盘入口或气泡队列的丢失：无 queueFull/wireRejected/mismatch，未到完整首模型终稿。voice 4 次 ASR job、0 accept、lastIssue asr_unconfirmed，封口中位764ms。实际驱动失败=0、missingSlotMute=0、主动 mute=1、exit0。无法据此认为已验收 A 在 C1 正常，绝不在该结果上继续真实输入。
- 针对首脑和 ASR 同时未确认，按官方错误码/只读接口另做受控本地凭据状态核查：由本机应用已选择保存的凭据直接用于官方 `GET /user/balance`，只获取 HTTP 状态，返回认证失败 401；无密钥明文、余额金额、正文、截图或原音的输出/存储/上传。不能确认本轮手动填写的 Key 是否同一把；故服务认证是明确线索而非 C1 接线故障的唯一已证原因。等待本人确认有效 Key，同时补齐安全数字 HTTP 状态/错误原因分类，避免将 401/402/429/服务失败误报为通用未知或伪答。仅在本轮 A 连续真人复验通过后才继续 C1 单步滚动。

04:19 负责人判断本轮可能填错 API Key，同意重测；不据此宣布 A 或 C1 真人已恢复。新增首脑固定匿名状态分类：HTTP401/402/403/404/429/其它4xx/5xx、网络、严格 SSE 格式/终止/解析/权限取消等，数值白名单兼容原 owner 摘要，无原响应正文/异常消息/凭据，不改变模型 prompt、schema、动作 gate 或请求数。真实原 C1 软件链模拟401未执行、坏 JSON拒绝、随后正确 A可答。同一已安装候选 wheel SHA256 `d17d8147038f770a356fddbed3eecb465bf71760b9341336b9b3fef92e01dcc6`，仅 direct_timing/direct_first_provider/first_decision 和 RECORD 与上轮不同，实际安装字节一致。源码70/70、实际安装70/70 软件回归通过，包括 C1 单次动作原 scheduler、默认多步与完整流回执。先完成向导明确连接验证和 ASR 分类，随后本人用正确 Key 重测 A+C。

语音侧新增固定 HTTP401/402/403/429/503/5xx 本地说明、精确本轮 adapter 状态成功后清除，失败后原连续监听仍有效（无自动重试）；匿名语音采集代次汇总固定 DNS/TCP/TLS、HTTP、帧与 JSON/完整确认分类，不含服务端正文、凭据或输入原音，不将 POST attempt 或未确认等同于真实转写。独立软件29/29，实际安装 Host/ASR/原 native mic 与 C1 同一 scope 回归37/37，实际本地 TLS 合成音频测试 A 和 C1 各同等拒绝401/402/403/429/503/500且可在后续正确响应恢复。暂未发现 C1 特有的 ASR 机制故障；真人仍待正确 Key 复测。无云请求次数增加或权限变化。

04:22 向导新增可选「验证连接」：仅本人点击后以当前输入的 API Key 对官方 TLS 地址 `GET /user/balance`（无重定向、有限读取、仅解析 is_available 布尔），不请求模型/ASR/音画、无余额数字和密钥/异常正文日志。固定401/402/429/503与网络未知中文提示，确认同一 Key 无效或余额不可用后禁止继续联网上线（允许修改、更换/复验/离线退出）；验证非强制，尚未验证/临时网络错误可以跳过，已确证错误不能通过跳页绕开。后台单 worker、当前编辑修订票据丢弃迟到回执，只保留随机盐本机内存指纹；不改变原密钥环与 C1 授权。向导23/23 软件回归通过，已重新打开实际 C1 预览等待本人输入正确 Key，先复验 A，再真实 C；所有第三方接口验证由用户主动触发。

## 04:24 真人拖动导致 GUI 无响应，C1 安全暂停

- 本人报告只拖动几下，桌宠无响应、系统提示无法关闭。目标本轮 native UI 主进程为 runnable、高 CPU（累计约109秒 CPU），实际进程树只见 guide/GTK及 WebKit 子进程，未发现属于此进程树的原 brain/native 执行器子进程；不能据此称任何键盘、语音、C 或 API验证已通过。尝试只提取本进程函数名/行号的调试附着被 OS 禁止，未获取真实堆栈、未读用户内容。精确两进程发送 TERM 后已退出，无需 SIGKILL；未动其它应用和资料。因向导同时被终止未生成新本轮完整匿名退出记录，保留上轮04:14数据不回填。
- 源码可见明确循环候选：上版 `advance_motion` 只要 moved drag 且 mic_area 为空，即使无实际新位移、无 reflow、没有 settle，仍强制 WebKit layout report；收到 layout 又 advance_motion，可重复无效刷新（例如关麦折叠导致本来就没有 mic 槽）。优先实现只有真实状态转换/有限 recovery 才允许强制 report 的边界，原当前可见麦克风与 .75s 真实失槽安全保护、键盘/Stop、旧已验收 A 权限不变。需在实际软件事件循环红转绿且 GUI 退出响应后再和本人一起测试，不启动真实输入或自动重试。

### 04:30 布局回报自激红转绿

- 两套独立复现：同一实际 offscreen WebKit 的原 NATIVE_MIC_SCRIPT→原 native runner raw IPC、真实 Gtk mic；旧版三次移动后静止按住400ms，50次强制报告、47次重复布局，被测试上限截断（红）；修复后 0次强制、0次额外重复报告，后续真实 DOM 显示 mic、释放恢复正常。另一个原 runner+异步队列软件夹具旧版128轮后队列仍1、无真实追加 move/anchor（红2/2）；修复后收敛、丢end、三次真实独立移动、重复 layout、原timer/delete-event/destroy均绿2/2。
- 窄修：只在先前确切 mic slot 被真正退休时置一次恢复请求；有效 layout（含实际无槽）消耗该请求，仅当前合法 candidate 因真实 WM pending withheld 时可在确认后一次恢复，发送前清标记。缺槽状态自身从不反复触发 report；原 settle 一次复核和原有限恢复、.75s watchdog、可信原生手势及授权/Stop 保留。
- 集成42/42软件回归通过（初跑缺现有 Node 路径的两个入口异常；补原 Node24 后整组无失败），包含真实 WebKit feedback、独立异步预算、慢拖、真正失槽、572/572 WebKit布局、原 A 键盘、C1 精确 pending Stop 和对话。现场具体堆栈未获 OS 调试权限，不能断言唯一根因；此确定性缺陷已充分复现和修复，等待本人实际拖动验证。另审 WM 未确认旧 pending 锁定下一次手势的边缘问题，若独立确认可复现则一并整改，不能盲增新机制。

### 04:34 修复后真人退出与 WM 超时补强
- 真人本轮正常退出码0；两次键盘接纳、两次真实首模型 POST/HTTP headers，完整严格终稿、发布 A、气泡各1，另一次 firstParserRejected 1、非终态1。A 成功样本接纳到发布1941ms；首 token 双样本中位1002ms。无真实 C 接纳、执行、ACK 或效果核验，无麦克风启用；不能将本轮算多入口或 C 通过，API 已恢复有效响应。拒绝协议时保持未核对，不自动重试输入。
- 独立复现窗口管理器拒绝、clamp、原点未知及缩放改变时旧 pending 在 .5s 后仍锁定控件（红4/4）。现过期交易撤销旧手势/slot，重新发真实当前 pin epoch；仅原点、分配、缩放和 pin 完全一致时保留原 orb，真实新原点验证后才恢复有效交互。旧 layout/gesture 无效；键盘/Stop 按放比较真实 GDK origin 而非旧 WM 请求位置。未知槽原 .75s 安全静音不变，无自动开麦，已运行任务权限未改变。新增模拟 WM/真实离屏 GTK 6/6，当前工作树含 WebKit 回报预算、拖动、mic 生命周期、原 pin 32/32 软件通过（原窗口真实拒绝/夹紧仍需设备验收）。

### 04:38 C1 首模型协议收敛
- 本人确认 04:34 两次文字分别为普通问候成功、明确网页向下滚动指令未执行。匿名 firstParserRejected 证明首模型已有返回 delta 但 v2 严格解析失败；未保留返回原文，无法认定确实输出有效 C 提议或断言具体格式错误。未获真人 C route/ACK/效果证据，禁止自动重试、改写模型坐标或跳过原 gate。
- 对显式 C1 键盘有真实 scroll grammar 分支，删除通用 D、continue/revise 与占位目标别名矛盾，给出 A/C 单行 JSON 精确字段、C target/new、relation/new、原模型画面决定 X/Y、竖直单刻度、换行结束不附加解释。普通 A 无视觉输入语法路径不改；仍用同一次首模型 SSE，不新增请求、不默认放宽 parser。不硬编码坐标或用户自然话语。新固定匿名 v2 header format/JSON/version/fields/target/route/bounds/provider/header-body/body 分类进入原白名单汇总，保持原拒绝与未知；无模型原文或媒体、凭据。
- 源码软件 39/39，实际安装版原初次/多目标/IPC/原执行器 75/75 通过；合成异常 JSON、错误版本、目标、额外字段和尾部说明仍全部禁止执行，正确 A 后续可答，严格 C1 仍一次 first、一次输入、真实同钟合成 ACK、独立效果和验证、无 continuation。新 wheel SHA256 c977f3d7182dfaf5f194d6ebc10e7ac8a2216f033a3a7ec96a3b61e042782940，仅 direct_timing、first_decision、multi_target_route 与 RECORD 变更，实际安装字节确认，旧轮保留。实际服务的接受率和真实输入后核验仍须真人设备重测。

### 04:42 真人复测：完整流而终稿拒绝
- 04:41 正常退出。text 两次提交/两次真实 POST、完整 strict SSE/exhausted 均2，A 发布1（接纳到发布2440ms）、C routeHint/claim/input/ACK全0，firstParserRejected=0、firstTerminalRejected=1。协议提示收敛后不再中途拒绝，但未获取有效 C 终稿。无原返回内容，故完整单对象未加终末换行是强线索并非已证实这次模型原文。
- 使用实际 C1 原 owner/MockTransport 构造完全合法单 C 对象无终末 LF，旧版返回 unknown（新专项红），修后同一条确切提议原样通过：一个首模型、一次合成输入、同钟 ACK、独立效果及一次核验、无 continuation。只在显式 C1、真实键盘/单一预绑定 C/new/有原屏幕时识别严格完整 C JSON 对象的闭合，不要求冗余最后换行；A 必须换行后非空答复，普通 v1/v2 与 D 默认旧契约不变。此处不修补字段、不填坐标、不放宽目标绑定，双对象/后续正文/未完结 SSE/重复键/错误别名/未闭对象皆拒绝。解析提议仍非真实操作许可，原同源 SSE 正常终态、作用域/时间/帧/映射/原命令解析/Stop/独立核验均保留。新增匿名终稿缺 header/流/正文分类与成功无末 LF 计数，以便重测直接验证线索。
- 源码软件42/42，实际安装78/78；新轮包 SHA256 84279f35282d6e52d1daf45d84d89de64cc4a3571a5273cc21beaba2372efa6d 与前轮仅 direct_timing、first_decision、multi_target_route 与 RECORD 变更，实装字节一致，旧轮保留。等待同一自然话语真实复验，未宣称完成 C。

### 04:48 真机证实 C 模型首决策格式已过，转入原视觉门
- 正常退出；三次真实 text/POST/HTTP headers/strict SSE 全3，A发布1（2124ms）、C 完整无末LF 两次（firstCObjectNoLF=2），routeHint3，确证前轮无换行协议问题已解决。两次均 firstVisualRejected，C terminal/claim/input/ACK/verify/continuation 全0。首模型总耗时中位1239ms、最大1618ms，保留帧预留年龄中位175ms、最大349ms。未获取具体拒绝原因前不能将失败说成模型看不到画面。负责人要求下一轮先用普通视觉问答核实当前屏幕。
- 原 FrameLease 要求原 JPEG、最新及中间帧真实映射/同钟、原 ring 保留、3s freshness、默认 exact_target_current 全屏 SHA 全同；实际 X11 grab 可包含自有动画/气泡，网页、系统变化也有可能导致拒绝。另有真实原动作 grammar、坐标、单竖直刻度校验分支。不能将全屏内容变化直接默许或跳过 gate。
- 新增原实际租约失败固定类别（原/最新帧不匹配、ring/history、原/最新超时、mapping、clock、authority、内容变动、目标未核、竞态及其它）与实际模型动作解析/verb/trial 原样约束分类。保持原判断顺序、安全边界，分类同时观察原提议内容是否合法而不输出其具体坐标或文本；无重试、未绕过权限或图像验证。在真实原 owner 软件夹具模拟模型响应前确切新帧改变，firstVisualContentChanged 且动作格式通过、0物理输入；另单幅度不合规时 firstVisualActionTrialMismatch 且画面当前、0物理输入，均为模拟，非本次真人原因。
- 源码63/63、实际已安装99/99 原 A/C/目标/strict SSE/IPC/native owner 回归；轮包 SHA256 59c3c61e607df6fdc8e741e76370d62769da48a25b2b17589b2722ce7fea6a06，与前轮仅 direct_timing、first_decision、frame_lease、RECORD 变更，实装字节一致。下一轮先视觉 A（识别当前网页），再明确 C1，退出采集新类别才能针对性修复。

### 04:56 真人定因：能看且 C 指令合规，原全图一致性门拦住
- 负责人先以自然语言测试识别屏幕/网页，确认模型回答正确；随后明确滚动仍未执行。退出0。三次真实 POST 严格 SSE 全3，A完整发布2（接纳至发布中位1516ms、最大1588ms）、C结构完整1（无末LF1），firstVisualRejected=firstVisualContentChanged=1，动作 grammar/坐标/幅度拒绝0，C认领、物理输入、ACK和verify均0。首模型耗时中位1272ms、最大1344ms，预留帧年龄最大306ms；确认本次唯一原拒绝类别是全图内容已经变化，非模型没看见或坐标不合规。未保存真实像素及模型指令；不能断言变动一定来自桌宠。
- 负责人进一步明确无需模型预先识别应用或窗口名称；视觉直接提出当前显示器的坐标。动态游戏/教程本来持续变化，禁止全屏不变作为普遍操作前提。保留真实 OS/选屏、图像出处、时钟与映射、租约、停止/撤权和操作后独立核验。后续一般连续操作按真实任务目标时效与最新帧再观察，C1改造不限于静止全屏但本轮不冒充一般游戏实时控制或全 C。
- C1 狭义改造：仅同一个已明确授权的原生 X11 Drive、真实键盘新目标、一条严格完整模型 scroll 竖直刻度、模型原画面整数坐标，建立一次不可变局部目标见证。固定有界矩形围绕该点（依据原编码尺寸，必须完整在图内），保留原 JPEG、序号、区域映射、源签名、native clock、所有连续真实中间帧和最新帧、3s age、原授权；整屏相同走原全图快证，否则逐帧解码 ROI 的 RGB 精确字节指纹比较（每次最多16个短寿命内存摘要，无原图持久化/截图上传），区域内实际变化、变化后恢复、缺失/过期帧/映射变化/撤权均拒绝；不猜模型未见的新坐标、无阈值放宽、无应用专用脚本、无额外模型往返。不能建立局部见证时仍需原全图精确见证，不放开一般 C，A 输入前取图及旧 C/D 不改。
- 同一个原 FrameLease 区域见证从严格首终稿、Host认领、原 native scheduler、SessionSeed、真实位移映射贯穿，替换 C1 两处显式全图相等检查；固定原 raw、as_written、具体解析整数 X/Y 与方向幅度，真实 WireSink 最后核对原 seq/frame_seq、target x/y/display、native签名与Stop，原 WireSink stale 17×17检查、实际同钟ACK与独立效果/全任务核验不变。错误提示改准确为“操作目标画面或坐标未通过核对，未操作”，不是“未取得画面”。匿名 firstVisualScrollTargetBound 与 firstVisualScrollOutsideChangedVerified 记录局部见证及全屏变化情况下原目标通过，无内容输出。
- 软件确证原 owner 中模型等待时左上角变化、认领前再变化，原目标精确相同；一次 first、一次原物理命令（合成设备非实际人机输入）、同钟 ACK1、独立效果1、verify1、continuation0。目标区域变化（含认领前/中间变化后恢复）、缺签名/缺帧、错误范围/clock、篡改最后 WireSink target 均无输入；原 Stop、未核验结果不补动作仍成立。独立工人专项9/9、扩展27/27；根集成43/43加两个目标/末端专项2/2，实装联合152/152，全 JS346/346；新 wheel SHA256 79672972fe4dad08bf8aaa3ce14104188affa8a6423e45ec83118cf5cf666954，仅 direct_timing、first_decision、frame_lease、direct_c_scheduler、direct_owner_bootstrap、native_frame_factory、session_seed 与 RECORD 变更，实际逐字节一致；旧轮保留。待真人一次滚动，不将软件证据写成真实执行。

## 05:07 C1 真人实际滚动首次成功（输入已证实，效果仍待核验）
- 负责人确认实际网页已经滚动，第二句“再翻一点”未执行；截图显示视觉问答正确、操作结果待核对、下一句为 A 澄清。正常退出0。三次真实文字首请求/严格 SSE=3，A发布2、C claim/terminal/scheduled=1，firstCObjectNoLF=1、firstVisualScrollTargetBound=1、firstVisualScrollOutsideChangedVerified=1（正式证明整屏变化情况下同一局部目标通过），真实原生 inputIntent=1、ackTrue=1、ackFalse=0，reserve→first input 1390.084ms、input→ACK 51.753ms；效果独立模型 verify POST/strict=1（1223.948ms），independentEffect=0/taskUnknown=1/taskVerified=0，连续 planner=0。A 接纳到发布中位1490ms。实际输入与真实页面位移是本阶段突破，不据此冒认 C1 独立效果、连续任务或性能目标全面验收。C1 原规则在旧结果未知时不准派发新滚动，故后续 A 未获可用 C 目标。
- 定位核验的两处真实软件缺陷：原 Freefall 默认8槽环，C1首次实际模型延迟+原生输入+独立核验耗时可能跨过该环保留。原实际 owner 在核验途中推进9张合成原生签名帧，严格模型 verdict=VERIFIED 仍因原帧退环 unknown（红），同一既有环在仅真实 private C1 准入、原ring尚空、原锁内调整为16槽（与原factory/receipt历史一致，不复制相同 JPEG、不新增 capture、不改Cfg默认8或3秒首动作时效），绿；17帧超界仍拒。新增固定匿名 effectSourceEvicted/readbackEvicted/modelVerified/modelUnknown/shape/scope/ACK/real proof/ledger等分类；未取得05:07具体模型 choice/帧退环证据，故不能断言此次唯一根因。
- 原 settle 可被整屏无关变化触发，旧 get_readback_frame 仅认ACK后时间、可能先选尚未滚动的画面。独立真实软件接缝旧版两红。C1 已绑定的同一 scroll point、原实际 ACK后最新真实同映射/签名帧的局部变化仅作读回候选；目标变化时优先更新后的两帧稳定区域，最多额外280ms，若只有不相关变化/空白目标则有有效post-ACK图后最多650ms额外等待（仍受原2s及app_response_timeout上限），随后交最新完整真实画面给唯一原独立 verifier，不挑旧变化图、不补发输入；50ms Stop复验。补充实际原model point/方向为单刻度、可见页面小位移/滚动条、忽略叩问动画等语义提示，不把任何差异/ACK当核验通过。
- 同一明确范围，且只有原 native job/ledger/独立效果和 whole-task 真正 verified 后，记录一个上一滚动方向的最小事实（up/down，不保存旧坐标/命令/任务原文、不跨scope/epoch、不存储到文件），下一次明确请求“再翻一点”等，同次首模型可理解方向并基于新真实帧重新选择位置；用户改口优先，普通问答绝不自动追加操作、未知结果仍不放行。当前 C1 仍单指令一次实际滚轮的新候选；正式多步同任务继续/修订、语音C和D另行准入，不能把 C1 新候选当作完整持续执行验收。
- 05:11 负责人要求输入法不用每次切换、核验气泡无需手动关闭。实际系统 fcitx5/GTK IM selector 存在；原每次销毁 Gtk.Entry，现原同一个已实现 native GTK dialog+entry/context 藏起再显示，输入文字/preedit清空、取消原票据、每次新授权生命周期、旧焦点定时器不能取消新输入，父窗口销毁仍自动释放；不修改全局输入法或存储用户草稿，真正 fcitx5 选择持久性待本人验证。C待核对/内部新帧核对/延期等核验细节不占三槽、不需手动关闭，真实结果未知/耗时仍留统一详情，不伪称成功；原安全错误、Stop、成功反馈、A/D不改。
- 本轮源码C1+自适应26/26，工人效果区域保持扩展79/79、泡泡专项109/109，实际安装原引擎/Host/原单步多步同任务与独立证据 183/183（含9帧保留红转绿、17超界仍拒、读回晚变/恢复/Stop、连续方向事实）、原native输入/位置31/31、全JS349/349。实际 wheel SHA256 6768393ad0d179d15da082894a3eecaf190096313917176837e79492bd9d62a9，仅 direct_action_effect、direct_c_progress、direct_owner_bootstrap、direct_timing、first_decision、session、session_seed 与 RECORD 变更，安装字节确认，旧轮保留。独立分支继续验收；下一轮两次明确滚动、方向沿用与 A 回归、输入法和气泡体验，需真人确认全部。

### 05:21 第二次真实滚动：核验模型肯定，原帧退环已精确确认
- 负责人确认再次实际向下滚动，第二句仍未执行；截图显示本轮纯核验气泡已消失、详情保留未知状态及用时。正常退出0，真实首POST/strict SSE各3，A发布2，C claim/scheduled/原生 inputIntent/ackTrue 各1；原首请求至输入1253.922ms、真实ACK46.326ms，画面外部变动通过1；独立模型 verify strict1（1314.852ms）、effectModelVerified1、effectPostRejected1/effectSourceEvicted1/effectProofRejected1，independentEffect0、taskUnknown1。确证这次是原帧退环而非首决策、授权、输入、模型判错或实际网页未动。用户进一步希望下轮语音/键盘一起联验；当前 C1仍限定明确键盘单滚轮，语音 A 可同轮保持开麦，C语音后续明确拓展，不冒认已经允许。
- 采用仅已实际派发的同一C1历史证据能力：在原最后 WireSink 通过 scope/命令/帧并记录确切 action 时，原环中真实既有 before Frame 引用绑定原 seed/job/command_id、签名/映射/epoch、完整JPEG字节及确认时钟；ACK 后实际 current identity/同钟验证选定原 after Frame 仍在环中时再绑定，整个过程只两个原帧引用，不增加或保存截图、不重复模型或输入，最多12秒有效，直到真实原任务结束/撤权/Stop即退休。首次授予操作的 3s fresh ring/目标见证及未来输入、一般 v1/v2 C、其它任务证据仍需真正当前帧，历史 pin 不进入 rolling ring、不能用于 VerifiedReadback.admits_frame/未来操作或 handoff reconcile。
- 独立模型返回后，即使原 before/after 被滚出实时环，仍对精确同一已观察过的历史帧做不可变完整像素/metadata/ACK/ledger证明，同时重验实际当前授权、原native owner/同签名/时钟/映射、scope/hold/Stop和当前真实流；若新任务/原帧篡改、读回时钟/签名/权限失效、输入前已淘汰、伪结果等一律拒绝，只有实际严格 verifier 与原 whole-task proof共同确认后ledger才记成功。完成后下一次执行必须用新真实帧，C1仅已核验方向事实，不复用历史frame。A-only C1 prompt明确本轮无执行候选不等于首次系统权限撤销，避免虚假要求二次授权。
- 独立worker实际原scheduler模拟6/6（并推进≥17真实合成签名帧、源与after都退环、仍仅一次输入/一次核验+真实ledger，另输入前退环0输入/源JPEG与after时钟篡改/权限及Stop均拒），扩展83/83；本机实装联合187/187，包含原一般多步C/Host/Stop/A/D接缝；新轮包 SHA256 4fca4e67448de780d0cbb518da3185f3693692b5a642436409ac71528b345089，仅 action_ledger、direct_action_effect、direct_c_progress、direct_timing、first_decision、session_seed、verified_readback 与 RECORD 变更，实际安装字节确认，旧轮保留。真机 C1效果及连续第二次仍待复验；未将软件结果代替真机。

## 05:34 C1 键盘真实阶段通过：连续两个独立动作+独立核验，麦克风同时开启
- 负责人实测语音识屏回答正确，然后语音两次滚动指令均被旧 C1 键盘-only 明确边界限制为 A，随后键盘相同内容两次均实际成功。正常退出0。voice admitted3/claimedA3/publishedA3、text admitted2/claimedC2/scheduled2，五次首模型 POST/strict SSE/exhausted 全5，无未知/拒绝/重复请求。两次 C 无末LF、目标ROI合法及整屏外部变化通过均2，真 native inputIntent2/ackTrue2/independentEffect2/taskVerified2，verify strict POST2/effectModelVerified2、historical source pin/use2、readback pin2，taskUnknown0、continuation0（两个明确用户新指令而不是自动连续planner）。历史证据确实解决了实际源帧淘汰。
- 匿名耗时：首模型TTFT P50 983ms/P95 1097ms n5；C 预留至第一输入P50 1386ms/P95 1395ms n2，输入ACK P50 6ms/P95 58ms，ACK至独立效果1743/1964ms、预留至任务核验3190/3367ms；A语音最后人声至发布 P50 3784ms/P95 4070ms n3；断句 P50 767/P95 805ms n5，ASR accepted样本1464/1543ms n3。样本极少，非20–35%历史改善证明。开麦1、主动静音1、真实释放join1、意外失槽静音0、采集失败0。ASR 5 次HTTP200、3次有效转写、2次 responseJsonRejected；不能将2次额外未确认直接称作ASR失效或静音，需无正文诊断。
- 这一轮正式达到键盘 C1 实际单次动作+效果双成功（不是全C多步验收）；语音A共存已验证，语音C仍未开放。负责人要求语音和键盘同链路，下一版拟独立新范围试验 voice-keyboard-scroll-once，在旧键盘 scope 不变的前提下，用户明确批准的新一次语音+键盘范围，只允许完整最终语段或明确键盘新任务、同一个原模式与首模型、一次模型选目标滚动、真实同钟ACK、独立效果，不重建 Brain/执行器；STOP、撤权、A独立、D禁用保留。大范围真实连续/多步/语音改口/一般动作及D仍待；不直接合入尚未验收的语音C。
- 新增 ASR HTTP200 响应严格结构错误的固定匿名细类：malformed/schema/error/duration/empty/length/control/secret，保留原总体 responseJsonRejected、严格接受条件、不自动重试、不保存原始正文/声音/密钥，不增加外部请求；本机原 ASR+Host 软件回归32/32，待真实语音C同时观察。这不改变已证明的键盘 C1 运行时轮包。

### 05:42 C1 新语音+键盘滚动候选（语音实际物理操作尚未验收）
- 旧 keyboard-scroll-once / durable schema5 完全保留旧字节与仅键盘 C，默认无 C 仍不变。新增显式私有 voice-keyboard-scroll-once / schema6，一次明确新选屏输入范围批准（旧问答/键盘专用授权不可继承、schema5/6交叉解码拒绝），须原真实 X11 同显示器签名、native command clock、Drive/系统许可、direct ASR 开麦本人批准。麦克风启动仍默认关闭，键盘不自动开麦，声音仅原 ContinuousSpeechSource 完整可信终稿，绝不由临时转写/模型/renderer伪造 physical grant。语音与键盘共享同一 Host、同一个原 native owner/Brain、首决策 A/C 分流、原模型画面坐标和同一次严格 SSE，允许每个明确新语音或键盘任务仅一竖直轮刻度，单候选；不点击/键入/自动连续/旧任务改口执行、不开放D。未核验先前结果不重放；A普通问答不打断，原系统许可及Stop/撤权保留。新范围由本机向导展示并仅需确认一次。
- 新引擎以唯一固定允许列表校验源类型，原 private launch flag仅进 Brain、native进程不收；明确授权的voice与text走同一原帧ROI、完整C JSON无末LF、原始坐标解析、真实同钟ACK、同任务历史两帧证明、独立效果模型、真实完成方向上下文；voice源仅新模式可取得特殊滚动候选。旧 keyboard 模式的语音 C仍拒，其他 D/一般多步和默认模式不更改。待判别Stop同真实 voice/text源、同一request/task/revision及scope，独立A仍答。
- 源码原引擎混合old/new 38/38、扩展116/116，独立Host/实际sealed synthetic PCM→真实Host C候选32/32。新合成实际原owner测试语音C→键盘A→键盘C→语音C，first4、verify3、原命令及ACK3/3、独立核验3/3、原证据17帧退环仍通过、同一方向上下文；错误动作/幅度/目标/签名/超界/D、Stop前后及旧voiceC均拒。根本机实际安装联合261/261（原多步、原D、A、ASR、Host、原native、scope与启动等）。新wheel SHA256 bf1475de1cf7f42ba1424b6214d27952d1b9eea462fed2705529eefead8cc851，仅 direct_c_progress、direct_c_scheduler、direct_owner_bootstrap、first_decision、multi_target_route、native_frame_factory、owner_generation、session、verified_readback 与新增 scroll_trial.py、RECORD 变化，真实逐字节核对，新版引导和Host走同原入口，无新增执行器；已通过的键盘旧版轮包保留。语音真实C需负责人在新批准范围内实际测试，勿宣称普通C全验收或自动完成D。

## 05:46 C1 声键单步全链真人通过；05:51 选定 C2
- 负责人语音连续三次网页滚动，三次实际可见变化均通过；另“帮我打开百度”被 C1 单滚动范围按预期拒绝，未继续错误动作。退出0；voice admitted5/route5/strict SSE first5，A发布2（含非滚动请求澄清）、C terminal/claim/scheduled3，原 native inputIntent3/ackTrue3/independentEffect3/taskVerified3，verify POST/strict3/effectModelVerified3，实际历史source pin/use3、readback pin3，局部见证3且整屏外变动下通过2，unknown0/重复输入0/自动continuation0/D0。无文本输入。本次是真机、真官方云与真人完整语音→C滚动→实际独立核验，结合05:34键盘2/2确认 C1 范围里程碑。当前仍是新私有C1限权预览，不宣称一般多步、所有27种行为、D或R7通过。
- 匿名实测样本：末有声观测→C接纳发布P50 3330ms/P95 3576ms n3；同轮 ASR P50 1504/P95 2146ms n5、断句 P50 595/P95 809ms n6，语音 A末有声→发布3700/4232ms n2。first TTFT840/994ms n5、first done1011/1244ms，原C预留→first input1143/1165ms n3，真实ACK6/51ms、ACK→独立效果1774/1908ms，预留→核验2989/3059ms；每个C一次first/一次verify，零continuation。无同机历史基线完整样本，不冒认20–35%优化。麦克风真实enable1/mute1/释放join1，意外槽mute0/采集失败0；ASR真实6次HTTP200，五次可用，额外一次 responseTextEmpty（新诊断明确为空，未成为首请求），无网络/认证/正文其他错误。五次有人明确指令已执行/答复。
- 负责人明确要求C成功状态同核验内部状态一样不再弹桌面泡，后台与详情仅留真实完成结果及耗时。新增computer_verified C detail-only，原运行气泡立即退场，无需X、不占三槽、终态不复活；原Stop/失败/未知的真实详情及A/D不改，未隐藏真实操作失败或篡改执行事实。独立UI111/111，当前全JS351/351；真人C成功已验，更新成功泡行为为软件验收、下一轮本人目测。
- 05:51 负责人明确下一阶段扩大真实语音连续C（鼠标、键盘协同，打开百度）；不将此次拒绝算故障。C2单独新明确范围，优先复用原已软件验证的原多步执行器、同一任务延续/上下文、首动作不重复规划。各动作必须实际模型视觉选择、同原生许可/作用域/坐标及可验证实际效果，尤其新帧变化时自适应目标确认而非绝对全图静止；无专用网页脚本或固定坐标；不能仅把已有C1扩大字符串/数量而省略实际目标验证。先保留C1回退，再独立C2候选，继续长时监听/回声/停止及真实D。默认只读A仍保持，未验C2或R7，历史旧文件不得盲目删。
