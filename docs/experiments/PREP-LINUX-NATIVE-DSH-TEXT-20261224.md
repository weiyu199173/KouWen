# Linux 原生小黑洞 · DSH 仅文字纵向接线

## 起点、目标与实际边界

锁定最新公开 main `ffcf7673f8e3d947909bd202d001bc9332bacf96`（tree `245c81aadb28a45032844c7597ccbd8cace6926c`）。按 [START-HERE](../../START-HERE.md)、[CORE](../../CORE.md)、[TASKS](../../TASKS.md)、[PROJECT-STATUS](../PROJECT-STATUS.md) 及负责人允许灵活工程顺序的要求，从实际可体验的 Linux 原生浮球接同一 DSH 文字运行时：当前 2.2 真正权限准入仍红、2.3/2.6 未签。不是另设里程碑，也不把已认可独立接管视觉预览当真实能力。原默认 `desktop.host --native` 的 Linux guard 同时禁止所有模型，故普通输入未连 DSH；现只接明确 `--native --dsh` 的**仅文字**路径。维持原 Linux GTK/WebKit、原球19幅素材、原短输入、原 Host HTTP 和任务ID/修订、原私有 DshGateway→pet.ts→sdk-minimal→DeepSeekHarness（同锁 CLI/SDK 0.3.0-rc.4；原 desktop.patch.yml 禁已知工具、MCP、会话日志及包清单等贡献插件、拒审批），不另造 Agent，不接旧 Hermes、语音、视觉、工具或系统输入。

`scope_access=None`，只在该精确新入口拒所有 preview/permission 命令及对应公开/私有核对投影，不把普通文字答复引去看屏核对；其他模式原 2.1 原生关联实验、普通Host、视觉与权限门不改。原 `dshTask`、本机 Stop、显式新任务/同任务追问及绑定改口、失败与晚答复隔离仍复用原路径。原界面使用同一任务/修订和可信 `dsh_text_reply` 标明文字建议，固定简报/点击详情/X仍用原三卡队列，不意味着目标实际完成、工具或电脑操作回执。真实外部文字时短输入提示 DeepSeek、可能费用/留存；隔离回环明确写本机虚构、非真实模型。普通未带 DSH 的文字不上送；同版本的后续 DSH 提问包括当前对话上下文，切换/明确断开/失败后旧会话不会自动续办。只有用户显式 `DSH 续办` 才附已存项目进度。真实配置与同意是另一步，不用虚构答案假装已连真实模型。

### 固定接收方与费用

锁版官方 SDK [0.3.0-rc.4 锁定源码](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3) 实际源码：`dsh-sdk-client/src/types.ts`, `src/api.ts` 支持初始化 maxTokens/effort，`dsh-llm-deepseek/src/serialize.ts` 序列化 `max_tokens`。仅此 Linux 原生文字模式通过私有进程配置传 `maxTokens:1024`、reasoning off（思考模型配置为 disabled），而不是把所有旧生产模型默认改掉；同版真实回环验证该请求限制。限制输出 token **不是硬费用、输入 token 或远端消费总预算**。正式固定供方 DeepSeek：`POST https://api.deepseek.com/anthropic/v1/messages`，官方域名配置还可能请求 `GET https://api.deepseek.com/models`（模型目录，同服务凭据，有后台刷新机制；回环非官方 origin 不触发）。实际 SDK 普通用户/会话标识头仍可能发送；本机 Host taskId/revision/路径不作为提示发送。该通道没有 Files/图像、语音或执行授权；配置默认关闭的其他插件不等于运行时操作系统沙箱，更不等于真实服务留存全部可控。早期隔离轮未用真实密钥、未向实际域名发请求；后续仅一次真实文字回执见下节，费用、模型判断质量、真实目录流量/HTTP次数仍未观测。用户有意在知情条件下配置/发送后才发生真实服务请求。关窗/撤回后本机禁止迟到答复、不会自动重试，已送达的文字无法撤回，云端是否处理/保存仍需核对。DSH 本机临时会话正常退出清理；强杀/锁竞争可能残留。委托首次写入本机目标，正常撤销清除正文保留身份，异常退出未作数据清除保证。

