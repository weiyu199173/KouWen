# 原连续语音 Team：独立来源历史与原气泡投影（2026-12-24）

基线 main `58d2ca0b5753a421c2e1b70544e9469374a6d65e`，独立分支 `prep/native-voice-team-history-ui-20261224`。只接前一片同一原 Host / 原官方 SDK 私有 fake-only source，不新增真实入口或业务脚本。真实用户仍保留原 3ffa659 一根文字/可选 Search 首验，不改变真实权限、费用告知或测试范围。

## 明确来源与同一个原界面

- 原 SQLite observation 账本新增独立 `team_source` nullable 列；无列的既有档案只读仍能核验，不在查询迁移。已有 strict local/real 行 NULL（其 receiver 原规则不变），仅可信当前 voice-origin delegation + `kind=team,receiver=local_fixture` + 显式 `dsh_voice_team_fixture` 能创建新型 ticket。写事务迁移，ticket 还核该列；绝不从未经核验的 tree JSON 推导预期来源。旧档案、项目、epoch、身份、修订/turn、事件不可改写及原清除行为不变。新记录独立字段 `teamSource`，旧记录不新增字段。正常重启是只读历史，不能成为送模型或操作权。
- 原 `task-briefing.js` 仅在 native text-only、local fixture、明确 `dshTeamMode=true,dshNaturalTeamFixture=true` 后接受新 live tree；历史只从独立 `teamSource` 严格决定来源，不能靠 tree 自称。0 子/0任务阶段以原普通本机文字答复显示，无虚构审阅/团队条目。1 子/1任务必须有完整官方子生命周期、实际 task 领取→完成与正确 owner/revision，实际父汇总后不得再夹相关活动。源错配、假静态完成、不同 turn 或旧修订复用不得进入新任务。旧 strict 2/2 与真实 Team 校验不放宽。
- 仍是原三泡共享轨道、原任务面板、原同任务/修订/轮的历史详情与本机真正子任务详情；X 仅通知无命令。原宠当前纯文字 detail 仅在同源同轮证据下成立，新直接答复不显示空团队树；本机 fixture 不标为真实 DeepSeek 或电脑操作。状态提示保持语音泡只有用户语句，不将诊断聚合计数挤入。
- 本轮实际独审发现既有显示几何死锁：两旧固定+当前子任务固定占3，手动X底部旧任务后留两个 fixed Y=-58/-116，实际低位0可放固定但原队首临时需要 origin 174 + 完整行程174 > max290，等待54s仍卡后续同轮真实根固定，第二次X旧根仍不解（只剩高位新子任务 fixed）。**这是原UI合成DOM真红，不是官方SDK没返回，也不是应让旧固定自动关闭。**
- 窄修：原 manual projector 只在最早真实固定事件前有同一 exact task/revision/turn group 的待显临时，提供 `blockedFixed`；原 renderer **仅**证明现有固定区域导致完整轨道几何不可能（不是普通暂时前车碰撞），且该真实固定事件有安全低位停车槽时，调用 display-only `admitBlockedFixed`。原3上限、真实经过才出现、普通可动场顺序、固定节点位置/身份/无限时效、完整行程/速率不改。未显示的前序临时保持原队列及完整未消费寿命，日后可安全入轨显示「先前阶段/曾观察」，不替换相同轮最新终态或假称仍执行。不给固定后补造状态，不自动 X，不发任何任务命令。

## 精确恢复和实际证据

代码/测试定稿 `d4d39446e5527b76325ccaf7d02ceacec7ef346d` tree `9b391bba2bd2740782d647bd694db6abdc9b4706`。逐文件远端保全，期间云重建后仅一次恢复 exact public tree/SDK lock（SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，667 packages，一次安装）；未使用用户机。

- 原 history `b5debdd78b6a0095dce3b9076ba72c1b10780d20`、Host `f2492b2f706f311f9aec58ba4aae9ed67ffec6ea`。
- 最终 projector `f9ea2d2647aedf18b6e79bc816f8054e729d228d`、pet `6452f4be6c0969794d266a2f92e18783ee0dfdba`、新增纯显示专项测试 `4079a67c3e099d3fdb78c37726c0b9f2ba6db0f9`。
- Actual Host test `dda44a566c1f45bce5082877268c8370322a6c32`，实际快照原 DOM replay `d7984977cfcbbb386c91c505a58a70964693f7bb`。
- 首完整接线 `a60d55ddd25f2a3b07ee4f835d9cc945924fa4df` tree `778b6f62471729ba831e6ff575047213b6acb55c`：旧 Python history 8/8，原 Node 两套 63/63，真实锁 SDK Host/私管/独立持有child改口与Stop 7/7 (9.459s，含独立文件导入的3个既有 gateway case)，实际直答1 POST/同根1子1任务7 POST。实际 Host 产生两修订历史，先前 strict local观察记录逐项不变；退出重开3历史，无活任务。将这两个**实际 Host/SQLite 快照**直接交原 pet.js/briefing.js 合成DOM fixture；三卡峰值、旧固定不逐、点旧历史不漏现新正文、现新子任务的 owner/revision 详情、X 后仍3历史且0命令。实际回执 `{"actualSnapshotReplay":true,"visiblePeak":3,"historyRows":3,"domCommands":0}`。首代码不代表已过全部；独立更强双固定场真红如上保留。
- 几何微修后精确 d4d3944：原63+新显示合同合计 **64/64**，新合同验证普通不绕越、exact key、hold、前序完整 TTL、晚显先前阶段、当前结果不回退；真实 SDK 同一 direct→Team 1/1 定向复测 (3.028s)，实际仍 [1,7] / 20预留，实际快照 DOM 同上，未重跑无关大矩阵。

独立复审测试原冻结 `b5ea50730fd5f05e8399973f9d65197399d18dd6`，初轮 Python 4/4（旧无列只读、迁移后 mixed rows、伪票/伪来源、真实 voice origin 限定；旧 strict 2/2 与 real-source-shaped 历史均为合成装载，不代表真实服务）与 Node 6/7；真红之几何分析已列上。最终同精确 `d4d39446` 的原11项未改断言 **11/11**（SQLite 4/4 22ms、Node 7/7 187ms），另加强真红场 **1/1**：X前旧task Y0、旧root -58、新task -116，queue3/0commands；一次X旧task后旧root/newtask同实际DOM节点同Y不动，新root固定递补Y0，3fixed、queue2前序保留、0commands；详情绑定/X均通过。最终独立证据 `ec5e975356009fea3ca3d4d71e307e2ced3e2b41`，增强测试 `7e5ca0cd1959fbb9cbd5e953117493ddc2df1442`，原实际测试 blob `b4831369ae2affb5d8237fdff9dd8a41609b8975`。

至此仍只是真实官方 SDK 本机合成回应 + 原 Host/SQLite + 原 JS **合成DOM** 的受控连接。声源、wake 判词、模型回应均替身；真实真人麦克风/实际 ASR/KWS 推理、真实 provider/费用、物理屏幕与输入、原生真实桌面互动、正式任务树授权及旗舰验收均未发生；不签 4.3 或 2.7、CORE R7。
