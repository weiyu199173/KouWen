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
