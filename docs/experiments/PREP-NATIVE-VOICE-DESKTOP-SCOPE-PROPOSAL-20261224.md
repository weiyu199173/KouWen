# 原持续语音自主提出看屏/操作范围（独立 metadata-only fixture，2026-12-24）

## 范围与恢复基线

基线 `d595067a41924051521291a7b3aec115b9e002f9`，独立分支 `prep/voice-desktop-scope-proposal-20261224`。不改变 `3ffa659` 真人首验冻结树/真实文字+可选 Search 准入，不新增 CLI，不配置真 Key、真 API、真麦、真屏或输入。上一片 `PREP-DSH-DESKTOP-SCOPE-PROPOSAL-20261224.md` 真实锁 SDK 已证可选官方 request tool、准确 durable 证据、原 typed Host metadata；本片只复用该实际工具和原持续 Host，不另建 agent/typed 模拟入口，不改父许可设计。

原冲突：持续自然语音原 Host 明确 native text-only、禁 PetPreview；上一 typed-only proposal profile 明确与 native text-only 不兼容且拒语音。独立可信进程内 capability `NaturalScopeRequestFixtureAccess((owned127A,owned127B), deadline=...)` 复用原两轮 owned socket/ref/port/listen、exact root/rev/turn/private request id/信号/currentness、预留不可返额机制；与 Team 的确切类型分离。不创建 Team 子任务，不提供 Search。每轮预留2（实际 SDK 固定 512/off，最多一次真实 request_desktop_scope 工具、至多两模型流），同根两完整语段总4，无第3轮或继任root。实际收到的本机 POST 独立计数，非真钱费用保证。原 request fixture typed 构造/NativeTextOnly 互斥仍保持；语音模式仅原显式 owned `DshGateway('offline-fixture', native_text_only=True, natural_scope_request_access=access)` + 原 `Host(...dsh_text_only=True)` + 原 `ContinuousFixtureSession(...natural_scope_request=True, mode='chat',evidence='ordered_pcm',decide=None,kws_ready=True,...)`。不从 browser/model 配置这些能力，未邀请声源/typed fallback拒。原本机 wake/Stop/撤回/同根改口，不将 ordered_pcm 解释为跨模态ADC时钟或电脑操控权。

原 private `_exchange` exact task/rev/request id 和全组退出确认；只在该新独立假模式传 exact public turn 给 access。SDK 原 `scopeRequestFixture` 仍单次封闭执行、原 tool proof/known root/actual final terminal 完全不改；仅新增独立 fake progress 开关以使用原真实 textProgressObserver，仍不允许实际 native text-only + scope-request SDK配置混开。每轮完整自然语句原样进入原 SDK，改口使用原目标（不再执行）+当前完整目标，不做词法分类、不要求调用工具。旧 worker 退出不确证不新发，旧绑定/复用/第三轮拒，撤销 access 及 currentness 均可 veto；不能撤回已经送达的数据。

Host 原文本 brief 与持久 text observation 仍由真实阶段/终态；新明确 `dshNaturalScopeRequestFixture:true` 同本机现 turn，`dshScopeRequest={taskId,revision,turn,need,status:'requested_not_authorized'}` 仅在实际 SDK tool+完整答复+原组退出的 exact scope 时，以独立 `dshTextTurn` 核验，不从模型正文推断。原 `PetPreview.enabled=False`，_platform=None、无ScopeAccess/Attempt/prepare/start，本轮连 metadata awaiting_permissions 也不会自动建立；HTTP仅原mic/attention/Stop，旧scope私页及普通typed均拒。原独立项目owner不可被当前语音首轮替换；Stop只针对该委托并回同源待命，但**本独立单根两轮批**Stop后再出题不会获得模型轮次，关闭本次语音则撤此来源，非产品正式多任务或操控许可。

UI 同原 task-briefing/pet 共享轨、原真实 reply milestone：只有新source、独立同 task/rev/turn 的已验证请求替换固定终态标题为“本机测试 · 请求核对看屏/电脑操作范围”，正文“尚未获准；未读屏、未执行”。零工具直答仍普通文字，模型文字自述不改变授权；没有新事件、假进度或真实执行高亮，既有固定卡/三泡/X行为不改。旧固定卡仅先前观察/相应历史文字记录，不显示继任正文/授权。持久行仍原 text 状态；新 need 是当前/本窗 read-only observation，不作为可恢复持久授权。

## 实际证据

锁 SDK 0.3.0-rc.4；package-lock SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，复用已核云 Node/锁依赖，无再次下载安装。新测试 `desktop/qa/test_native_voice_scope_request_host.py` blob `9cfd4e5ddee8de377cfdd11611903a8640352153`，实际2/2 (5.311s)：
- 伪弱 wake/未邀请文字/裸词待命无模型 POST。完整自然语句首轮 direct 实际1次本机POST、模型自述 tool 不成为 metadata；same root rev2/turn2 完整改口后的 observe 实际2次本机 POST、真实官方 tool及ACK及本机终态。原私管同 root/rev/turn/request，原文及改口 JSON准确，`dshScopeRequest`只在同一 `dshTextTurn.status=reply`，始终无Preview/Scope/Attempt/platform/本机执行或有效电脑回执。两轮实际3预留4，第三完整语句拒且保当前真终态；旧Stop拒，exact Stop撤销本委托而同一声源仍待命，Stop后再唤醒完整目标不新增 POST；source open/close 各1（合成 fixture 生命周期；非真麦、非真ASR/KWS），错误/越权收件0。原SQLite两条text reply；未存need为许可。
- 同一真实 SQLite profile 另一独立 in-process owner 创建虚构委托后，语音首轮 CAS拒，0 wire，退出不碰独立 owner。
- 原SDK desktop request 5/5，严格 `tsc --noEmit` exit0；原 typed Host2/2，原 voice Team Host2/2（真实SDK [1,7]；原实际SQLite+合成DOM peak3 / domCommands0），原独立 owned Team pure合同8/8，三类12/12（14.148s）；原 continuous合同10项9过1既有ASR资源条件skip（24.425s）；原 JS task-briefing/DSH scope/voice Team history 与共享轨50/50。

