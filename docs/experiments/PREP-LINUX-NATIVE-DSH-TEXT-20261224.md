# Linux 原生小黑洞 · DSH 仅文字纵向接线

## 起点、目标与实际边界

锁定最新公开 main `ffcf7673f8e3d947909bd202d001bc9332bacf96`（tree `245c81aadb28a45032844c7597ccbd8cace6926c`）。按 [START-HERE](../../START-HERE.md)、[CORE](../../CORE.md)、[TASKS](../../TASKS.md)、[PROJECT-STATUS](../PROJECT-STATUS.md) 及负责人允许灵活工程顺序的要求，从实际可体验的 Linux 原生浮球接同一 DSH 文字运行时：当前 2.2 真正权限准入仍红、2.3/2.6 未签。不是另设里程碑，也不把已认可独立接管视觉预览当真实能力。原默认 `desktop.host --native` 的 Linux guard 同时禁止所有模型，故普通输入未连 DSH；现只接明确 `--native --dsh` 的**仅文字**路径。维持原 Linux GTK/WebKit、原球19幅素材、原短输入、原 Host HTTP 和任务ID/修订、原私有 DshGateway→pet.ts→sdk-minimal→DeepSeekHarness（同锁 CLI/SDK 0.3.0-rc.4；原 desktop.patch.yml 禁已知工具、MCP、会话日志及包清单等贡献插件、拒审批），不另造 Agent，不接旧 Hermes、语音、视觉、工具或系统输入。

`scope_access=None`，只在该精确新入口拒所有 preview/permission 命令及对应公开/私有核对投影，不把普通文字答复引去看屏核对；其他模式原 2.1 原生关联实验、普通Host、视觉与权限门不改。原 `dshTask`、本机 Stop、显式新任务/同任务追问及绑定改口、失败与晚答复隔离仍复用原路径。原界面使用同一任务/修订和可信 `dsh_text_reply` 标明文字建议，固定简报/点击详情/X仍用原三卡队列，不意味着目标实际完成、工具或电脑操作回执。真实外部文字时短输入提示 DeepSeek、可能费用/留存；隔离回环明确写本机虚构、非真实模型。普通未带 DSH 的文字不上送；同版本的后续 DSH 提问包括当前对话上下文，切换/明确断开/失败后旧会话不会自动续办。只有用户显式 `DSH 续办` 才附已存项目进度。真实配置与同意是另一步，不用虚构答案假装已连真实模型。

### 固定接收方与费用

锁版官方 SDK [0.3.0-rc.4 锁定源码](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3) 实际源码：`dsh-sdk-client/src/types.ts`, `src/api.ts` 支持初始化 maxTokens/effort，`dsh-llm-deepseek/src/serialize.ts` 序列化 `max_tokens`。仅此 Linux 原生文字模式通过私有进程配置传 `maxTokens:1024`、reasoning off（思考模型配置为 disabled），而不是把所有旧生产模型默认改掉；同版真实回环验证该请求限制。限制输出 token **不是硬费用、输入 token 或远端消费总预算**。正式固定供方 DeepSeek：`POST https://api.deepseek.com/anthropic/v1/messages`，官方域名配置还可能请求 `GET https://api.deepseek.com/models`（模型目录，同服务凭据，有后台刷新机制；回环非官方 origin 不触发）。实际 SDK 普通用户/会话标识头仍可能发送；本机 Host taskId/revision/路径不作为提示发送。该通道没有 Files/图像、语音或执行授权；配置默认关闭的其他插件不等于运行时操作系统沙箱，更不等于真实服务留存全部可控。真实接收、费用、模型判断质量、真实目录流量均未验；用户有意在知情条件下配置/发送后才可能发生真实服务请求。本轮不用真实 key，不向实际域名发测试请求。关窗/撤回后本机禁止迟到答复、不会自动重试，已送达的文字无法撤回，云端是否处理/保存仍需核对。DSH 本机临时会话正常退出清理；强杀/锁竞争可能残留。委托首次写入本机目标，正常撤销清除正文保留身份，异常退出未作数据清除保证。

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

**后续真实服务仅在单项接收方、可能留存和费用经本人明确批准后**，用户自行安全配置 DEEPSEEK_API_KEY 环境（不要打印/提交）及已核绝对 Node 根目录 `XUKONG_DSH_NODE_ROOT`，保持独立私有档案。运行 `/usr/bin/python3 -B -m desktop.host --native --dsh --profile /path/to/new-private-profile`，用本人明确 DSH 前缀输入一条虚构、短目标。不带 --dsh 则离线，不自动转发普通文字；退出/「结束 DSH 会话」结束本机等待/显示。无真实键、图、麦或权限测试不能开启那些能力。上述命令说明是后续配置步骤，不表示已经获得真实云费用许可或实际运行成功。

