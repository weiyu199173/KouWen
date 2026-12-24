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


## 12-25 额度恢复后的精确独立实测

远端 main **2f4baabbd208fc2d24087895d437e28a41b1ab8e**，对比实际相同；依当前 START-HERE/CORE/TASKS/PROJECT-STATUS/AGENTS 重新接续，4.6 仅本机已观察任务历史的可达切片，不改变正式阶段验收或首轮 3ffa。开发者 A 已冻结 [a3b8d303a4cc5c6d664a80c9c85d93bbc11e50c7](https://github.com/weiyu199173/KouWen/tree/a3b8d303a4cc5c6d664a80c9c85d93bbc11e50c7)，本机受测树 **0ba9079ecd0c7ab66467cfeb00bad117d59c1f04**，与此前 A 本机 22a5bf8 完全同树。恢复唯一云连接、前一次临时工作树已丢，正常审批从公开仓新建临时 clone，实际 HEAD/tree 同远端，无修改产品或安装 SDK。证据测试独立分支 [696694da](https://github.com/weiyu199173/KouWen/tree/696694da9d0e71e46a09c3f750659a38228000cb)，Python blob **34984e80affef6b82b0bfe42b33676d2b6f2f180**；JS 最终断言更精确版 [1acb4865](https://github.com/weiyu199173/KouWen/commit/1acb4865d8652d7d2ea88c18e27d285b88975424)，blob **ef8cebeb6204d854b5792fe3edb359510d7f6e52**。A开发源文件未改。

### 实际发现与回归

- 初版后端 **54e1f915** 静审时发现真实边界：`task_history_page` 看到旧profile inode失配、损坏页或epoch失效时若只消耗本次slot、没有清除同view另一个未消耗cursor，原文件恢复可能复活已观察失效的旧view。A采取最窄修复，仅仍持有该pending及exact view时的失败永久退休整个view及两个cursor，不伤及独立继任。最终 Host blob **be0ca4addef07a4dd950073b121875bc198e711f**；task_history **f4a638a7e26979a2371e7677980c9d485ae50c2f**。
- **独立五项实际 SQLite/原 Host 5/5，0.590 s，exit 0。** 用真实原 `delegation.start`、`task_history.begin/append` 造虚构资料，不直接伪造历史正例。原来先在B写3条，再在A写45条，分别20、20、5，区分内部全局PK与对外本地编号；每页有界且一用，不发目标正文，不产生新的执行/授权，DB真实行及epoch和原委托保持。新增较近行后旧latest cursor拒，新keyset26条顺序完整；read期间A→B→A迟回执拒且不误清新view，外部forget旧游标拒、B的3条仍在；故意损坏仅专用虚构旧页，整页拒而非跳过，消失anchor拒；实际更换虚构profile inode再恢复原文件，观测过失配后原latest和older两槽均退，fresh view id改变且可再显式读。执行值与静审一致。
- **独立实际原HTML、pet.js、task-briefing.js、bridge.js 在VM受控DOM/HTTP fixture 3/3，225.040 ms，exit 0。** 初次2/3，唯一失败项 `one exact explicit page POST and fresh state proof; local return and fixed bubbles do not invoke commands` 的断言期待“未自动恢复或重发”，实际文本型历史详情有更精确安全说明“文字答复曾返回；非电脑操作回执”及“不会开启继任任务、恢复执行或发出授权”。只修该夹具断言为两句精确匹配；其他行为/计数/属性断言不变。一次尝试将 stdin 误用于 `node --test ... -` 报找不到 `-`，0项执行；用原 `node -` 方式实际复验上述最终3/3。每次真实脚本只送1个专用 `/api/task-history` POST，做新 `/api/state` 证明，非通用 command；显式看更早5条，普通最新poll不覆盖、返回最近20纯本地、详情对应、3个已有固定泡原节点保留。proof scope不同、坏返回、关窗后重开、失焦、无cursor的旧schema均不呈现迟到旧页。浏览期间不操作/授权/重发，X/实时气泡基础规则仍沿原模块。本测试的HTTP是受控替身、非真实桌面浏览器；A已在同生产源码真实本机私有 HTTP route验证鉴权/QA全POST拒。
- 实际第一轮 Python 命令 `PYTHONDONTWRITEBYTECODE=1 python3 -B -v - < 测试源码` 返回0，但 `-v` 成为Python导入verbose、非unittest，长导入日志被截断。根据主控要求，原文件未变、同树仅以 `python3 -B - -v` 重新取简明5/5摘要如上，不将两次统计相加。
- A原同树软件17/17 Python（含真实私有HTTP、原历史和旧source回归）、74/74 Node，由其专项另记；B独立5/5与3/3为独立合同，不与A重叠测试累加产品能力。历史页严格原同Host/display scope/epoch/任务身份；所有结果仍是先前本机观察，非执行确认或访问原用户档案。没有真实SDK、真实API、真实用户资料/电脑、麦克风、屏幕、系统输入、实际原生GUI、权限或发布。不会触发任务重新执行或恢复许可。当前候选仅本机历史分页，不宣称4.6整项或2.x通过。

### 复现

在精确公开候选 a3b8d303 的独立云checkout，Python 3.12.16、Node v24.24.0。将独立branch上两个测试文件从上面精确提交导出（不要换候选的同名文件或放进实际用户档案）。在候选根目录按原样运行：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B - -v < test_task_history_page_independent.py
XUKONG_HISTORY_WEB="$PWD/desktop/pet/web" node - < test_observed_history_page_independent.cjs
```

两测试文件的fixture只用虚构temporary SQLite和受控DOM；不要求 Node SDK 或真实设备。若云只读且临时目录被拒，不能以setUp失败计为产品执行，应明确环境阻塞。


## 主控整合树的实际回归（12-25）

主控发布待合入独立候选 [af18e70e476006d870a7e14621955fb9891a9f31](https://github.com/weiyu199173/KouWen/tree/af18e70e476006d870a7e14621955fb9891a9f31)，tree **d710f54dbea6f57181c433310bbd840ce7a06ec7**，从最新 main 2f4baab 整合A九程序/测试blob及A/B证据；原基线73dea6b到2f4baab的六路径与这九个代码/测试路径零交集。B 沿现有公开云checkout实际 fetch该branch并建立独立detached worktree，实际 HEAD/tree 精确且工作树干净，原 task_history/Host及独立 Python、JS blob均与上文相同。没有写 main 或重新装SDK。

一次执行：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_task_history_pagination \
  desktop.assistant.test_task_history \
  desktop.assistant.test_native_voice_team_history_independent \
  desktop.assistant.test_task_history_page_independent \
  desktop.assistant.test_memory_fact_epoch -v
node --test desktop/pet/tests/test_pet_split.cjs \
  desktop/pet/tests/test_task_briefing.cjs \
  desktop/pet/tests/test_native_voice_team_history_briefs_independent.cjs \
  desktop/pet/tests/test_observed_history_page_independent.cjs
```

**Python 27/27，3.177s，exit 0，0 skip**（A 原17、B 独立5、已合入显式note epoch 5）。**Node 77/77，1264.820ms，exit 0，0 skip**（A 原74、B 独立3）。本次是实际精确完整整合树的重复回归，不与前次同测试累计为新的功能。Python 真实虚构SQLite及自有127 HTTP，Node 受控原JS/HTML fixture；包括已合记忆事务兼容、旧Team/当前task/risk QA、旧cursor/档案恢复/项目切换失效和三泡不回退。专用分页不启模型、执行、设备、权限或用户档案，不是真实原生GUI或正式阶段验收。实际合并权限与是否更新 main 仍由主控决定；本独立分支仅对此已测树记录证据。