## 实际入口（独立候选）

先在测试机自己的独立项目副本中取得并核验符合 package.json 的 Node（例如 24.22.3 官方解压目录），进入 `packages/xk-agent` 安装原 lock：`npm ci --ignore-scripts --no-fund --no-audit`；`node cli.ts --check-install` 不开网络模型；没有安装锁包不得声称已可用。不全局安装。回项目根，先默认离线：

```sh
/usr/bin/python3 -B -m desktop.host --native --profile /path/to/new-private-profile
```

**唯一隔离的真实窗口+SDK本机替身单轮演练**（无需密钥、专属临时档案、限时退出）：

```sh
/usr/bin/python3 -B -m desktop.qa.native_dsh_text_loopback --node-root /absolute/path/to/verified-node-root --seconds 90
```

实际点原球→键盘→短输入框发送下列精确虚构文字（不使用用户隐私），等回执后查看详情／收起让固定非执行简报出现，X仅关闭展示，右键退出：
`DSH 为虚构的蓝色小球乘纸船写一句短标题，只回复标题，不操作电脑`。
预期真正锁版 SDK 到 **仅本机合成 HTTP** 收件器，返回 `蓝球乘纸舟（本机虚构回环答复，非真实模型）`。测试仅允许一条准确文字请求，收件器拒别的路径、重复、其它正文、图片/工具；不保存原始请求或使用用户真实账号、档案或 key，输出计数仅用于复核。跑过其它输入会安全拒绝、不自动重发。期限10–120秒，有独立定时撤销/关窗；退出应统计1请求、1接收、0拒绝、1直接子进程正常退出0。直接子进程观察并非证明全部远端后代或物理资源。QA 的假 key 没有正式 CLI 入口，原生真实入口显式拒绝把保留的 `offline-fixture` 当云密钥。测试只注入真实 DshGateway 的 fixture_port，仍调用原 Host.main 和原 native runner；不搭另一个前端、Agent或权限。

**后续真实服务仅在单项接收方、可能留存和费用经本人明确批准后**，用户自行安全配置 DEEPSEEK_API_KEY 环境（不要打印/提交）及已核绝对 Node 根目录 `XUKONG_DSH_NODE_ROOT`，保持独立私有档案。运行 `/usr/bin/python3 -B -m desktop.host --native --dsh --profile /path/to/new-private-profile`，用本人明确 DSH 前缀输入一条虚构、短目标。不带 --dsh 则离线，不自动转发普通文字；退出/「结束 DSH 会话」结束本机等待/显示。无真实键、图、麦或权限测试不能开启那些能力。上述命令说明并不自动授予新的费用/数据发送许可；已获准完成的一次真实单项与具体限制仅见下节。

## 本轮组合证据和剩余

- 云端 Node v24.24.0/npm 11.21.3：使用原锁 `npm ci --ignore-scripts --no-fund --no-audit` 安装667包，不改 package.json/lock；SDK实际固定0.3.0-rc.4。独立 C 复验锁源原默认 256000 max_tokens/high，而仅本次参数回环1024/disabled，tools为空。真实官方目录来源单独核实，不把假回环当真目录证据。
- `python3 -B -m unittest -v desktop.native.test_linux_dsh_text` **5/5**：原 Linux Host.main、真正 authenticated HTTP、仅本机假接收器及锁版SDK，实际两轮相同task/revision，第三轮已收后停令/迟答丢弃，旧修订控制409、0追加；三条实际 Messages，各 max_tokens1024、thinking disabled、tools为空、0 Files、0图片、Host task ID不入提示。其它接收器、scope/preview、麦克风和执行命令拒绝，默认离线无 worker，保留的假key不能直连正式端，原选项拒绝无扩权。独立真实 native runner 的替身接缝测试也由同一 QA.run 真 HTTP+SDK 收到唯一虚构请求，回执和直接退出0真实通过；图形 runner 仅替换为测试调用者，云无真实窗口，不冒称用户电脑实测。
- `node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_review_text_feedback.cjs` **92/92**，旧简报寿命/队列/读回、错任务/拒绝/超时等门保持；新增真实模式/本地回环披露、无视觉核对卡、同任务固定非执行回复/详情及X零发送。首个新UI测试直接在短输入打开时要求桌面泡存在，实际按已确认产品逻辑详情/短框打开时暂停并隐藏队列；改成实际收起后检查，原首次90/91保留为测试前置错误，并未修改保护门。