## 本轮组合证据和剩余

- 云端 Node v24.24.0/npm 11.21.3：使用原锁 `npm ci --ignore-scripts --no-fund --no-audit` 安装667包，不改 package.json/lock；SDK实际固定0.3.0-rc.4。独立 C 复验锁源原默认 256000 max_tokens/high，而仅本次参数回环1024/disabled，tools为空。真实官方目录来源单独核实，不把假回环当真目录证据。
- `python3 -B -m unittest -v desktop.native.test_linux_dsh_text` **5/5**：原 Linux Host.main、真正 authenticated HTTP、仅本机假接收器及锁版SDK，实际两轮相同task/revision，第三轮已收后停令/迟答丢弃，旧修订控制409、0追加；三条实际 Messages，各 max_tokens1024、thinking disabled、tools为空、0 Files、0图片、Host task ID不入提示。其它接收器、scope/preview、麦克风和执行命令拒绝，默认离线无 worker，保留的假key不能直连正式端，原选项拒绝无扩权。独立真实 native runner 的替身接缝测试也由同一 QA.run 真 HTTP+SDK 收到唯一虚构请求，回执和直接退出0真实通过；图形 runner 仅替换为测试调用者，云无真实窗口，不冒称用户电脑实测。
- `node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_review_text_feedback.cjs` **92/92**，旧简报寿命/队列/读回、错任务/拒绝/超时等门保持；新增真实模式/本地回环披露、无视觉核对卡、同任务固定非执行回复/详情及X零发送。首个新UI测试直接在短输入打开时要求桌面泡存在，实际按已确认产品逻辑详情/短框打开时暂停并隐藏队列；改成实际收起后检查，原首次90/91保留为测试前置错误，并未修改保护门。

- 原受影响集实际 `python3 -B -m unittest -v desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_dsh_delegation_host desktop.dsh_visual.test_pet_handoff desktop.dsh_visual.test_authorization_boundaries` **71/71**。真实锁版 SDK、文本身份、撤回、准备/视觉权限、原入口故障反例保留。原整个桌宠 `node --test desktop/pet/tests/test_*.cjs` **205/205**；`cd packages/xk-agent && npm test` **10/10**（含 tsc、原图像/文字回环、撤销、预算）。集合重叠不相加，未做真实真机/真云测试。

当时尚需 B 实机；核心原窗→本机锁 SDK 回环后经下节限定实测，X/右键退出此次仍未验。真实模型、目录服务和费用、实体麦克风/屏幕输入、纯Wayland/Win/mac、2.2/2.3/2.6、R7 都未验。本轮独立分支，未改 CORE、TASKS 里程碑状态、原视觉资产或发布；回退不采用独立分支，保留正常原生离线壳与用户档案，不重放旧请求。下一步仅明确授权下的真实文本单项/随后独立语音来源适配，仍守 2.2 前置门。

### 独审补齐私有 SDK 入口的假密钥拒绝

