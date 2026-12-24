# 既有明确记忆查看：真实可见来源（5.4 / 5.5，限定本机软件）

当前锁定已合 main `ec91dfc270018bd4a5dd62139535b965222cce93` / tree `607684c55ffaa7310d8292eca453747059545782`；依据 START-HERE、CORE R4、TASKS、PROJECT-STATUS 与 [明确本机记忆来源与观察修订](PREP-EXPLICIT-MEMORY-SOURCE-TIME-20261224.md)，原保存/更正同epoch与兼容旧写已经组合实证75/75。原 `Assistant.handle` 四个明确查看命令只读正文与编号，原 `_preview_memory_list` fixture 已读epoch和正文摘要，旧SQL同正文ABA却使实际来源失效而epoch未进，旧确认不能使用先前所见真实来源。此次只改变明确本机查看显示与既有内部确认摘要，用户原语法、原编号、正文存储、普通模型上下文、授权与任务一律不变。

获准最窄目标：复用现notes与可证侧表，原「你记得什么」「查看记忆」「列出记忆」「我的记忆」读取一个同SQLite事务快照（存在性、原行与侧字段一起核），无迁移、写入、provider调用。每条原编号前列出固定真实来源枚举（明确本机保存/更正）、最近本机时钟UTC时间、观察修订及首次保存的可证信息；旧行不存在可信元数据则明确来源、时间、修订、首次保存未知，不以mTime等替代；已知但不可表示的时间明确未知，不凭模型或用户身份推断。不把来源当事实真值、物理本人身份、完整历史总修订或权限。实际正文只按已有编号展示、独立「内容」缩进，与来源标签区分，不回写正文。原受控 `MemoryListReview` 的 `epoch + rows` 摘要要包含实际所显示的来源事实，避免旧SQL清退metadata后同ID同正文旧票仍通过。仅拒陈旧确认，保持原TTL/一次性和写入门；不新增真实确认界面或调用方。

测试：精确原公开命令、真实旧/新虚构SQLite两连接及同快照并发、旧写同正文无epoch的来源退役、原Host/127真实本机请求不发模型、无旧数据迁移/保真实正文/另一独立档案；原52+独立alias+分页22联合回归，涉及新增显示的原断言按实际来源和正文精确调整，不减原失败条件。仅使用云端虚构profile，无真实用户数据/设备/API/GUI。沿上一片已评估DSH reflection / memory-tracks 来源分层思路，直接复用本库元数据，不复制或装第三方模块。

原桌宠 `pet.js` 通用详情仍4000字符显示上限，原短回执亦有界；原64条、每条400字已可能超过，新增源码可见性不代表完整64条真实原生呈现。此次不加UI、不扩大通用截断、不引入分页策略、不作完整用户所有权或真实原生验收；后续如需全部来源详细视图独立决定。完整备份/恢复、锁定、自动提炼/可信度、项目分层、R4/R7以及真实语音闭环待验。回退仅此视图/确认代码，不回滚侧表或删除用户记忆。

## 实际冻结源码与真实软件证据

**定向旧红：** 在精确 `ec91dfc270018bd4a5dd62139535b965222cce93` 基线上，只添加后续同样反例新测试的前两项（旧源显示/真实旧SQLite ABA），实际0/2、0.029s、exit1。旧明确查看仅显示「1. 虚构旧事实」不说明来源未知。实际明确新写带真实metadata后，把本机可信 fixture 的显示编号提交为待确认删除；另一个真实旧SQLite连接同一旧id将正文A→B→A，原epoch及id/body完全不变，已有metadata触发器正确清退，本测试原版却返回`forgotten`并删除该虚构记录，不是预期`stale`。问题只涉及旧内部受控 `MemoryListReview`（没有真实默认caller），不能将旧试验当实际用户丢数据。正式确认仍需独立真实native交互。