- 原受影响集实际 `python3 -B -m unittest -v desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_dsh_delegation_host desktop.dsh_visual.test_pet_handoff desktop.dsh_visual.test_authorization_boundaries` **71/71**。真实锁版 SDK、文本身份、撤回、准备/视觉权限、原入口故障反例保留。原整个桌宠 `node --test desktop/pet/tests/test_*.cjs` **205/205**；`cd packages/xk-agent && npm test` **10/10**（含 tsc、原图像/文字回环、撤销、预算）。集合重叠不相加；这一轮云回归未做真机/真云测试。

当时尚需 B 实机；核心原窗→本机锁 SDK 回环后经下节限定实测，X/右键退出此次仍未验。当时真实模型、目录服务和费用、实体麦克风/屏幕输入、纯Wayland/Win/mac、2.2/2.3/2.6、R7 都未验。本轮独立分支，未改 CORE、TASKS 里程碑状态、原视觉资产或发布；回退不采用独立分支，保留正常原生离线壳与用户档案，不重放旧请求。下一步仅明确授权下的真实文本单项/随后独立语音来源适配，仍守 2.2 前置门。

### 独审补齐私有 SDK 入口的假密钥拒绝

首版 [eeb8754](https://github.com/weiyu199173/KouWen/commit/eeb8754f1250e3cb496a61448f2f3ac20264c10f) 已在正式 Linux native Host 拒绝保留假密钥直连；C 独审发现手工直接启动私有 Node bridge 并配置 native-text-only 时，若假密钥没有配本机端口，仍可能试图初始化正式 SDK。此次仅在 `withSession` 创建临时 SDK 目录/启动 Harness 前同样拒绝；保留旧入口配置，合法假密钥+已核回环端仍可用。新 SDK 单测先实际阻断 named mkdtemp 初始化原语，即使防线回退也不能启动 Harness 或外网；保留假密钥和前后空格两反例均按预期拒绝、创建 SDK 临时目录/调用/出站为0。重新运行锁版 SDK **11/11**（原10＋此反例）和 native text/QA **5/5**，单轮真SDK假收件/直接子退出0。无需重测无增量的角色或 UI，不改变本机真实窗口与真实外部服务尚未验收的状态。


## 独立实机 B 核心通过（固定初版，不误写成后续防御差异实测）

真实代码 [eeb8754](https://github.com/weiyu199173/KouWen/commit/eeb8754f1250e3cb496a61448f2f3ac20264c10f)、Git tree `c484055cf36fc25cc2f61f5b9ae49c21981aaf02`。同一 Ubuntu GNOME Wayland/XWayland 真正原生小黑洞；在本机独立临时工作树下载并核官方 Node x64 SHA、Node 24.22.3/npm 11.19.1，仅安装原锁667包，lock SHA未改；`node cli.ts --check-install` 实际 `failed=[]`、`dshStarted=false`。没有全局安装，没有读取用户密钥或旧档案。

- 一次实际原球点开快捷控件→键盘按钮→原生键盘焦点命中短输入框，真实鼠标/键盘（不是网页JS代按）输入完整33字符虚构指令，真实发送。原短框显示「蓝球乘纸舟（本机虚构回环答复，非真实模型）」；原详情同一委托可核对（current，verified=false，preview=false）。收起原短框可见真实固定简报本窗1/修订1，明确非真实模型或操作；实际再点击该泡能读到同一文字答复。真实本机 UI 与真实锁 SDK 的**合成接收器**闭环通过，不是实际云端理解质量证据。
- 实际 QA 接收器仅1请求/1接受/0拒绝、精确单文字、tools空、Files0；实际直接子进程退出码[0]、`normal_direct_reap=true`、`native_returned=true`、QA整体退出0，专属窗口销毁。真实云/API、真实模型、媒体/麦克风、真实采屏、系统输入执行器均0。本机替身当次明确显示，任务文字与实际执行区分、没有私有看屏核对票。
- 最后再次关详情尝试中，独立 XTEST 守卫无法确认点击仍命中本次自有窗，保护性未点（这不是已执行且失败）；此轮最后的固定简报 X/右键退出**未实机核验**，真实退场由专属窗口销毁完成，不写作右键成功。没有因这个测量阻碍反复弹窗，不抹首次实测记录。
- 之后冻结 [40cc7f7](https://github.com/weiyu199173/KouWen/commit/40cc7f7490d638feec4757c636308df53de5c303) tree `42ab0a650d13424dd8ad21a0d8d636cc68877f9a`：仅 SDK 私有保留假密钥无回环时在初始化前拒绝（3文件含单测和文档），原 QA/Host/UI/真实锁包不改。此前 eeb 真窗仅按 eeb 签证，40cc 合法回环同接线云端定向真实 SDK 核对5/5、原 SDK 11/11，无错误，私有初始化反例0启动/出站；C 对 eeb 另独跑受影响 JS43/43、伪造父进程配置被白名单剔除/真实锁版回环、1024/disabled、0工具。集合有重叠不相加。B 在同一固定40cc代码追加本机**离线前置反例**1/1（不映射窗口）：独立测试进程 seccomp 禁 socket/socketpair/connect 等及 io_uring，先核 IPv4/IPv6/Unix socket 均 EPERM。首轮测试 runner 默认隔离的 IPC spawn 被过滤，断言未执行；不解除网络过滤，仅改 `--test-isolation=none` 执行相同命名测试，6ms 通过，两种保留假 key 均在 SDK 初始化前拒绝，mkdtemp/use 未调用。此为本机离线防误用证据，非另一轮真窗。此反例本身不宣称真云接通。

## 真实 DeepSeek 文字单项（2026-12-24）

**当前结论：真实服务的一次应用文字回执实际成功；人可见的任务与简报反馈未通过。** 产品代码仍为 [40cc7f7](https://github.com/weiyu199173/KouWen/commit/40cc7f7490d638feec4757c636308df53de5c303)，实机使用其文档节点 [195af55](https://github.com/weiyu199173/KouWen/commit/195af556dc15790adbb0e71ae4120afee6090b28)、独立临时项目与档案、同台 Ubuntu GNOME/XWayland、已核 Node 24.22.3 与原锁 SDK/CLI 0.3.0-rc.4。非默认生产权限、非模型图像/操作验收；本次只更新公开证据，不含测试专用私有辅助代码和私人内容。

1. **首轮实际未发送。** 负责人明确同意单轮虚构文字后，在本机由本人通过掩码输入提供密钥。确认后报告界面无响应，原桥在保存会话凭据后清除 URL fragment，而辅助几何检查硬性要求原 fragment，未能取得有效控件位置；未猜坐标、未重复发送。期限结束实际 `gate_claimed=false`、应用受理0、直接 SDK 子进程[]、原生正常返回，整体2。没有提交本轮真实文本；HTTP/费用未观测，不虚报成功。不把 GTK 母进程同步等待认定为唯一根因。
2. **定向修复、无密钥实际复核。** 辅助程序只在同一自有原生 WebView/本机精确 origin 与根路径、同一 XID 上允许原桥清 fragment，异源、错会话和迟到变位仍拒；本机确认即清空隐藏密码栏，明确显示已接收、准备启动、不会自动发送；父进程继续运行 GLib 事件循环并有界轮询/回收子进程。云端合成同源/异源、迟回、一次提交、取消、期限清理正反例通过，实际 GLib 监督无关短时子进程独立事件19次/退出0。实机无真实凭据验证同一 GTK 对话框确认、反馈与实际销毁（1.75秒、35次心跳、mapped0）；首轮独立测试驱动自身 Path NameError 发生于子启动前，修其驱动后只续后半，不重复弹密码窗。原桥清 fragment 后获得有效自有控件，实际原球、键盘、短输入点击/键入、真实 SDK 向严格127.0.0.1虚构收件器实测1请求/1接受/0拒，直接子[0]；父循环240次50ms心跳，窗口销毁、整体0。独立网络 namespace 因 EPERM 未建立：本次仅应用级回环约束，非 OS 断网证明。以上均非真实服务发送。
3. **第二次独立同意后的真实单项。** 2026-12-24 04:00 UTC+08 负责人明确再次同意同一限定测试。本机本人自行通过掩码输入提供密钥，确认可见、原桥清 fragment 后仅观测自有控件。实际鼠标点球、键盘、输入框自然获得原生焦点，物理键盘提交一条合成用户轮、一次主动 Send；应用不自动重发，未开展第二轮。实际 `gate_claimed=true`、`admitted_turns=1`、`current_text_reply_at_close=true`：真实原 Host 同时核对 `dshTextOnly=true`、接收方 `deepseek`、`replySource=dsh_text_reply`、`phase=done`、没有已核实操作回执、没有视觉预览。原生正常返回、直接子进程[0]、`normal_direct_reap=true`、整体0；真实图片、麦克风、屏幕和系统执行均0。单独临时运行环境清理，未读取或归档密钥、剪贴板、原诊断或实际答复正文。
4. **用户亲眼反馈不足。** 本人随后反馈没有看到气泡浮现，不清楚任务是什么或情况如何。真实文字当前回执不能证明用户看见短框/简报，也不是执行核实；该单项人机反馈未通过。此前隔离原生固定简报可见证据保留，不得迁移成此次真实测试可见。暂未确证短框、状态投影或关窗哪个环节导致实际观感；下一轮严格本机 SDK 回环按同一真实原生发送流程先复现，再定向修任务/状态、等待/完成简报可见性及点击详情，保持固定卡和手动 X/无重复执行。

**许可和剩余边界。** 真实固定 DeepSeek `deepseek-flash`；按冻结 SDK 的配置，可能有同源 `GET https://api.deepseek.com/models` 与 `POST https://api.deepseek.com/anthropic/v1/messages`，本次未逐跳观察实际 HTTP/POST 总数、usage 或账单。1024 输出 token 请求限制及 reasoning off 在锁版真实回环已证，真实发送使用同冻结配置，并非硬费用、总 token 或留存上限。应用的一轮不保证 SDK 所有异常分支只有一笔 HTTP。已经收到的内容不能本机撤回；临时清理不证明远端删除、无 swap 残余或整树进程均停稳。任何下一轮真实请求、长期启用或其他数据/设备均另需明确许可。不重复验证已通过的真实文字回执来修界面。默认普通原窗离线；不采用候选即可回退到原 main 的原生离线壳，不重放旧请求、不开其它运行时或权限。

2.2仍红，2.3真人语音/指针/画面、2.4真实多模态理解、2.6真实操作/独立核验回到简报、2.7/2.8闭环、Win/mac/纯Wayland与R7均未验收；不修改 CORE、原角色、主线与阶段目标。

## 原生任务状态反馈修补

负责人真实单项反馈未看到任务与简报后，本轮从证据提交 [262b94c](https://github.com/weiyu199173/KouWen/commit/262b94c78daa988ffdf4886ad7434eeee6f9514d) 定向修。**首轮真实成功仅是原Host文字回执、本人视觉反馈未通过这一事实不得覆盖；本轮不使用真实API或付费服务。** 原实际 shipped UI 源码中 `paintBriefs` 在 panel 打开时 hold 并隐藏整个简报区，原接受文字回执仅清输入、不收框。用旧版精确代码和原隔离 DOM 夹具，经可信提交回执与同任务 thinking/done，实际短框仍开、短框内有答复、外部简报隐藏且0节点；不另提交，手动收框即出现固定文字回执。此为明确复现路径；本人首轮实际窗口/可见情况未取样，不能断言是唯一原因。

- [7f2985e](https://github.com/weiyu199173/KouWen/commit/7f2985e1a557970b66f3be3d3ca0ab17643d1008) tree `a7e0ada6fcc9ef708337fc22f73d4152945194ff`，生产只改原Host及原三份 UI 脚本，另原测试三份。原Host仅在精确当前档案委托、修订、实际本机文字轮与现有当前任务证据通过时投影 `dshTextTurn`（任务、修订、显示用序号及 waiting/reply/failed），不写入模型上下文、不含目标或授权，专属失败来源不冒充普通 help 或成功。真正同一次文字 HTTP ACK 与同轮新鲜状态配对，且当前仍是本人原短框、未继续编辑或重开/切别的面板、未失联时才自动收框，不抢焦、不自动开详情或发送。可见等待保持到回执/手动隐藏，Stop 仍可明确撤回当前委托；同节点固定完成/未返回答复，明确不是工具/电脑操作。点击只当前正确详情；X 不停止，不重投。目标名仅本页经自己的 ACK 对应实际提交的至多20个字符、过滤识别出的敏感格式/控制字符/长串，未知来源仅通用名称。不另调模型取名，不在状态或持久历史存原目标、凭据；旧任务/新轮、普通帮助、失联清除标签。三泡共同轨道、底层权限、锁SDK、默认离线和原19幅资源不变。
- 独审发现实际 Host 的同任务并发完成安全刷新（`replyRefreshPending`）可能暂缺精确事实，导致本页目标名过早永久消失。[e81d594](https://github.com/weiyu199173/KouWen/commit/e81d5944b145d5c6d76e1aecb48d5f0fac74381f) tree `a55f9efe289c4fcd10f5fae8e701ccd8ae0cc2ed` 只在精确同task/rev中间刷新保留本页摘要且不显示，确认同turn后恢复；新任务、新轮、普通help、断线清除。C 对精确最终树的五组自拟反例全过，未新增权限或外发。
- 本轮当前最终脚本受影响专项 `node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs` 47/47，全部原 pet 测试209/209；第一次全套因只读云运行环境使既有测试创建临时目录 EROFS，未改断言，同原条件许可的隔离可写测试环境复验全绿。真正原Host/原SDK本机既有组合 `python3 -B -m unittest -v desktop.native.test_linux_dsh_text desktop.assistant.test_dsh_feedback desktop.test_dsh_delegation_host` 32/32；再添实际本机 HTTP 503 失败/随后本机普通help独立1/1，真实本机模拟接收端1 POST、0重试，失败不误报、不污染普通帮助。测试集重叠不相加。真实操作和真实模型请求数0；真平台仅以下实际Ubuntu GNOME/XWayland。
- **真实原生 B 核心复验（固定 7f2985e，真实 SDK 仅本机虚构端）**：同台 Ubuntu GNOME/XWayland 原宠，真实物理鼠标/键盘一次 Send 后独立短框自动隐藏、等待固定泡实际 visible，原目标20字摘要、Stop 可见，最高1节点；原窗自有等待区域 ARGB 156/156 非零。真实完成状态使用同一 DOM 节点、相同矩形、alpha1，摘要仍在，文字回执标非操作；原球外空白252/252透明。真实锁版SDK唯一127.0.0.1接收1/接受1/拒0，直接子[0]、清理正常，真实模型/麦/采屏/系统输入执行0。独立 QA 误断言成功后 Stop 应隐藏而终止后半；实际当前 DSH 委托仍可撤回，本保护控件不应被错误去掉。因此本轮完成区域实际像素、点击详情及手动 X 未核，保护性结束并清理。固定泡同节点和状态可见已实证，不写成上述余项通过。
- **最终 e81d594 单次定向实机未完成提交**：原透明空白252/252、实际点球/键盘/输入框自然焦点通过；独立实体键盘的合成中文输入校验未完全相等，归属保护停止、未 Send，收件0、SDK子0、清理正常、实际媒体和执行0，原窗销毁 mapped0。输入差异原因未定位，不放宽验证/不再重复开窗尝试。最终这一小差异有云专项及 C 独立5/5证据，不能把 7f 真正收件及终态可见迁移成 e81 的同条件实机通过。

**下一条工程任务**：本人进一步要求真正流式任务进度。以上等待固定至文字答复只是最小基础反馈，尚非完整流式进度；下一轮按已确认同一共同轨道和最多三个可见，接实际 Host 接收、实际向 DSH 交接、真实公开 SDK 事件及结束/失败/暂停等已证阶段，用任务/修订/文字轮/序号去重。正常进行中用有区别的临时简报，完成/中断/真正待确认固定，运行中可见任务入口和停止；不以定时器、虚构百分比或模型内部思维充作进度。独立严格本机SDK验证，不新增真实API、屏、麦、操作或其它权限。本轮未获负责人合入授权、未改变里程碑，main 仍保持原主线；如需回退，保留原主线和本机档案，不重放之前真实服务请求。

## 真实文字进度流

本轮从用户确认的独立归档 [da659a8](https://github.com/weiyu199173/KouWen/commit/da659a85f4b03f4b4d32add9b0fdc151dc91b3b9) 继续，不改已记录的真实文字单项、反馈修补及失败记录。本次代码 [4cda079](https://github.com/weiyu199173/KouWen/commit/4cda0799d9c6943afd61281121ac107dd413953f) tree `4c91ebc28cb587338066e148f561631fd81b4cc9`，十现有文件，未改SDK/CLI依赖版本、插件清单、授权、设备/真实网络或视觉资产。

- **实际可观察事件**：原 Host 本轮接收 `accepted`，原 DshGateway 一次真实本机 pipe write/flush 完成 `handoff`（不证明远端收件）；原官方锁版SDK `HarnessSession.run(input,{onNotification})` 在自身根session、匹配本次 prompt 持久入队后观察 `agent/inbox/spliced`、`step/start`、非中断有公开text的 `assistant/message`（根会话已形成文字，不是逐token，也不等于目标已完成）；原实际当前合法完整结果/失败后才 `reply/failed`。锁版公开SDK不暴露原始 `agent/assistant-stream` 的逐token流；不读取其内部推理/尝试。不转发任何原通知payload、session id、目标/答复正文、诊断或用量。本私有帧只含原req/task/revision、固定stage/局部顺序；一次admit及原总时限不续命。重复/错误范围/非法序号/额外字段拒绝，观察者不得因UI故障重派模型。原 Host 在锁内严格核 exact 当前任务、修订、轮、owner/project 及已授权一次发送，迟到失效不发布；累计实际事件只显示本地的非权限序列。程序使用原 SDK，不新增第二运行时或附加模型调用。
- **实际共同气泡流**：一个真实累计事件一个独立简报键（任务、修订、文字轮、事件序号）；重复快照/乱序/旧轮绝不新增；正常本机接收、交接、SDK 收件、模型步骤、公开文字形成均临时从原共同轨进入，最多三现有节点，沿已验安全间距、同一生命周期/压力加速。终态固定，优先尊重同轮待呈现实际阶段，不造独立轨道或流式百分比；先前阶段标明曾发生，最新实际状态在任务入口始终独立于简报寿命；多阶段仍只有本机一任务/修订观察，不冒充子任务树。固定暂满则待显示，不挤掉固定卡。X 不关闭实际任务，停止由原宿主按身份撤回，已经送达的请求/作用未知不报已撤销远端；与同轮详情点击只读。旧目标摘要不随轮次/任务/普通帮助迁移。
- **云实证**：锁SDK `npm test` 13/13（含 tsc、原隔离用例）：真正本机接收器主动延迟回复，SDK 已记录收件及模型步启动实际发生在其发送文字前，公开文字形成后收到原完整回复，仅1个本机POST；观察者只核枚举，不读推理，子树/重复/断言期中断/仅reasoning等否决，观察者抛错不导致原run重试。原 Host / 真实锁SDK / 本机HTTP 六专项 6/6，真实完整轮观测6个有序阶段；挂住接收后只前4阶段，撤回后未读旧答复；本机503的精确失败为前4+failed、同轮普通help另处理，1本机POST/无自动重发。原Host/DSH/视觉/授权相关组合77/77（包含6，不相加），额外私管7类错身份、序号、额外原文/推理、错误顺序/重复真实替身进程反例1/1；全原桌宠212/212、最终共享轨/专属视图50/50（重叠），六个不同真实状态事件合成高水位、进度自然退场不影响任务面板/Stop、终态及撤回单独固定、任务列表一项/同轮详情、X零追加。C独立源审核未见安全阻碍。不涉及真实费用/数据外发或设备。

**真正 DSH 原生任务树是另一个已获准并行准备范围**：锁版官方 `dsh-agent-team` / `dsh-subagent` / `dsh-tool-todo` 等在当前最小文字 profile 未挂载，当前进度仅根文字轮；不从 root idle 或文字返回推整树完成。独立 [ce15349](https://github.com/weiyu199173/KouWen/blob/ce15349ea8ac546d8165e0cf17348459da2780dd/docs/experiments/PREP-DSH-NATIVE-TEAM-20261224.md) 固定预备实际官方 Team DAG 与两 child、官方wait及根汇总13虚构POST，父取消两个在途子连接7虚构POST，无假完成/汇总；工具、并发、深度、任务数及收件次数均局限独立本机替身，不能当真实费用、OS隔离或产品签核。负责人已同意提前准备4.3，不另造任务运行时，下一轮优先复用官方协议提供父/子身份、任务真实状态、进度和撤销，严格独立权限；4.3/4.4未签，不能与本轮根文字进度混淆。

**最终固定代码 4cda079 一次真实原生本机回环（本人实际设备环境、非真实服务）。** B 在原 Ubuntu GNOME/Wayland 的 XWayland 原宠内，实际物理鼠标/中文键盘输入校验准确、唯一 Send、短框按接受后的真实同轮身份自动收起，无 JS 代按。仅本机虚构SDK收件端用于观察，访问信息限定本次自有原窗：

- 原Host 实际当前六枚举按顺序 `accepted → handoff → sdk_received → model_step → text_formed → reply`。六个不同实际 DOM/原生显示节点顺序在 0.41、2.61、5.27、7.98、10.67、13.35 秒出现；各阶段自有窗 XComposite ARGB 115/115 非零。五个临时实际持续上升、淡出（后四首次 Y378.35–379.46、末 Y206–213/alpha .042–.076；首项首采已 Y370.8，不冒称其严格出生采样）；最高3个、净距最小8.0px、不重叠。18.71 秒临时全部退场，最终文字回执固定 Y380/alpha1；同轮真实任务列表始终1、实际任务入口及停止可到达，目标摘要一致。没有使用定时器编造状态；时间仅为呈现采样。
- 实际点固定泡进入原同一虚构文字答复详情，`verified=false`、无预览；真正关详情后点 X，简报消失，收件数不增加。锁版SDK接收器实际1请求/1接受/0拒，直接子[0]、清理正常，QA与原窗口进程正常退出0，owned mapped0；原浮球透明空白252/252。真实模型/真实媒体/真实屏幕/系统输入执行0。这是严格本机替身的真实用户入口/UI证据，不是云服务、多模态、真实团队或真实系统操作验收；本人未另行亲眼确认这一轮观感。无需继续重复同一回环或真实付费请求。

**恢复/下一目标：** 独立候选可见进度流已具备本机真实原窗+锁 SDK 回环的上述限定证据，但仍非阶段2.2/2.3/2.4/2.6/R7 或真正团队任务4.3/4.4通过。当前主线默认离线，未经明确合入许可不改变 main；生产任务团队工具仍关闭。下一轮利用官方原生图/子会话预备，接真实根/子/官方任务/任务修订/依赖/顺序与真正整树结束的本机受控投影，不自己建第二任务运行时或用假子任务占泡，不因内部SDK支持就开放实际设备/网络/预算。用户欲体验的真实子智能体进度须有相应实证与权限。
