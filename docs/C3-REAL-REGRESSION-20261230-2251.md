# 22:51 一次授权候选真人回归未通过（2026-12-30）
用户明确报告没有实际操作。本轮是旧的一次授权候选 7fb9835，远端源码 5e5ee7888d9a0f29a6249784ec74ec7cc1fb4793，保存检查点 b92bb4c，不是尚开发的意图解耦候选。真实应用正常退出；匿名汇总证据如下，不使用或保存用户原始语音、任务正文、截图或密钥。

| 环节 | 实际证据 |
|---|---|
| 启动及开麦 | scopeAccepted=1，typedGateReady=1，enableAccepted=1，muteAccepted=1；ownerReleaseClean=1，录音失败计数为空 |
| ASR | 9 次真实 HTTP 200，6 次有效转写，3 次返回空文字；有效 ASR P50 1.50s/P95 2.05s，endpoint P50 768ms |
| 云端首决策 | 6/6 admitted,reserved,requestWritten,submitted；6/6 真实首决策 HTTP 流完成并 strictVerified；3 A、3 C；无授权拒绝、无 unavailable |
| C 交接 | 3 个模型 C terminal 只有 1 claimedC/scheduledC；1 nonterminal、1 unknown、replyWaitRetired=1 |
| 原生计算机操作 | 3 click inputIntent、3 ackTrue、3 c3SettledObservation（真实机械回执及后续当前画面）、0 independentEffect（C3 不逐动作做语义 verifier，此计数为零本身正常）、0 taskVerified；1 taskUnknown。不能以点击回执或新画面证明用户目标完成 |
| 旧目标 | c3ReservePriorObservationTerminal=4（仅诊断计数，不是门禁）；c3PhysicalPriorMismatch=1（两种实际旧物理状态不匹配拒绝之一） |
| 明显迟滞 | Host queue P50 6ms / P95 26063ms；A 从接纳到发布 P50 21.42s，P95 28.02s；模型首 token P50 1.13s，P95 1.70s。显著迟滞来源不是单纯模型 POST 延迟 |
| 画面 | 3 prePostFrameMiss 均 renewed；不能根据本项把 C 失败归因于用户画面授权 |
| A 反馈 | 3 hostA / 3 projectedA，1 paintedA；用户体验不等同所有模型答复已可见 |

源码分析：
- HostFirstIngress._advance_locked 只有一个 _active_turn。_drive 在收到严格 C model terminal 后仍 await _complete_multi，发出 accept 后等待原生 claim/结算；_next 使用整体约 60s deadline。原生 FirstOwnerIPC._accept_multi 的多条不成功路径返回 None 并退役 entry 而没有明确发送终态。旧 claim 等待可能拖住后续所有模型请求。聚合日志未显示每条确切的 None 分支，不能声称已证明具体分支。
- DirectCScheduler 中 c3PhysicalPriorMismatch 有两条：模型 new 但实际旧目标 unknown/非可替代状态；模型 continue/revise 但旧 exact 原生目标已停止/结束而 Host 仍提供 t1。现有聚合无法区分。c3ReservePriorObservationTerminal 的四次表明 Host 提供的旧目标与原生终态有不一致现象。不能以此删掉实际物理释放校验。
- 需要保存模型结果、解耦旧 native claim 与新模型接纳队列、明确无分配退役或未知分配证据；同一逻辑目标需重新观察规划，而非重放旧动作或把 taskUnknown 说成完成；新增两种 mismatch 分类与时延（model terminal→accept→claim）用于精准复验。
- 现有意图与画面解耦不是这次故障的完整修复。后续真实验收必须包含有画面持续任务、不阻塞新指令、旧目标未知后的独立新目标，以及无画面/恢复；不能用 465/465 软件报告代替真人效果。

23:04 用户再次明确：实际业务效果、整体目标完成由云端大模型决定，程序仅确认真实输入/释放、真实画面及对应任务身份。当前 C3 已无逐动作语义验证，三次 c3SettledObservation 表明此前三次操作取得真实回执和新帧。images 相同只要实际重新捕获即有效；旧计数 independentEffect=0 不能推断实际操作未产生效果。整个目标未得到完成反馈，这与用户实际反馈一致。当前 goal_check 仍由同一模型额外进行整体验证，不是本地语义规则；后续应评估是否直接采用首脑根据当前真实画面输出明确完成，以减少重复模型调用。
