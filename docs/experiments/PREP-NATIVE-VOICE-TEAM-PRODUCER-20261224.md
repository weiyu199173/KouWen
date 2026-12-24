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

本轮所有检查均只合成数据，无真实模型/设备；云此前两次重置丢失临时worktree的事实已记录在恢复档。上述代码和反例先远端保全，再一次锁依赖定向复验；没有新的产品/阶段签核。
