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


## 实现及结果（真配置的受控候选，未真实启用）

独立源码/测试冻结远端 `0855550859add15054752190d524566218567bc1`，父基3dfbb compare ahead11/behind0，8个预期路径（6源+1测+此设计）。本机受测 `510fb13d6312deb4de9e971562e613222a1f202a`，tree `df14df0c1c10ad47814772c311c73b97354721e0`。本机 Git push 无凭据拒绝，使用授权 GitHub connector 逐文件提交保全，七生产/测试 blob 全部远端逐字/hash 核同，不替换 main：

| 文件 | 最终精确 blob |
|---|---|
| desktop/assistant/continuous_voice.py | b6a17c6fef57a309d6457719ba54df8997fcbdbe |
| desktop/assistant/dsh.py | 5ac85bc01e612f8e6590d6702fb5cf0d97da1266 |
| desktop/assistant/natural_dsh.py | cabac1df8608e0f1341fc7a6c06d90be92169e5e |
| desktop/assistant/public_search_wire.py | ffc319a4078b052b35b582627f7331a3d1a26846 |
| desktop/host.py | 56856dbaac81c8deefea8384e1fec65f89e5c3b4 |
| desktop/qa/native_continuous_dsh.py | ca54bd3a77895989a1c44c8f6b09e3c929411da1 |
| desktop/qa/test_native_live_multi_root.py | 71ab7cdddf41246a1fee8f600f3afe7e1794121b |

实现仅在另选真实新根的内部明示配置下：双构造器严查 `confirmed_new_roots`、真实/fixture 互斥；原有 one-root/原 fixture 模式保留。原 GTK 本地遮罩框额外选项默认 false；未选/取消不读取 key，不进入真实 relay 启动；三 CLI 模式互斥。真实初态说明“尚未发送”，实际源依旧本人手动开启，3ffa659 首验不变、不建议当前替换。新真模式原 Host 明确只接本次可信 voice/fresh/current/连续 owner，不可被 typed/preview 旁路。单源/新醒/旧根修订和既有真实组清退依原现成契约；已接受的完整模型委托在原 continuous owner 同一 Host 事务内记录 actual new/revised task，哪怕 background bind 未发生也计入3，局部剩余额度不按新根重置；已绑定但未 wire 的 request_id 也存该批已用集合。

原 gateway 新真模式把 exact capability current 加进 `_exchange`、进度与末回执；Host 在原进度/最终回复锁内再验独立本地 cap observation（无 source/Host callback 持 capability 锁，正常完成和独立撤回分开）。旧额外 cap 取消不能因为外部 current 暂真而发布迟到回执。已消耗的尝试不退/不发旧请求。原 Python HTTPS 的响应 context / conn.close 和原 SDK 进程组未知拒仍保留；早先口头“stream iterator 未close”未核属本代码缺口，不作为实证或新功能。

### 实际新真配置软件验证

在唯一恢复的 Dot 云源码 checkout 执行，**无 Node lock 缓存恢复、无实际用户机、麦、显示、输入、真实 Key 或第三方网络**。新真配置用显式虚构 key、mock HTTPSConnection 检查固定实际 official host/path/TLS context/headers/body；synthetic response shape，正常流和未知 attempt。可信合成 ordered marks/wake + 原 Host/SQLite 原事务，原 gateway 调用 mocked SDK pipe/dispatch 和真实本地计数/撤回；unknown group 是注入未证 group 记录（非真实 Popen 退出）。Gtk 控件是明确 mock，未显示真实 native 风险/掩码窗或按键。

