# 原连续语音提出范围核对 / Linux GTK 风险呈现：独立接缝验收（2026-12-24）

基线 d595067a41924051521291a7b3aec115b9e002f9。此前 exact 原模型自主 proposal-only 的独立 [5191d757](https://github.com/weiyu199173/KouWen/blob/5191d7571ff63ae00cd0a769229086a6965c7d7f/docs/experiments/PREP-NATIVE-VISUAL-REQUEST-PARENT-SEAM-INDEPENDENT-20261224.md) 记录，包含原实际 Host/锁 SDK 回环及原私页仅 metadata await 的边界、内部 NativeRiskFact 的 real SQLite 档案身份反例。当前用户本人首验3ffa不变，本机真服务、麦、屏、系统输入、物理本人手势均未启用。

## 原 continuous + proposal 的最小独立口径

旧源码 actual Session 的 natural_voice 会令原 PetPreview.disabled；原 private HTTP 此模式仅 voice_capture/attention/Stop。已有 proposal-only Gateway 原 Host 只接受 text，不会从普通麦、唤醒、ASR标记变成操控。后续独立接口须明确关闭真模式、只以实际同 Host 同根 task/revision/turn/完整真实工具终态产生展示用请求，禁止授予Scope、创建Attempt或复用私票。原自然普通mode/真实首验不因测试 flag 自动改动。

计划中的明确本机 fake-only access 以原两轮 exact owned receiver/scope/turn/worker退役门为基础，每轮≤2模型流，总4，旧回执/重放/伪票/不完整或异常终态拒。合成声帧使用既有 SequenceScope/OrderedSpeechMark 及本地可信 WakeDecision agreement，不冒充真实声音、ASR/KWS。独立优先检查一次旧真实 SDK tool 已送、最终文字仍在途时语音新onset即时撤回及同根改口，当前实际唯一文本结果/提议、第三句/Stop/旧根不产生额外 wire，source待命及关闭实际测试释放；普通听写/待命、裸唤醒无发送。原 PetPreview 不得新开；任何私页/Scope routes 仍拒。语音泡由真正原 Host 同一 dshTextTurn/taskId/revision/turn 记录，独立同当前提议 exact source + need enum + requested_not_authorized。不从模型正文、错误/旧revision/turn、额外授权字段推断scope。固定气泡仅“请求核对未授权”；旧fixed、X只关闭通知、详情严格归属、三条上限保持。使用原 split DOM 合成事件不代替物理窗口验收。A冻结代码后定向执行，当前未测。

## Linux native adapter 初轮静审及无窗口实证

精确代码 [2d29d90763543c1dfa03d06afd9e5ab5e7185589](https://github.com/weiyu199173/KouWen/tree/2d29d90763543c1dfa03d06afd9e5ab5e7185589) / tree642b53ff81c96a71545075970f9c2be3dc3d9ce4，`desktop/native/linux_parent_risk.py` blob05fa35c46bf172b984b644b67a668e4482ddd27a，原 test blob3340f2fe68670c7e3286f271363ffe5b98cc1ca2。基于原 ParentRiskConfirmation exact display owner/profile/offer/deadline；新 Linux adapter 没有 CLI/HTTP/JS调用或device/Scope入口，原launcher不构造。

静审：原生选择期限和确认没有普通 Gtk clicked/OK/默认同意路径，只有当前实际 Gdk 主按钮 press/release，send_event==0、actual button event window、master及source device同一、窗口坐标内，Gtk.get_current_event 当前事件副本的字段匹配。消费 press 一次、要求同选中按钮/同 exact 风险 offer、32-bit GDK时间及本地monotonic跨度0<≤5s，过期/owner改变/取消/失焦/原页导航否决。文案显式接收方、工作区、期限、额外风险确认并不授权实际设备。GTK native delivery 不证明用户物理身份，尤其 X11/XWayland XTEST 不能保证识别；未来须独立隔离风险窗口/自己的自动化输入并证明真实同意。目前不做真实父授权或许可消费。

从原public bed7a3a Git archive 加入上述两 exact blobs（不含任何个人数据），在云系统 Python / Gdk3 headless 环境、空 DISPLAY/Wayland、不开实际窗口、不注入，原四项 **4/4 PASS 0.146s**。包括 native 工作区几何、有限期限、纯 pointer identity/时间wrap、真正 Gdk.Event 对象无真实窗口必然拒绝。运行：`env -u DISPLAY -u WAYLAND_DISPLAY /usr/bin/python3 -B -m unittest desktop.native.test_linux_parent_risk -v`。不把 math/Gdk对象合成当真实GTK操作。

两个静审风险已交主线 C，等待精确候选修复：
1. 原 pet unmap/unrealize/destroy 有signal，WebView仅导航/fail/terminated；WebView本身单独unmap→remap而pet仍mapped、URI/对象保持、两次之间未读fact，原 generation 可能恢复。应监听实际view生命周期（而非依赖采样）。
2. 确认后先`self._fact=fact`再Gtk set_sensitive/remove_timer/destroy，未确认正常销毁；若任一GTK关闭故障，`read_fact`仍可读，而后续Cancel/FocusOut以fact非None忽略。应仅在真实 exact dialog退休后发布事实；故障/未知直接撤回。此为精确代码静审，不是实际GTK窗口或物理用户的实验失败。

### C 精确修订与定向独证

最终 [f6531bedc8f6304510d7642d01a837c4f0995c06](https://github.com/weiyu199173/KouWen/tree/f6531bedc8f6304510d7642d01a837c4f0995c06) / tree `c571a3e81792e783ff794f1b4c5905cc673c530f`，相应 code blob `3fd5b7967eb17add48c9a4f2d50136f2a0984352`、test blob `5b851acd6505e8355deb0e6323606219f255a6e5` 远端/实际云 checkout 三者一致。差异仅上述 lifecycle 门及新 pure test：
- 原 WebView 的 Gdk window identity 纳入 owner readback，原view独立 unmap/unrealize/destroy/hierarchy-changed 即撤回，不允许原生命周期变化后晚读取自动复活。已有 pet/monitor/navigation信号均保留。
- 真实型按钮确认的候选 fact 在同步 exact dialog.destroy 中未发布，只有匹配 exact widget 的 destroy signal 加字面 alive/mapped/realized=False、window=None、父槽仍 exact current 且未撤回才可发布。关闭中仅忽略自己正常focus-out/unmap；Cancel/response与原owner损失始终撤回。任何异常或未知关闭调用 close/withdraw，即使 GTK 自身清理异常，veto先置。未知整数0也不等许可。
- 原四项独立 4/4 在旧精确 blob（保留真实首轮证据，未重复）；新定向 `test_exact_known_intentional_dialog_retirement_only` 1/1 PASS，无设备/Gtk窗口/direct pointer delivery；C在最终树另验5/5。本轮两静审风险闭锁。真实GTK/WebKit显示可用性、实际物理用户与安全输入隔离、真实grant消费仍未知；没有实际用户机或新生产授权入口。

## A：原连续语音自主 proposal-only 与原气泡 / 详情，独立实证

最终 actual 受测冻结 [b2ceda22543ef6696d03ffb74370ab4df7512f8a](https://github.com/weiyu199173/KouWen/tree/b2ceda22543ef6696d03ffb74370ab4df7512f8a)，tree `ce825048eb6859065afaf2e8e59987bacc5beaec`。A曾主动发现中间22a61866的Host connector blob9f130547不等实际受测；该中间未用。本轮实际 Git archive精确b2，远端变化9路径与工作树及受测归档逐blob核：

| 路径 | Git blob |
| --- | --- |
| desktop/assistant/continuous_voice.py | 33730edec818e9b414e322347815b4fc8d6fc719 |
| desktop/assistant/dsh.py | bf3d8b288047735e3fb8485324d0d06b047dc2cb |
| desktop/assistant/natural_team_fixture.py | 60115f2111a24c1cca9214c2bbf2236bbb2e2cdb |
| desktop/host.py | 4606864a61d42991fa50393f08f41ec1fe756021 |
| desktop/pet/web/pet.js | d2990bf90eba73e1aec87f38736c1e90fa84d703 |
| desktop/pet/web/task-briefing.js | a356f9fa902556ee872fe6eadcb1b5aed98d039f |
| desktop/qa/test_native_voice_scope_request_host.py | 9cfd4e5ddee8de377cfdd11611903a8640352153 |
| packages/xk-agent/agent.ts | 904c62e0a6dd9bd274b7be0af8ec33d519e9a38c |
| packages/xk-agent/pet.ts | f8488a2ed27031fd82d49b00397f08a99f25c903 |

**独立 actual 1/1 PASS 6.350s**。复用 A 的真实原两 owned Receiver、exact scope-request cap、原连续 Host Session、锁 SDK。可信 ordered PCM source marks/wake agreement 是合成 fixture，不是人真实声源/本地ASR或声学真正唤醒。不触实体设备/实际外部服务。测试只使用本机虚构目标，复用已有公开锁依赖，不再装SDK/开用户电脑。
- 第一根同source的真实 SDK 自主选 observe、实际收件第二 Messages已进入 held 最后答复：actual status waiting，旧 task rev1/turn1，未有 dshScopeRequest、无 Attempt/Scope/平台。静默1.05s仍 awake，不能把工作中普通静默当结束。本机假收件已2，预留2；新语音onset立即旧 veto，旧的迟到source final拒，停旧声明和原 own组真实回收后才提供第二完整句，新收件仍为0，单 onset绝不授权/发送。
- 第二真实同根改口（same taskId, revision2/turn2, old original goal / new current goal），实际 SDK 自主 choose operate，两 Messages真实本机假收。原总预算报告 `boundTurns:2,reservedStreams:4,received:4`，各2，无错误/拒入收件。新 terminal只发布同task/rev/turn/need=operate/status=requested_not_authorized，原文字明示尚未授权、读屏或执行；放行旧模拟迟到末回执，旧请求、旧Stop拒，不覆盖新metadata。原voice-only private HTTP即使携同本机key与正确Origin也拒原preview/scope prepare 409；原平台None/modes空/AttemptNone、明确未有任何Scope。
- 第三完整句零新 wire，原真实第二回执仍在。当前Stop清提议，保同source/listening 但回待命、controlAuthorized=false、captureRevision不变；再次真实 fixture wake 与完整句仍不重开本批 wire。source starts1/closes1，原 own SDK group normal confirmed、actual Platform.open/open_screen均0调用，未加载 sounddevice，系统输入/屏/Mic/真实API均非该测试入口。
- 原实际三份 Host 快照直接由测试进程送入原 split DOM 脚本的 stdin，无持久化快照/私票。peak=3，未完成旧 observe 不出现请求卡；新 rev2 的固定卡明确“本机测试 · 请求核对电脑操作范围 / 尚未获准”，当前详情为exact对应文字/未获准、非verifiedResult；X只取消提示、相同Host再次观察不复活该卡，0 commands。旧真实SQLite史 rev1/turn1 非reply，原任务历史可点出旧记录、不会混入当前文字或虚构模型请求/完成；oldHistory=true，未伪造已持久化proposal schema。12纯变体（旧task/rev/turn、错误状态/need、额外grant/scope字段、错或缺source、错误recipient/未完整terminal/只正文）均不能产生 scope request 固定卡，0 commands。只是真原 script+合成 DOM，非真实浮球显示/物理手势。

独立文件均已逐blob读回公开：
- [test_native_voice_scope_request_host_independent.py](https://github.com/weiyu199173/KouWen/blob/94f6ff377e6d7902b5ae322290ab9b788bbaf962/desktop/qa/test_native_voice_scope_request_host_independent.py) blob `1f815202064f004cb27d227b2e93753702ad1989`。
- [replay_native_voice_scope_request_independent.cjs](https://github.com/weiyu199173/KouWen/blob/94f6ff377e6d7902b5ae322290ab9b788bbaf962/desktop/pet/tests/replay_native_voice_scope_request_independent.cjs) blob `47ffa06c73725b31bdf14d3504345fd12317ea04`。
- A另在实际b2证 direct→observe [1,2]、普通待命不发送、独立peer守卫、原旧路径回归；未混入B 1/1。

### 仅新 source 的明确投影矛盾补证

A静审指出追加3变体，B实际独立纯 Node 在旧b2/a356f9fa **0/3，三红 243.817ms**（直接文字 terminal + 矛盾Search metadata、额外Team tree、缺 actual events 均误回 `{need:null}` 而不是拒）。这是伪造合成 snapshot 的只读显示 gate，不是原真实Host实际产生的状态、更不产生授权。保留首轮负例；测试 [scope_request_source_contradictions.test.cjs](https://github.com/weiyu199173/KouWen/blob/94f6ff377e6d7902b5ae322290ab9b788bbaf962/desktop/pet/tests/scope_request_source_contradictions.test.cjs) blob `0d25b236f3e495c58c3e7f23ba38e24ff167a75d`。

A最窄修 [2c28444d726d9db8cfd20bde871cc92ae01402af](https://github.com/weiyu199173/KouWen/tree/2c28444d726d9db8cfd20bde871cc92ae01402af)，tree `5dfb5dcf8ce02144f34eacc69dc63a44a83bee62`，唯一生产改动 `desktop/pet/web/task-briefing.js` blob `bf92bba38a33a71ac084f90fe946cf6788d39730`。仅新scope fixture拒绝同一snapshot同时有dshNaturalTurn/dshTeamTurn、要求f.events（旧通道兼容无events不变）。实际最初写入本机测试文件因远端文本无最后换行导致 shell heredoc未闭合，**该次未运行测试**；一次纠正本地传输并核blob后，完全同一测试 **3/3 PASS 266.012ms**，每组含新源合法有限 direct/proposal 两形态正例，以及两形态矛盾拒/无新增record。A原旧50/50 UI 路径复过。原B实际1/1及真实Host三snapshot DOM是在b2；没有回放持久状态、模型重发或再次ASR。静审精确 b2 Host仅natural_dsh可输出dshNaturalTurn、仅Team可输出dshTeamTurn、actual本机dshTextTurn总有events，这条窄JS门不改变其已证actual形状；不声称修后整链另跑。

复跑需 exact candidate + public test files + 原已验锁SDK（只有B实际链需要锁包），全程仅 owned 127；第二条为无需SDK的纯Node定向：
```sh
python -B -m unittest desktop.qa.test_native_voice_scope_request_host_independent.IndependentOriginalVoiceScopeRequest.test_held_tool_voice_revision_and_unapproved_original_projection -v
node --test desktop/pet/tests/scope_request_source_contradictions.test.cjs
```

**验收仍限工程**：真语音/声学KWS/ASR、真实服务与真实本机操控、可用真实-native risk确认者与父许可消费、原输入/屏幕操作和独立真实读回本轮均不证明，真实首验3ffa范围保持。
