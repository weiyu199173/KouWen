# PREP — 原任务面板只读分页（2026-12-24）

基线 main `73dea6b593aab8a18d7ab9cdcfddd79c3cf5eeff`。用户要求任务面板可看历次任务完整列表及详情，气泡只是简报。原实际 `desktop/assistant/task_history.py` b5debdd78b6a0095dce3b9076ba72c1b10780d20 的 SQLite list_recent LIMIT21（最多20+hasMore），读条目输出 ordinal=exact project/epoch 的 local_no，不是全库主键；原 Host 仅投最近观察，原 JS `task-briefing.js` bf92bba38a33a71ac084f90fe946cf6788d39730 验≤20条，`pet.js` d2990bf90eba73e1aec87f38736c1e90fa84d703 仅提示“尚有更早本机记录未显示”，没有更多路由，真实缺口。现详情已含先前真实可核阶段/团队树/日期，不含原始语音、模型正文、真实外部效果或恢复执行；本片只浏览既有观察，不引入记忆重写、补录、恢复、自动调度、付费、SDK、设备或新的权限。原3ffa和真实用户设备不动。

## 拟最小合同

- 默认最近20条及实时原任务不变。原任务面板明确点击「更早记录」「返回最近」，每页≤20，用户能反复往更早读直至没有；不无限追加、不后台自动读旧页、不改原三槽固定/临时气泡或当前任务详情的生命周期。历史行直接复用现 exact scope/taskId/revision/turn/source 净化历史详情，绝非现任务或操作许可，不读其他项目、原始内容或新表。
- SQL 实际全库 PK ordinal 仅进程内 keyset：exact当前 scope/epoch、从已真实展示末条内部主键往小的 ordinal，LIMIT21，不 OFFSET，不接受浏览器提供整数/路径/project/epoch；anchor必须仍属于该scope/epoch。所有页复用原 normalize_team/source/strict stages/status，拒异常/非正安全local_no/不严格递减，不能跳过坏行。read-only delegation._db projection/profile inode前后核、epoch前后核；另一个 Host forget 旋转 epoch、A→B→A或档案替换、旧票不复活。旧表只读、无 schema write。
- 原 Host 显示 scope 绑定 exact assistant/project/epoch/clear serial；最多保存最新页下一页及上一显式页的两个一次性随机 opaque 游标，以及一个正在读取 identity；同一真实最新末条重复轮询保持同token，不在新geometry/selection/epoch下复用。开始消费确切cursor、并发不重复；原最新轮询仍运行，不自动用新行改写显式历史页。页读前后重核 exact view/owner/epoch/anchor，读失败不自动续办/重试，清本次显式详情并提示返回最近重新选。在用户未刷新前任何旧scope/游标均在本机实际 epoch/owner 事务拦截。
- 专用同源/已认证私有 POST `/api/task-history` 精确 `{kind:'dsh_history_page',scope,cursor}`，只读分派，不落通用 command/action/Stop/device/model 门；local-only 识别独立QA不得绕过该能力禁用、尚无连续owner的假专属模式不得通过。成功仅净化 `{ok:true,history:{schema:1,scope,records,hasMore,cursor?}}`，无全库主键/epoch/路径/用户正文/设备或真实服务。原最新状态历史投影若尚有更早可见 cursor；旧的 hasMore 布尔无cursor 不伪造按钮。
- 同原 Bridge 只显式可信点击一次发 read，超时/不匹配/错误均不自动请求；回执另 fresh 同token /api/state 核该显示scope，UI 还需当前打开任务 pane、同 scope 与本次本机读取对象、严格旧页边界。切项目/档案/忘记/失联/关闭任务面板/离开/晚回执均清选中的历史页与详情，旧结果不能替代当前。读取不触 model/派发/重发/恢复，也不是任务确认；页按钮和详情不改气泡 X 或 Stop。
- 保留旧历史/真假 Team 归一、文字默认、延迟观察、排版与原任务状态；新增纯原SQLite多页、原Host及私有HTTP明确scope/one-shot、原JS模拟DOM的验收，不需求 SDK 锁包、真实GUI、麦和API。若唯一恢复失联则保全精确已做代码及未验范围。

设计冻结，后续填写实际候选/回归/独立证据。