首版 [eeb8754](https://github.com/weiyu199173/KouWen/commit/eeb8754f1250e3cb496a61448f2f3ac20264c10f) 已在正式 Linux native Host 拒绝保留假密钥直连；C 独审发现手工直接启动私有 Node bridge 并配置 native-text-only 时，若假密钥没有配本机端口，仍可能试图初始化正式 SDK。此次仅在 `withSession` 创建临时 SDK 目录/启动 Harness 前同样拒绝；保留旧入口配置，合法假密钥+已核回环端仍可用。新 SDK 单测先实际阻断 named mkdtemp 初始化原语，即使防线回退也不能启动 Harness 或外网；保留假密钥和前后空格两反例均按预期拒绝、创建 SDK 临时目录/调用/出站为0。重新运行锁版 SDK **11/11**（原10＋此反例）和 native text/QA **5/5**，单轮真SDK假收件/直接子退出0。无需重测无增量的角色或 UI，不改变本机真实窗口与真实外部服务尚未验收的状态。


## 独立实机 B 核心通过（固定初版，不误写成后续防御差异实测）

真实代码 [eeb8754](https://github.com/weiyu199173/KouWen/commit/eeb8754f1250e3cb496a61448f2f3ac20264c10f)、Git tree `c484055cf36fc25cc2f61f5b9ae49c21981aaf02`。同一 Ubuntu GNOME Wayland/XWayland 真正原生小黑洞；在本机独立临时工作树下载并核官方 Node x64 SHA、Node 24.22.3/npm 11.19.1，仅安装原锁667包，lock SHA未改；`node cli.ts --check-install` 实际 `failed=[]`、`dshStarted=false`。没有全局安装，没有读取用户密钥或旧档案。

- 一次实际原球点开快捷控件→键盘按钮→原生键盘焦点命中短输入框，真实鼠标/键盘（不是网页JS代按）输入完整33字符虚构指令，真实发送。原短框显示「蓝球乘纸舟（本机虚构回环答复，非真实模型）」；原详情同一委托可核对（current，verified=false，preview=false）。收起原短框可见真实固定简报本窗1/修订1，明确非真实模型或操作；实际再点击该泡能读到同一文字答复。真实本机 UI 与真实锁 SDK 的**合成接收器**闭环通过，不是实际云端理解质量证据。
- 实际 QA 接收器仅1请求/1接受/0拒绝、精确单文字、tools空、Files0；实际直接子进程退出码[0]、`normal_direct_reap=true`、`native_returned=true`、QA整体退出0，专属窗口销毁。真实云/API、真实模型、媒体/麦克风、真实采屏、系统输入执行器均0。本机替身当次明确显示，任务文字与实际执行区分、没有私有看屏核对票。
- 最后再次关详情尝试中，独立 XTEST 守卫无法确认点击仍命中本次自有窗，保护性未点（这不是已执行且失败）；此轮最后的固定简报 X/右键退出**未实机核验**，真实退场由专属窗口销毁完成，不写作右键成功。没有因这个测量阻碍反复弹窗，不抹首次实测记录。
- 之后冻结 [40cc7f7](https://github.com/weiyu199173/KouWen/commit/40cc7f7490d638feec4757c636308df53de5c303) tree `42ab0a650d13424dd8ad21a0d8d636cc68877f9a`：仅 SDK 私有保留假密钥无回环时在初始化前拒绝（3文件含单测和文档），原 QA/Host/UI/真实锁包不改。此前 eeb 真窗仅按 eeb 签证，40cc 合法回环同接线云端定向真实 SDK 核对5/5、原 SDK 11/11，无错误，私有初始化反例0启动/出站；C 对 eeb 另独跑受影响 JS43/43、伪造父进程配置被白名单剔除/真实锁版回环、1024/disabled、0工具。集合有重叠不相加。B 在同一固定40cc代码追加本机**离线前置反例**1/1（不映射窗口）：独立测试进程 seccomp 禁 socket/socketpair/connect 等及 io_uring，先核 IPv4/IPv6/Unix socket 均 EPERM。首轮测试 runner 默认隔离的 IPC spawn 被过滤，断言未执行；不解除网络过滤，仅改 `--test-isolation=none` 执行相同命名测试，6ms 通过，两种保留假 key 均在 SDK 初始化前拒绝，mkdtemp/use 未调用。此为本机离线防误用证据，非另一轮真窗。仍不宣称真云接通。

### 唯一后续真实文字单项（需要本次知情明确批准）

真实服务拟在相同原生入口独立新档案，仅一轮上述虚构短标题，真实固定 DeepSeek 接收方可能有模型目录同源 `GET https://api.deepseek.com/models` 和 `POST https://api.deepseek.com/anthropic/v1/messages`，无图片/设备许可；输出请求最多1024 token（不是总费用限额），对话可能计费及被服务留存，已送达内容不能撤回。只由用户本人在本地终端安全输入 DEEPSEEK_API_KEY（不要把密钥发到聊天或命令历史）并配置已核 Node 绝对根目录，批准后才启动 `/usr/bin/python3 -B -m desktop.host --native --dsh --profile /path/to/new-private-profile`；可以由 shell 安全读入值，例如 `read -rs DEEPSEEK_API_KEY; export DEEPSEEK_API_KEY`，退出后 `unset DEEPSEEK_API_KEY`。预期只有真实文字建议、不等于系统操作或目标完成；关闭会话后核对己有直接进程、无新请求，真实服务可能仍保留已收到内容。不自行开启真实服务、麦克风、屏幕、输入、其它供应商或长期开通。阶段2.2仍红，2.3/2.6、Win/mac/纯Wayland、R7均未签；其他已认可的交互与独立接管光效属于各自证据，不能混合证明本轮功能。
