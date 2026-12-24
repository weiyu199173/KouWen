# 4.6 任务面板：本机已观察任务的分页（独立验收合同）

2026-12-24；锁 [73dea6b](https://github.com/weiyu199173/KouWen/tree/73dea6b593aab8a18d7ab9cdcfddd79c3cf5eeff)，**只读源审与待验证合同**，未改变任务状态、模型、设备、首轮真实候选或 main。现有历史原生实际合成SDK/SQLite/DOM证据保留，不重作。这里仅解决已有记录看不到较早页，不等于全能力任务调度中心或完整目标/对话长期记忆。

## 原真实缺口

- `desktop/assistant/task_history.py` b5debdd78：SQLite observed_dsh_turn 按实际foreground已观察 task_id/revision/turn、scope/epoch/固定状态/receiver/source写入，ordinal为内部全局PK，**返回的ordinal实际是scope/epoch local_no**。list_recent(limit≤20)按内部ordinal DESC取21，验证最多20条后只返hasMore；不允许指定更早边界，没有分页路由。原数据库不仅有20条，但只能查看最新一页。
- `desktop/host.py` 56856dba：原状态GET私有token、原Host，snapshot在锁外只读list_recent，再核exact assistant、project、清理serial、view_current(epoch)；_task_history_view为同key随机显示scope，非许可。清除任务历史专门命令旋转epoch、删对应项目历史、退休旧ticket和view；切项目A→B→A仍旋转Host serial，另档案inode或未知读取拒。原 `delegation._db(projection=True)` 是真实sqlite mode=ro/query_only、事务前后原profile/path/dev/inode检查。
- 原 `desktop/pet/web/task-briefing.js` bf92bba3 historyFact最多20，严格ordinal递减/唯一、taskId/revision/turn/source/receiver、固定状态与官方Team规范化；`pet.js` d2990bf9 仅展示“尚有更早本机记录未显示”，无按钮或cursor。点本机历史行只看该行；历史不进实时brief queue/授权/操作路径。原任务气泡最多3、固定手动X、当前/历史归属不可改。

## 最窄建议契约

在已存在本机任务列表里，人主动选“更早/最近”才读取一个更早页面。采用已合法出页末行的 **内部keyset 边界**（SQLite内部ordinal或严格一致的epoch local_no），不是SQL OFFSET随新增任务位移；opaque cursor由同Host签发且服务器只保有限绑定，不直接接收任意整数/项目/路径/epoch/limit/offset/SQL条件。每页≤20、hasMore且确有后续才显示更多。cursor及对应page/display scope仅本机只读索引，不暴露全局ordinal、文件位置、内部epoch或任务正文。

具体安全约束：
- 原Host/token/Host header/Origin等已有私有route门不减。专用读历史路径严格有限字段与类型，不走Host.command通常文字/执行/授权分支。若用POST携scope+cursor，它仅读当前准确页，不调用ask/stop/prepare/grant、不改任务/phase/detail/reply/设备、DB无insert/update/delete；既有全POST拒绝QA和local-only模式不能因新route绕开。没有用户显式“更多”动作，不自动后台扫全部历史。
- 捕获 exact Assistant/profile inode、project、Host清理/选择serial、数据库epoch、display scope/cursor/当前page generation；锁外原read-only事务，前后同profile fence，返回前锁内再核全部。A→B→A、外部Forget、已观察档案替换并恢复旧inode、新Host/重启、关闭/错误读取、旧或伪cursor拒。不得把同名称项目/相同id的旧结果重新解释成当前。若请求在途被撤，UI并行捕获的scope/请求代次须同时校验，拒迟到结果；不夸称能撤已发送HTTP字节。
- 确保sqlite页以相同scope/epoch筛选，返回local_no严格递减，实际对应出页边界，跨页不重复/跳跃到别项目。当有新增更近行，原旧页应以keyset保持不位移，或者明确受控失效要求重新看最新，不能静默OFFSET错页。坏行/非法source/重复身份的页失败，不跳过坏行去找更旧“漂亮”结果。每个row依照原text/team/voice-team source独立字段、真实receiver、same task/rev/turn、固定阶段与normalize_team；不能推断新的权限/当前可执行/外部完成。外部序号应满足JS安全整数。
- 选择一个明确本机历史展示页（最多20，或有明确有限当前+旧页；不能无限缓存或把历史变实时brief）。页切换/离开tasks/关闭pane/原scope变化/断连/无history/失败时撤相应选择或在途cursor/请求；普通snapshot刷新不能覆盖正在浏览且仍有效的旧页造成混页，也不能保留已清除的旧页。历史详情严格该页identity；按钮 `isTrusted`、一次明确授权内读取只读记录，不发generic command/Task/Stop/X。当前原任务入口、每次≤3及时回执/固定泡不改变。

## 独立最小真实SQLite + 原DOM测试矩阵（待A冻结接口）

1. **真实旧页可达**：专用虚构Assistant profile，通过实际 delegation.start/revise 与 task_history.begin/append 写25条已观察记录（不启SDK/真实模型；包括同根不同rev/turn、不同根文字和真实规范已构造的Team状态，明确是合成fixture）。最近20与显式下一页5合并核全25唯一、降序、正确来源/详情；第三老页无，伪token/重复旧cursor/多字段拒。校验DB行/epoch/active task/Host phase/receipt未被读改变、provider/输入/权限/其它command计数0。
2. **稳定页及真实清退**：最新页返回后加入一条较新的虚构记录，旧页keyset无shift/重复或按明确策略拒旧anchor。本次真实read期间分别触发A→B→A和同项目forget/新epoch（其它普通记录保留），旧结果无展示/回执，不重现旧epoch；另档案切换或已观测inode变化恢复同名，旧cursor仍拒。不得读取用户实际档案。
3. **编码/来源负例**：普通私有route坏Host/token/Origin/字段/types、伪造scope/cursor/项目/文件名/limit/offset等拒；旧strict、deepseek、voice Team各自合法row来源保全；异常/跨源/重复/伪终态在更早页拒整页。检查响应仅原固定字段与局部ID/事件/Team状态，不暴露prompt、output、语音、URL、凭据、文件/路径、内部epoch/全局ordinal。
4. **原DOM**：真实原JS harness的局部只读fetch替身，手动更多仅一次限定route，打开旧页及历史详情按真实归属；用户离开/回最近或scope改变/清空后迟到响应不可复活旧选项；没有隐式SDK/provider/通用命令、授权、Stop，X与固定3泡规则保持。真实当前同task/rev/turn与先前历史不混、不自动继续。若普通poll并发新增任务，由exact锚或显式失效处理；不拼接多页造成异常。

具体route、cursor形态与页替换策略以A冻结的实际实现为准，本合同只强调最小安全和可达性而不抢改Host/UI文件。当前云可能只读；若暂时不能创建本机虚构SQLite，留下具体环境失败、静审与已冻实现，不重复旧SDK测试或连接用户机。
