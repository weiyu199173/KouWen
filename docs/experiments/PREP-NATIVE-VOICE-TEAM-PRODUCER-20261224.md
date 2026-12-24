# 可选自然语音 DSH Team 的最小官方 producer + admission（独立准备）

从 main 6847e470 的恢复档重新提取三文件，不恢复未冻结的13文件Host/UI WIP。本分支只准备官方SDK层，**当前未连接原Host/语音/UI，更不改变已准备的3ffa真人首验**。明确 source `dsh_voice_team_fixture` 只允许本机假key、严格loopback fictional，同一SDK运行可直接答（实际0子0任务、从头到尾无虚构 root_review），或实际一个child/一个由该child领取完成的账本任务。单轮最多10个实际SDK stream预留、1 child/1 spawn/1 task/32内部工具调用；未来两个独立授权revision的20总额、原source与Host/任务图/Stop接线尚待另片。旧严格2/2/real Team源不放宽。

## 可恢复远端检查点与未验范围

- d675a364：fake-only admission
- 52cbd3a4：原 prepareTeamSession + runTeamRoot 的 fake-only 配置
- 24df2e14：小型 producer 与显式 expectedSource Node mapper
- 958c0b5b：仅公开锁SDK本机回环重现脚本，未执行
- 检查脚本只用真实锁SDK和自有127模型SSE替身，目标不作业务分类，根实际随合成模型选0子直答或真实1子Team；这不是实际语音识别或真实模型选择。

独立B纯Node取精确24df2三个源blob：旧12+独立10首轮21/22（一个测试helper错误要求无step非法正文必须被accept），修测试断言、不削终态负例后22/22。**这仍不等于冻结通过：附加5条负例在24df2实际错误 finish=true，现按失败证据保留：**

1. 0子已形成直接正文后，同根新的 `assistant/message interrupted:true`，随后completed；
2. 1/1父级review后，同类新 interrupted 根消息；
3. 已识别root `turn/end error` 后新的 completed 覆盖；
4. 已settled的child尚未父review，实际新step/start被丢弃；
5. 根完整正文并实际completed turn/end后又出现新的同根public text和completed。

待修的严格约束：仅新source，已归属根的非completed turn/end / interrupted 必须永久incomplete；实际直接/审阅最终正文之后发现真正同根完成回执，锁定final terminal，不能随后接新相关model step/assistant/terminal/子或任务活动；已settled/failed的子新step/start永久不完整。旧seq重复、不属于本根/无关SDK事件仍只忽略。真实Team在child还未结束/根还未形成最终正文前可能有暂态completed，这是SDK等待子唤起的局部终态，不得当作整树结束或禁掉之后正常活动；最终必须真实公开正文、实际整树wait和其后正确完成。不能为了测试而放宽旧source、伪造无子团队review、或让模型自述当子任务完成证据。

另独审实际复用旧 admission 的缺id/runId settleChild 反例：24df2 新source 可错误得到 childStarts=0 / childSettled=1 且未关闭；本片仅对新source要求非空id/runId和已真实登记child，旧source同类历史缺口记录而不扩大本轮改动。

本轮所有检查均只合成数据，无真实模型/设备；云此前两次重置丢失临时worktree的事实已记录在恢复档。上述代码和反例已经先远端保全，再完成一次锁依赖定向复验，结果如下；没有新的产品/阶段签核。

## 最终精确生产源检查点与实际测试（只producer/admission）

代码冻结 **ed89c77d6403e4fd948d6ecd2e364a30994c8e70 / tree 6a67e7104d4d0314ec801fb4908f5625ea882787**。所有生产差异仍仅三份原锁 SDK 接缝文件：
- team-projection.mjs blob `32c0072e666b9068dccdbec09ac5b764a0969bb3`
- team-admission.mjs blob `cb4b54b0b79fb5c4fa48be70ac0fa030a5f386bc`
- team-session.mjs blob `d5afac86c051377717dff46df283a647cbda1680`

d1636a61 新source锁已真实完成的终态；非completed/interrupted root永久否决、settled/failed child真正新step否决；f33f0724 新source缺注册child或非空runId拒结算；ed89c77 再将实际官方admission childStarts/Settled/spawnAttempts/taskCreates与观察树精确核对、deniedTools需0。旧source要求不修改。独审用精确上述三个blob，独立测试冻结 `edaee30a992e4666d7798b094cfb14b83eb72f0f` 的16新组及旧12：**28/28，0跳过**，上面五条生产者错误及缺child标识边界共六个实际负例均转绿。原先错误的测试helper和六条红结果保留在[独立测试档 f72a5692](https://github.com/weiyu199173/KouWen/blob/f72a5692f42a94b79c6f8cf3b8d31762e7c58878/docs/experiments/PREP-NATIVE-VOICE-TEAM-INDEPENDENT-CONTRACT-20261224.md)，测试blob ac55cfe10d77c5759062bfa7605f6c6420c4ac77，不覆盖为首次全绿。

此次从公开精确分支恢复独立云checkout，只安装一次原 `npm ci --ignore-scripts --no-audit --no-fund` 667锁包；Node24.24.0，lock SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab` 未变。实际运行 `node --test packages/xk-agent/experiments/native-team/voice-producer.test.mjs` 两个真实官方锁SDK + 自有127合成模型SSE fixture，**2/2（1.606s）**：
- 自然解释完整目标，模型替身在同一个Team-capable SDK profile选择直接答复：**1次实际本机 POST，0子、0任务**，实际root receipt -> step -> complete，未伪造 root_review；真实 SDK 公共文字、实际 root turn/end 与整树 wait、admission 计数全部核对。
- 另一完整自然规划目标，模型替身选择官方 Team 工具：**7次实际本机 POST，1真实官方子会话，1真实账本任务**。真实任务 pending rev1 -> claim/in_progress rev2 -> completed rev3，真实子owner一致，实际child settle先于父review，实际最终父公开文字/turn/end/整树wait；原官方admission计数=实际收件，未出现denied stream；source-specific Node mapper实时及最终均通过，不能用旧2/2 fixture source伪认。

这是锁SDK工具执行及实际事件/核验工程证据，不是真模型自主理解、真人语音、原Host/原浮球UI/历史集成、同根修改两轮累计20流/Stop实际联动的验收；仅组件fake source允许，未调用真实模型或麦/屏/输入。父级下一工作必须消费此精确冻结模块而非重造Team；先另小步冻结同一原Host的私管/连续源/预算，原真实单根3ffa仍不改。