**冻结修订** [05c75af](https://github.com/weiyu199173/KouWen/tree/05c75af21816cad76d0baa7a01b558e576e28003) / tree `495f06319fcc92d94231134c6c4123c5dcaaf237`，父设计档 `a40da474837b7aee26cee33db92908c8f9c1634c`；原生产只有session.py改动。每次明确公共查看由正常`BEGIN`读事务取得表存在检查及同快照LEFT JOIN（原`_preview_memory_list`已有`BEGIN`，原确认仍`BEGIN IMMEDIATE`），无writer预约、DDL或写入。旧行未知、未知枚举或不自洽的元数据整体保守未知；可证记录的时间超出日历显示范围则该时间显式未知，不显示原不可表示数值或编造时刻。本机UTC墙钟样本精确到毫秒，观察修订只含本功能连续观察到的真实显式写入；首次保存可证仅新save或其后的真实更正。固定来源头与正文独立缩进，正文值、原行号、原profile及实际已存数据不变。不改变用户输入语法、不把来源显示附加到普通模型上下文（原请求仍仅已配置的原正文上下文）、不追加权限。原确认摘要覆盖同一快照完整正文及实际可见的来源元组；旧源退役、原epoch未推进且正文ABA也会拒旧票，fresh view仍能明确确认。无可信metadata的legacy A→B→A若最终显示仍完全一致且旧writer未推进epoch，依旧不声称有完整历史审计或全旧动作ABA检测。

逐字冻结修改blob：

- `desktop/assistant/session.py` `3978213d94cb33751dbb68c1192405a7c7927de2`
- `desktop/assistant/test_explicit_note_metadata.py` `0a2f93575070270b0ea1cc664503d4b6a53badf3`
- `desktop/assistant/test_memory_edit.py` `464f57a236208c93c83424106ee665504a48c162`
- `desktop/assistant/test_memory_fact_epoch.py` `964dc38b8f5673f13cb6515bc48e64b0fe6e4cbc`
- `desktop/assistant/test_memory_list_review_fixture.py` `60d52b03f0abfe3b1af7080f8c30d0d1ed833fcf`
- `desktop/assistant/test_explicit_note_source_view.py` `e533eb08a939fb38499b0574d17cdf1daf72db7a`

新专项 **6/6 PASS（0.127s，0 skip，exit0）**：两旧红保留同断言变绿；旧schema四命令全原样且档案字节不变、无侧schema；实际原Assistant新保存/更正（固定测试钟与回拨、真实原钟记录另在前片已验）、旧首次保存未知、同实际已存正文多行独立展示、来源未加入原本机模型上下文、另一虚构profile不串；真实两个连接WAL（仅夹具）在读schema后由另一writer原真实更正并提交，既有读事务完整显示旧正文与未知，下一读显示新正文与新实际来源（避免混配）；无法日历表示的时间、刻意畸形枚举不伪造或泄露；真实原Host、原专用本机127 HTTP（不是实际服务）经四个原命令返回精确相同详情，档案全文件字节不变，已配置虚构模型哨兵未收请求、执行器调用0、无结果/任务回执。未启动用户GUI、设备、实际API、个人档案或新写操作，所有写测试为虚构内容。旧实际生产测试在四文件仅按新增明确显示保持原编号/内容/来源全精确断言及确定性测试时钟；原原子、删除、权限、并发、旧确认、隔离、其他行为断言未弱化。

**联合回归 `93/93 PASS`（9.726s，0 skip，exit0，git diff --check通过）**：精确新的原75组合（不重复计数repeat）、新6、原近期对话12。在仓库根、云隔离临时虚构profile：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u DBUS_SESSION_BUS_ADDRESS \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_explicit_note_source_view \
  desktop.assistant.test_explicit_note_metadata \
  desktop.assistant.test_memory_fact_epoch \
  desktop.assistant.test_memory_commands \
  desktop.assistant.test_memory_edit \
  desktop.assistant.test_memory_list_review_fixture \
  desktop.assistant.test_delete_question_guard \
  desktop.assistant.test_session desktop.test_local_reply_stop \
  desktop.assistant.test_explicit_note_aliases_independent \
  desktop.assistant.test_task_history_pagination desktop.assistant.test_task_history \
  desktop.assistant.test_native_voice_team_history_independent \
  desktop.assistant.test_task_history_page_independent desktop.test_recent_dialogue_review -q
```

原受控fixture和真正Host软件闭合，不代表物理桌宠上完整64条来源/详情、正式记忆所有权/锁定/导出/备份恢复验收。已知通用`pet.js` 4000字符detail截断保持不变，未追加任何真实UI路线；下一独立审查确定现详情能否可靠完整显示长列表，同时不扩大通用或泄露其他来源的数据。不改主线、3ffa、真机、真人、原档或第三方运行时；独立复核/合并由主控。正式5.4、5.5、2.2/2.3和R7状态不改变。

## 此后的长列表原渲染路径窄审（只读代码、虚构档案）

静读实际主线 `058afcae559ea925036756862ca33ff4f7926da5` 的原 `desktop/pet/web/pet.js` blob `f8f92f3e83fea80302cccbc5d903874ba706726b`、原HTML `20c37c0c7b1bda9a8637d49ab21970f0208ec3cf`、原Host `be0ca4addef07a4dd950073b121875bc198e711f`、原受控DOM测试入口 `f2c8481eaaa194ce2542f169ded432b3760f8472`，均与此来源候选的原UI/Host代码一致。原Host普通memory_list作为普通本机`detail`且`replySource=None`，没有独立只读类型/来源标记。原 `pet.js` `short(s.detail,4000).trim()` 最终呈现，原`short`是JS字符串slice；此前已存正文上限每条400字、本机写最多64条，与通用4000显示不等。原短键盘回执130仍独立。

**实际单项**：临时虚构档案通过本次候选原Assistant.handle实际64次明确保存，每条400字符（一律虚构汉字、唯一尾标），真实原查询返回30,582 UTF-16代码单元，末标在完整后端文本。将该真实文本作为`detail`、`phase=done, taskId=null, replySource=null, receiptCurrent=false`给现有 `desktop/pet/tests/test_review_text_feedback.cjs` 的原 `fixture().render()`（原HTML、pet.js、task-review.js、bridge.js，受控DOM）读取实际`#detail.textContent`。**实际exit0**，聚合 `storedNotes=64,assistantTextLength=30582,renderedDetailLength=4000,lastRowPresentBackend=true,lastRowPresentDOM=false,commandPosts=0,deviceOrApiCalls=0`。此项仅确认原软件截断，非真实屏/原生窗口/滚动或本机真实长表HTTP协议验收；原新6/93不因此改数。无实际用户档案，无真模型、设备或新UI。与已受测实际原Host四查询短文本证据分别保留。

最小复现：用上述固定blob的 `test_review_text_feedback.cjs` 现成fixture（先执行其原helper、本次不执行内置测试主体），同候选原Assistant在新临时私有SQLite中用 `patch("desktop.assistant.session.time_ns",return_value=1760000000000000000)` 对64条 `"甲"*(400-len(marker))+marker` 调原 `handle("记住："+body)`，marker为 `f"虚构尾标{i:02d}"`。查询 `handle("查看记忆")["text"]`，不保存真实数据；将这条真实文本按上面的具体状态字段喂原fixture，等待其初始化结束，断言最终detail长度4000、当条末尾标不在DOM而后端存在、posted.length=0。此受控软件脚本没有更改生产文件。

**只建议，未实施（需主控另定优先级和范围）**：原 `#panel-scroll` 已溢出滚动、`#detail` 已pre-wrap且自然换行；原Linux/macOS native几何只收panel实际边界，不需重画角色或新面板。若近期要填此真实可见性缺口，先由原Host在真实当前Assistant/同profile/path/file、同一次明确查询的原会话发布及快照守卫中发**专属本机只读 memory_list**事实（不是任何正文字符串或模型回复触发；无过期/另档伪造、非任务/权限/verified/自动读出）。只对此真实类型原详情按有效条数、实际支持的正文长度、UTF-16代码单元与缩进的明确容量整体呈现可滚动的文本；保持通用4000及短回执130不变，不自动出现大气泡/把内容写成实时状态/操作，未知或超界明示不完整而非静默裁掉。64×400在最坏多行/Unicode缩进下可能远大于普通30,582，必须从原语法和显示规则计算容量并测边界，不能任意提高通用上限。若长期所有权要覆盖旧档任意超限、长期大量记录、可查找筛选/导出或分页，则另设计；原任务历史分页只提供已有严格读scope/keyset/TTL经验，不能把任务账本当note、复用旧cursor授权或提前造新交互。实际原生滚动、辅助技术和低资源性能待真人确认；本片不改Host/Renderer/HTML/CSS、CORE/TASKS正式状态或权限。

### 后续单一原详情只读候选合同（已确认设计方向，尚未实现）

主控明确先等来源候选独审和真人优先链合入，避免与正在修复的原Host/浮球代码交叉；不增加实际权限或UI设计。原 `Host._show_recent_dialogue_locked`、`_published_recent_dialogue`、`_published_result`/`_published_visual_progress` 的同次本机读取和最终发布/轮询重验是可复用事实；原 `_preview_memory_list` 的实际同SQLite epoch+正文/来源摘要可直接用于同一次只读快照，但原 `MemoryListReview` 是**无默认caller的隔离fixture**，其现版本并非底层文件身份（同一对象、全同内容/epoch的新文件不能仅用摘要认作旧文件），且未能证明所有旧客户端ABA。真实新视图必须独立同实际打开的档案file id；不是补真实删除授权，不静默扩大任何权限。

- 只从实际原四明确查看命令、真正当前`Assistant`本机读结果构造一项可信memory view。精确Host当次接受的local read对象、profile实例/path/原`_profile_file_current`（底层当前file identity）、原确切同SQLite读快照、epoch+normalized rows digest；不由模型正文、任意字符串、错误route、旧任务或看屏票派生。原64/400语法仍不变，读到不符合该容量或畸形旧库数据明确拒当前完整呈现/请重新核对，不删数据、不自动迁移、不静默截断。实际读取在Host锁外，读前后核当前档，发布前同原对象/当前phase/来源/详情及当前Host代复核；观测失效永久退休该view；旧回执不能覆盖或退休新view，旧view不因文件恢复而复活。未观察到的瞬时同路径换回不能仅靠两次stat或hash证明完全排除。
- 实际长度界的计算（原SQLite整数有界、上述格式）：最大19位id与观察revision，两合法最大显示UTC日期，头含换行128 UTF-16 code units；每正文至多400Unicode code points，保守每点2 UTF-16 + 最多400行每行6单位前缀，合计正文至多3200；64×(128+3200+1)=**213056 UTF-16 code units**。候选若需要，专属受信类型可限定不高于220000 code units，同时实际核条数/每正文codepoints/允许类型与完整文本，不拿现有64×400常用30,582当极限，旧原始库超范围不能冒称全读成功。通用`short(s.detail,4000)`、短键盘130不扩大。仅原scroll详情真实可见时提供这个范围的完整文字；不把长原文当实时简报、主动语音/内部思维链或新操作回执。
- 原bridge `/api/state` 300ms轮询（不是新的计时器）。不能每poll重复传原文/每poll重新读大列表。优先复用原 withdrawn-history 私有一次读取/当前proof 与原历史页机制：正常state仅固定短标签＋本机opaque当前view事实，无原文/档案内部路径/摘要凭据；现已有“查看详情”及同原详情实际可见/聚焦时一次有界私有read，并只在同原显式查询、当前view、仍可见、实际回复同代的条件呈现。面板关闭/切换、真实focus lost/pagehide、断连、Host新命令/退出、档案失效立即清退，不自动重新显示/刷新全文、不加新面板、默认无其他调用方。完整原文只存在已明确本机查看的短时内存/原textContent，不新增持久日志/副本/跨端发送。读失败或完整性/当前性未知如实提示，不能降级为通用截断旧文或成功。
- 高效失效见证可再独立评估SQLite官方 [PRAGMA data_version](https://sqlite.org/pragma.html#pragma_data_version)（同一连接不同时刻比较；由其余连接实际commit改变，非跨连接全局版本；不替代原profile/file/Host view身份）。实际云Python SQLite `3.55.0` 已用原Assistant和两个真实虚构SQLite连接验证delete journal及WAL两场 **均通过**，0.1317s exit0：新明确note带实际metadata，`mode=ro,timeout=0`同一reader读原rows/digest、提交后不持有事务，另一连接不推进原epoch、同ID/body A→B→A并触发清meta，原reader的`PRAGMA main.data_version`变化，重新计算源摘要变化、无读事务持有。这个旁证只是廉价失效信号候选，不是生产连接或过期/关闭证明。若复用，必须同一生存期只读连接、无长持锁/read txn，实际前后版本和文件身份/原完整摘要复核，仅在获准可见view存在时复用原正常轻量poll，连接无法证明当前/忙/变更/退役/退出即清view不重开旧票；连接独占/关闭/线程错序、真实各平台SQLite等要正式验。不以新连接的数字或`chat_epoch`单独证明旧原文仍当前，不为此提前添加持久连接或定时器模块。若不能可靠省去重复重读或维持真当前性则保守一次明确快照/明确重新查看，而非偷偷无限轮询。

**后续实际测试合同（不新增本次统计）：** 原Receiver实际私有HTTP+真SQLite、真实当前四命令与同用户已知source，不触真实部门/账户/设备/API；64×400普通与极限多行/Unicode的纯本机完整内容、末条实际原DOM存在；超64/400、畸形、无效scope/旧view、真实busy不长期等、已观察inode更换后原文件恢复、旧SQL同body退source后旧票/后读拒、新旧两读取/查询竞态只继任者可见、真实局部scope/授权/原审批Stop和结果回执不受影响；原DSH回复同内容/错误phase/真实任务/receiptCurrent、任意源字段均不可获得此专属大显示上限；显式只读，无新执行/模型/任务，原短框不显示全文；关闭/失焦/隐藏后有限私读0、旧异步返回不呈现，正常state不携带大正文/无高频大查询。正常Scroll、可信read只一次，非真界面测试不升级为真实GUI、真实用户验收；真实WebKit/Win/mac/Ubuntu资源、辅助技术与观感另实测。此设计档未改任一Host、renderer、原设备/权限、真实语音批或主线。
