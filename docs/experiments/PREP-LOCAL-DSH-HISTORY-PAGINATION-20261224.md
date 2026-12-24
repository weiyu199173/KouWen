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


## 实现与精确实际软件证据

独立最终受测源码 `a3b8d303a4cc5c6d664a80c9c85d93bbc11e50c7`，tree `0ba9079ecd0c7ab66467cfeb00bad117d59c1f04`，逐字同本机受测 commit `22a5bf8e66f0df28260c2b486c170523fd477062`。原基线后四提交（设计、两源码、最终UI/测试），仅以下九源码/测试及本档，未合 main。额度/云中断前实际测试已完成且 branch ref 非强制更新；恢复后以原 GitHub create_tree 精确 hash 和逐 blob 回读确认，不重新冒充新运行。第一次构造远端树漏了 task-briefing.js 未换行的最后一行，精确 tree 校验拒绝、没有创建错误提交或更新 ref；只修传输尾行并得到完全相同树，保留可核源。 

| 原路径 | 精确受测/远端 blob |
|---|---|
| desktop/assistant/task_history.py | f4a638a7e26979a2371e7677980c9d485ae50c2f |
| desktop/assistant/test_task_history_pagination.py | 52c087161097f4c07020de6b115750711cff8cb8 |
| desktop/host.py | be0ca4addef07a4dd950073b121875bc198e711f |
| desktop/pet/tests/test_pet_split.cjs | a6dabe9b5e19fb1a78661be974bc68d60e319e53 |
| desktop/pet/web/bridge.js | ee92fcbb822ca6248400323dce8e3fea494e0772 |
| desktop/pet/web/index.html | 20c37c0c7b1bda9a8637d49ab21970f0208ec3cf |
| desktop/pet/web/pet-interaction.css | 29b6ea4b100518de37bc7455f37ef5044adf677b |
| desktop/pet/web/pet.js | f8f92f3e83fea80302cccbc5d903874ba706726b |
| desktop/pet/web/task-briefing.js | f0f2109e5873181e32ac816062bafd220cd8df5c |

恢复后主控最新 main `2f4baabbd208fc2d24087895d437e28a41b1ab8e`（真实 3ffa 首验仅到确认窗、未同意，零模型/设备；不重新启动）；从73dea到它六提交、六路径与本候选九源码/测试零交集。不能用本档覆写 main 其他记录，主控仍需审核实际合并树。源码保存及实际回归无新SDK或软件包安装、不碰真实档案/用户机/语音/屏幕/输入/API。

### 实现边界

- 原观察表不迁移、不增加字段/新表或任何原始内容。原每页最多20条与如实 hasMore，内部读取真实 ordinal 作严格 keyset，页内 local_no 安全整数且递减；第二及以后页由前一页 **实际内部锚** 改变，精确 SQL scope+epoch，读前锚真实存在且归属、读后在同 profile/current epoch 重核；异常行整页拒绝，不跳过。新增历史是**既有 DSH 观察账本全部可保存部分逐页可读**，不是已丢弃或未记录的完整历史，不包含完整对话/模型原文、旧外部效果或恢复执行。历史已“观察到进行中”仍未知；不恢复工作。
- 实际原 Host 只保存最新链、上一显式页后续两个 opaque 一次游标及一个 pending；原最新轮询不自动翻页。相同 view/锚反复 poll token 稳定，消耗后不能复用旧 token；并发拒。新行在头部只改变最新展示，上一显式页的锚和 continuation 不移位。页读前后均校验 exact 原 assistant/project/epoch/clear_serial/view identity，旧期失效不复活。B 静审指出早期后端54e1f91570b19247a362e224df56ae8ec27788e6在独立页失败后仅消耗本 cursor、另一未用 latest 可能仍存，最终 Host 限定仅同一真实失败 view 立即整组退役（从不退继任）。

- 私有 POST 只读 route 需要现会话 key、同本机 Origin/Host、确切数据字段、合理完整 JSON；拒整数/任意 SQL project/limit/offset/path、旧key与普通 command。现独立风险QA原“拒全部POST”类仍拒，包括此新增路；local-only识别的 explicit route 也拒，不绕过普通command权限。没有实际 model/provider/agent 入口，不给出设备或操作权限、Attempt、Stop、执行许可。Host 未观察到一页时不会虚构 continuation。同scope未消费的另一槽在离开本窗后仍可能有限存在 Host（客户端无权转发其他Project/epoch，退出窗不是新的 server 配置事件）；UI 清掉离开页/read identity，重新浏览只显示当前最新页且必须显式点击，如新最新链继续服务器会替换另一槽。这不是授权令牌，不应当作新操作准入。
- 原 bridge 真受信点击发一次局部只读 POST，再同会话新 GET /api/state scope proof，旧scope或超时、不完整/反向页/非法游标拒并清 page/detail、只让普通最新轮询刷新（不自动再次“更早”POST）。原DOM 一页替换≤20；在任务 pane 中静止展示旧页不会被新 poll 尾随覆盖，点最近回当前最近列表。focus/visibility/关闭/转详情或设置/pane切换及 forgetObservation 清选择/pending/旧页；晚回复还必须同一对象、pane可见且实际 hasFocus。现原窗口 blur→endFocusLease→xukong-pet-focus-lost；重新聚焦没有独立自动旧页加载路径。真实桌面平台何时派发 GTK/WebKit focus 及鼠标/键盘/UI实际感受仍要本人在获准原小黑洞中看；本次只有真实原JS模拟DOM，不能把 test events 说成物理焦点。
- 原 3 槽共轨/current/Stop、X 只dismiss，旧导入格式/Team真源及假源独立归一保持；这只是查阅界面添两普通按钮同原材质和相同核心状态，不靠历史读取获得恢复执行/能力批准。