- 构造/掩码/CLI：旧真实 single-only，新增配置缺任何确认、冲突、非字面 bool、fixture 冒真确认均拒；实际 mock 默认未勾及取消不读 entry，明确勾选才允许取虚构 key，关闭清 entry；CLI 双选拒。普通程序不自动切换。
- mock 真实 mode 三个不同根各2M1S，实际软件累计 6M3S、3 binds，各新根仅当轮完整目标，无旧文本/本机票/SDK system metadata；旧票零 wire，第4拒。模拟 unknown transport 原计数+1、重试0。已绑定未 wire 的旧 request id 禁止穿根复用；独立旧范围撤回不伤后继，完整新根被独立撤回则最终不再可用。
- 原 Host 三个完整已接受委托全停在 mock worker 的 bind 前（3 accepted、0 binds、0 wire），第4拒、仍原修订3；同一来源 Stop→新的声学事件→新根 B 完成→再次新醒 C，三 root/3 binds/0 real wire，旧回复/旧票/旧 Stop 不污染；第四本地额度拒。模拟未知组清退 gate 真实阻断新 spawn/admit，已绑定2/实际wire0，未知不续；原 cap 被独立撤回、外 current=True 的旧 private progress/末回执拒。原 Host 的 cap 在 gateway complete 后、最终事务前独立撤回，实际原 Host 不发布迟答。
- 最初 8 新过（因 import 原 NextRoot 类额外带5个旧SDK skip）；追加两小项得到 9/10：Host 末回执异步测试单次红（未观测预期 cancelled），单项诊断实际 cap revoke、Host cancelled、无采用答复；测试随后以明确 Host accepted/worker release barrier、实际 revoked event 固定所需交错，去除多余旧测试发现。前版精确本机 b18d68f6e818e47f4402b8e9a859400135da55bb/tree acf5b83d1c7b40e02dce6c39d6ec2c67febdd19b，公开 8f1e3fd00f59d69e833c9cad2a3e9f992b08667a，原软件组合 **57 项 43 通过 / 14 skip**，含新11/11、旧真本机 TLS 测试及旧原 Host；SDK 库缺失的旧项跳过，不重装。不把这些 skip 计通过。
- B 在前版独立发现两个额外边界：关闭先 revoke 后 closed 的间隙，实际纯合同 seal→bind→admit 新 grant 真成立（wire0）；未知共享 Stop 即使 standby true 也不能继续。A 先对旧版本新增两定向反例 **0/2**（proof 非空、listening 错为真）。最终只真 multi 模式修：同一 capability lock 原子 closed/active.retired/revoked/清 successor，relay 关闭仍锁外；未确认 Stop 即同步退役自己声源/旧 proof，绝不因 standby 调用可用而重新开旧/新根；confirmed Stop 后也须原 source 确认 standby 后才出版新根 proof（异常/未知退源）。随后精确最终新套 **13/13（0.353s）**，前述旧57保前版独立证据，未追加重复全套。
- B 前版精确纯5/5，独立 Host 四个测试受只读临时目录限制、0进入产品，不计产品失败/不计通过；其另用原 DshGateway 对象做未知组和独立 cap revoke 两定向 mock 均过。最终三新 blob 精确、closing 实红转绿独立1/1（0.012s），unknown Stop 最终静审；与 A 新13/13分开。

复现新测试（只合成/mock，禁止真实端）：`env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY python3 -B -m unittest desktop.qa.test_native_live_multi_root -v`。本轮实际未运行锁SDK/ASR/KWS、真实 API 或真实 native 操作；旧真锁SDK跨根证据仍是此前 f1f3701/efbb 的假 TLS、可信合成源路径，不拿来充当前真实模式实测。所有实际服务、真人本地再次唤醒以及真实成本/留存、原生交互需本人醒后另行选择新批且闸口复核，仍保持之前 3ffa 单根首验，不合并而替代。本分支也不新增视觉/输入/外部文件能力。

独立 B 最终档案（仅独立证据，不是主实现）[965d1166679bb097b78ef38ec39711a39aff8b88](https://github.com/weiyu199173/KouWen/blob/965d1166679bb097b78ef38ec39711a39aff8b88/docs/experiments/PREP-NATIVE-LIVE-NEXT-ROOT-INDEPENDENT-EVIDENCE-20261224.md)。最终源码 0855550 七路径由 B 独立逐 blob 回读一致。