受测远端初 frozen `b2ceda22543ef6696d03ffb74370ab4df7512f8a` tree `ce825048eb6859065afaf2e8e59987bacc5beaec`，经实际 Git fetch 读回。中间连接器大Host文件上传 blob9f1305 与本机受测字节不同，立即暂停独审/合并，按450行分段恢复完整173421字符3181行后远端读回 `4606864a61d42991fa50393f08f41ec1fe756021` 完全一致；错误中间checkpoint不作验收依据，实际本地运行始终为完整文件。另8 blob逐一核实。

参考命令（云独立锁资源，只需受控 localhost）：
```sh
python3 -B -m unittest desktop.qa.test_native_voice_scope_request_host -v
python3 -B -m unittest desktop.qa.test_dsh_desktop_scope_request desktop.qa.test_native_voice_team_host desktop.assistant.test_natural_team_access_independent -q
python3 -B -m unittest desktop.assistant.test_continuous_voice -q
node --test desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_dsh_scope_brief.cjs desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs
(cd packages/xk-agent && ./node_modules/.bin/tsc --noEmit && node --test desktop-scope-request.test.mjs)
```

## 额外独立复核与窄修

B 在 b2 精确完整代码树独立实际1/1 (6.350s)：先真正 observe tool 至第二模型流保留/未完成，再真实可信合成源 onset先暂停、同一root完整改口 rev2/turn2 operate；两 owned 127 接收器实际[2,2] POST 共4，旧组实际退役，旧rev Stop/迟到旧回执拒；第三完整句/Stop后再唤醒均0新wire，同一合成source。真实Host原private HTTP scope/preview请求409，无Scope/平台/读屏/系统输入，原始真实3次Host快照临时经stdin进入原 shipped pet.js/task-briefing.js的**合成 DOM**，peak3、X 0 HTTP 命令、十二种伪metadata拒、旧固定与旧历史详情未串接当前结果。没有持久化这些快照正文。独立测试 `94f6ff377e6d7902b5ae322290ab9b788bbaf962`（actual Python1f815202、DOM replay47ffa06c、额外Node0d25b236）。

最后又真实复现三种伪UI状态：在独立scope-request源上拼Search marker（竟显示“已取得公开来源”）、拼Team tree或删除实际events（误收普通文字终态）。B修前0/3；仅新source投影排除矛盾 `dshNaturalTurn`/ `dshTeamTurn`、且必须有实际 `textFact.events`（不改变原普通/native Search/Team旧兼容）。最终**仅JS**修复 `2c28444d726d9db8cfd20bde871cc92ae01402af` tree `5dfb5dcf8ce02144f34eacc69dc63a44a83bee62`（实际 fetch），projector blob `bf92bba38a33a71ac084f90fe946cf6788d39730`：原JS50/50再过，B同原3项及其有效 direct/proposal 正例3/3 (266.012ms)；主机直接复现再验3拒+2有效通过。Host/SDK/test字节完全不变；真实SDK及原DOM 3实际snapshot回放仍是 b2 受测证据，最后仅以纯合成exactshape验证更窄条件，未重复实际SDK、未把最终修后的DOM称新实时测试。

最终代码/测试blob：
- `desktop/assistant/natural_team_fixture.py` 60115f2111a24c1cca9214c2bbf2236bbb2e2cdb；`dsh.py` bf3d8b288047735e3fb8485324d0d06b047dc2cb；`continuous_voice.py` 33730edec818e9b414e322347815b4fc8d6fc719；
- `desktop/host.py` 4606864a61d42991fa50393f08f41ec1fe756021；
- `packages/xk-agent/agent.ts` 904c62e0a6dd9bd274b7be0af8ec33d519e9a38c；`pet.ts` f8488a2ed27031fd82d49b00397f08a99f25c903；
- `desktop/pet/web/task-briefing.js` bf92bba38a33a71ac084f90fe946cf6788d39730；`pet.js` d2990bf90eba73e1aec87f38736c1e90fa84d703；
- `desktop/qa/test_native_voice_scope_request_host.py` 9cfd4e5ddee8de377cfdd11611903a8640352153。

边界：这一窄片完成了**原持续语音源的完整自然目标经原主DSH实际SDK可选请求工具，原同任务当前固定气泡及详情只读表达尚未获准**的合成测试。不是实际真人声音/真实唤醒/模型选择能力实测，不是新原生桌面实机操作或父许可、真正ScopeAccess、目标读屏、真实视觉判断、输入、独立读回核验；所有真实 provider/真实设备请求为0。未开启原私页用于操控，不把 request metadata 变为允许 Scope。真实首验仍冻结独立 `3ffa659`；正式 CORE/TASKS 颜色/验收不改变。下一路必须由实际用户父授权与特定真实目标证据独立接原范围事务，当前 proposal 不授权任何设备或将旧scope复活。

独立最终档：`9c67096aaff52e8cfdb5ac756195edf973d35ac4`，`docs/experiments/PREP-NATIVE-VOICE-REQUEST-RISK-UI-INDEPENDENT-20261224.md` blob `453fdfe572dae06e5394e668e5f68fcf924fba39`。该独立档亦包含C另一条生命周期/风险UI独证；不能将其混认本片已经真实取得父许可。
