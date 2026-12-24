# PREP — 真实有限语音批次另选跨新根（设计冻结，不启动，2026-12-24）

基准 main `3dfbb3c0a395773975ad454e60cc1ab07cfa43f2`。3ffa659 首个真人自然 DSH 试验仍只许同一根、最多三完整用户轮，完全不替换、不自动升级、尚未实际调用真实 API。后续真实测试须本人另明确批准整个新范围，键在本人本机掩码框输入，不写 Git、聊天、CLI、环境或日志。此分支是安全候选准备，不能合入或标产品能力前未经审验；本次不连用户机、不启设备/麦/网络真实端。

## 已有可复用实证与唯一新增差异

原假TLS跨根链 `efbb17c8ff6b01de9fba9c63352d58efc1038cf5`、[原档](PREP-NATIVE-VOICE-NEXT-ROOT-20261224.md) 已按原 Host、唯一 ContinuousFixtureSession、可信合成 source/唤醒判词、锁 SDK、独立自有假 TLS、SQLite 和原 UI 验证；A 直接答后新 B + 同根改口，A Stop 后 B/C 新根，旧票、独立任务、CAS race、额度、3泡。不要重写这些机制，不需要重新制作 ASR/KWS 素材。原自然模式只提供官方 Messages 与可选官方 web_search，原语音是 ordered PCM chat-only，不获屏幕/电脑操作许可。

精确当前构造器阻止 real+allow_new_roots：`natural_dsh.py` blob fbacc3b6cd0856492cd307b529e0bb4f7af42754、`public_search_wire.py` blob f4e765fe6dd7bc6545840ca80d29b96577e579c0。这是两个独立守卫。原 native 进程 `desktop/qa/native_continuous_dsh.py` blob 23bff8374980b3f3b3e53c1dbcdb2f8c9f68829e 只有单根 --confirmed-live-preview，旧 masked GTK 对话明确一根。原 `continuous_voice.py` blob 33730edec818e9b414e322347815b4fc8d6fc719 已有 same source 实际 standby CAS/new wake、同根修订与 exact Host/SQLite predecessor，`dsh.py` blob bf3d8b288047735e3fb8485324d0d06b047dc2cb 已有每受限天然 root/revision 独立 group，阻断旧票，等待 PID/组退出后才允许后继。不能把 group 退出说成服务端网络已取消。

## 预定的最小边界（默认关闭）

新增独立选择 `--confirmed-live-multi-root-preview`，与既有 --check-assets/--confirmed-live-preview 互斥。必须有本人此新批许可（不能由先前首验、项目或持续监听许可推导）；现原生 masked GTK 风险说明明确跨新的委托、关闭/Stop区别及**整个批次共享**三完整已接受有效模型委托（包含同根改口和不同根/即使接受后在 wire 前撤回）、总最多6次 Messages/3次 Search 尝试，单模型输出上限1024/off，一轮最多2M1S，所有失败未知计已消耗不自动重试。还说明最多90秒实际语音源、150秒总批，不延时/不跨重启；仅本人完整转写与公共搜索词/来源可能交官方 DeepSeek 处理/留存/训练评估、不保证秘密过滤，不口述密码/私人信息，无原音/其他文件/屏/系统输入/任意URL fetch/其他工具。只在此新模式另加默认未选的明示跨根同意控件；未选、取消、关闭、无合格本机掩码 Key、CLI 冲突均零 real relay、零麦/API。正常启动本机麦仍关闭，由本人原按钮开启。真实状态初态明确“可用已批准服务，尚未发送”，进度仅真实回执；不将真实模式称“无真实模型”。

两构造器新增仅受信本机调用者独立 `confirmed_new_roots` 字面布尔，现实新根需 `confirmed=True,allow_new_roots=True,confirmed_new_roots=True` 三项同时且无fixture；默认 false、单根带此额外确认亦拒、替身永不能冒充真实确认。仅 native 新显式入口在真实本人确切勾选/OK 后传此值。它是内部 API 明示信号，不是来自浏览器/模型的授权、不证明意图；一般 CLI/Host/网页/模型工具不能给出。保存无 key/文本的计数，避免新的启动器/任务运行时。

复用旧本机 root sealing/standby/唤醒及同根修订机制：本地已接受实际终态且真实 standby CAS，或同 exact voice task 的 confirmed Stop 才封旧根；必须同一次未退役声源、新真实 acoustic wake，不允许备用 click、过期 source、伪造后继票、他人 root。弱声学只现有 attention-only，不能带同句 suffix。任务进行中沉默无 idle 结束；新的完整改口同根 rev+1。Stop 不关麦、可待命后另新命令，关闭麦才撤整次相关语音委托。新根积极继任之前旧 group 退出必须确证、旧 token 和 request id 整批不重复使用、未知 group 禁止新 spawn/admit。新根不带旧目标或回执；连续源原会话与原任务树不变。

新 real-multi 模式本地须保守核对已接受完整有效模型委托总数，不仅实际 relay bind/HTTP 次数；旧已接受、wire前即被新起声撤回也消费，不退款；第4不建新委托、不送模型，短状态提示，仍可本地Stop/关闭。独立 capability 撤回应纳入实际gateway 进度及末回执守卫、原已接受旧流不落新任务。当前旧真实/假TLS路径保持已验约束，不为新模式放宽。

## 验证合同（设计冻结时未执行）

1. 两构造器独立拒缺任一真确认、冲突、非字面布尔。原真实单根在现确认下不升级，新明确勾选才允许，旧首验/默认/--check-assets 功能不改。测试 fake key、socket/real HTTPS 硬拦，仅 private TLS 或明确替身 transport；不调用真实官网。
2. 原 native masked dialog 用可观察替身 Gtk 事件实际验证初始未勾、取消/关闭、旧模式、明确选择，输入密钥不打印、不暴露、更不进入 Node 环境；三个 CLI 模式严格互斥，未确认无 capability 构造/设备启动。测试不查看真实 GUI 或用户输入。
3. 沿已验锁 SDK + 真私有 TLS 测试原source/Host、完成→新根、Stop→新根、进行中改口、旧组未知、旧票/请求id/回执、profile/project、非法权、第三完整已接受但未送的总额度；新真实配置仅在明确 patch 真实 transport 为同自有TLS/mock 时测试。这不是实际声学/真人/API。保留已有 fake-only 证据，若本轮环境无法执行则明记未验而非补造。
4. 新真 relay 验 fixed official endpoint/认证header/请求纯文本/可选Search、model response / tool result 未授权及 secret scrub，wire 6M3S failure/unknown budgets shared，旧 token 全退，无 retry/fallback；旧 actual remote 可能已收到不可保证消除，未知不续同旧请求。最终需正式适配review及用户独立批准未来真实批次；不追云环境反复重建，不改首验3ffa或 main。