### 上次实际回归（精确上述源码/测试，合成档案）

1. Python 3.12.16，原出机已存在环境，不需 Node SDK 依赖。真实临时 SQLite、原 Host、实际本机私有 127 HTTP（该 HTTP 不是实际模型外发）。执行
```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY python3 -B -m unittest \
  desktop.assistant.test_task_history_pagination \
  desktop.assistant.test_task_history \
  desktop.assistant.test_native_voice_team_history_independent -v
```
**17/17，1.952s，0 skip**（5新+12旧）。新本机虚构账本45条 alpha+3条 beta（穿插写入），真实三页 20/20/5，无重复/跳过；显式页之间新增alpha第46条使最新46…27而原续页仍5…1，局部编号不泄全库主键，真实读前后 SQLite 全文件字节完全相等。无其他项目、原始goal、路径或内部epoch/anchor；原phase/detail/task/local reply及 preview attempt 不变。旧/重复 cursor、并发同cursor、非法字段、A→B→A在途、另一个写入方forget、损坏 older 行及之前未用 latest、真实LocalOnly模式和风险QA阻断；旧读取失败使新scope，不恢复晚回复。实际HTTP：wrong X-Xukong-Key/Origin/GET都拒，通用 /api/command 及额外project拒，合法专用POST返回25…6第二页，重复拒；原ReadOnlyRiskHandler全POST拒，无 provider/设备调用。
2. 原 Node 实际脚本与显式模拟DOM，不开浏览器窗口/用户GUI：执行
```sh
node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs
```
**74/74，2.208s，0 skip**（3新+71原）。实际原HTML任务 pane/JS model：只本人按钮显示/触发，隐藏pane和非受信 click零 read；第一旧页即替换≤20，普通新 poll 不抢当前历史页，最后一页五条、详情正确、点击最近回更新最新（没有额外命令）；scope变化、关窗/重开、焦点丢失、早页越界拒，旧内容清；旧 hasMore无合法cursor/空页非法cursor不启按钮；三固定原节点与坐标不改，X只关闭不发命令。旧本机/真人receiver、Team/语音readonly状态、移植过的三泡真实规则原测试完整。同前次初始旧 JS71/71、旧 SQLite12/12 一致。
3. 早期编辑脚本曾有 Python 字符串引号语法错误，在实际写源码前停；当时仅运行原旧 JS71/71，不计 paging 已过。修正编辑后实际原新JS与两组旧测试合计74/74。未改断言降低标准。额外原生为实际用户本机窗口未核、真正 GTK/WebKit 焦点/手动分页体感、真正旧档案巨大/损坏用户体验仍未验；不声称正式4.6已签（真实抢占/恢复/长期任务/跨重启执行不在此片）。

### 实际使用/回退

未来主控先审核最新 main 合并树与原生产权限，真实本人许可下正常原生小黑洞：右键菜单/原任务入口打开任务记录，已有超过20观察时见“更早记录”，当前页最多20，反复可到没有更早；任意先前条目的来源、修订、观察时间、既有阶段/团队末所见在原历史详情；“返回最近”不发任何新任务或恢复执行。当前只允许本地浏览，无任何操作权限。已清理记录不能通过旧 cursor 找回。若读取不可核对，回最近有效scope后由本人再选择，不自动重试。现无真人/真机验收，不改已冻结3ffa。回退仅逆向独立源码/测试/文档提交，原观察数据库模式未改、不能删除或迁移用户档案来“回滚”，原历史最近20投影仍可读。


### 恢复后独立实际复核

B 独立已以公开精确源码 commit a3b8d303a4cc5c6d664a80c9c85d93bbc11e50c7/tree0ba9079ecd0c7ab66467cfeb00bad117d59c1f04 单次云恢复与浅 clone，再核 Python3.12.16、Node24.24.0，仅原公开源码、无SDK依赖安装。最终独立证据 [23d88d7544f572ac06427ad96def3c48121e64e9](https://github.com/weiyu199173/KouWen/blob/23d88d7544f572ac06427ad96def3c48121e64e9/docs/experiments/PREP-OBSERVED-TASK-HISTORY-PAGE-INDEPENDENT-CONTRACT-20261224.md)（独立档和两独立测试，不是对生产代码修改）。
- 实际临时SQLite与原Host五案 **5/5，0.590s**；含观测到原档案 inode 被替换、随后外部恢复旧inode，双方旧slot已失效；A→B→A、另写入forget、损坏页/非法 anchor、重放；45+3 实际写入与跨页不改数据。独立测试Python blob 前缀34984e80。
- 原HTML/pet/task-briefing/bridge 真实脚本+受控 DOM/HTTP **3/3，225.040ms**。首轮实际2/3仅独立夹具误要求文字历史出现不存在的“未自动恢复或重发”；真实原行正确说“文字答复曾返回；非电脑操作回执”并说明“不会开启继任任务、恢复执行或发出授权”。不改生产语义，只修独立说明/断言后通过（此前 runner 参数误用0项另留档）。确认一次专用read POST+fresh GET proof，原3固定节点不换；返回最近不命令、坏页/旧scope/失焦后返回/关闭重开/legacy无cursor不显示旧页。独立最终JS测试 blob 前缀ef8cebeb；纯合成DOM焦点不是物理原生窗口/本人体验。
- A 之前完整17/17+74/74 与 B 上述实际独立测试分开，不累加成真实设备验收。尚未真实用户操作/真实 GUI，不改变4.5/4.6或R7状态、不影响3ffa。主控可比较当前代码树与全量小片合并候选另做回归；不重复安装SDK/真实API试验。
