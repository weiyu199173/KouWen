# 新增用户明确记忆使旧本机答复失效（5.4 / R4 工程窄片）

锁公开 main `73dea6b593aab8a18d7ab9cdcfddd79c3cf5eeff` / tree `1675fa3648faf8272bffe9783dde22aa62c29b79`。依 START-HERE、CORE R4、TASKS 5.2–5.5 与 [Q6 对齐记录](../DEVELOPMENT-ALIGNMENT-20261222.md)，用户明确记住、纠正优先，事实/原话/推断、来源、时间、可信度和锁定分别处理。此次只修**现有本地记忆与近期普通文字回复之间一个实际并发缺口**；仍同一助手、现有SQLite、原Host/DSH和视觉交互，不改变记忆权限/策略或阶段状态。无真实用户数据。

## 现状与复用

- `desktop/assistant/session.py` 的 SQLite notes 仅明确用户命令、编号和body，当前没有自动提炼、来源/时间/可信度/独立锁定字段；`recent` 是至多四条普通本机文字对话片段，不是用户明确事实；本机模型上下文现取最近四条notes及近期对话，不能由模型推断自动写入notes。普通外部模型路径只发本句；DSH原主线未接完整长期记忆。现有显式更正/删除使用 writer transaction 并推进 chat_epoch、清旧recent；现有独立 memory-list review 还同时比较原行摘要，但它并非已挂实际原生UI。保存过的 DSH 项目handoff 在 `desktop/assistant/dsh_project.py` 按 project 单独键保存，ordinary notes 当前是用户**档案级**、并无自动项目归属和项目分层；不将「记住」或内容包含“项目”擅自改为新的项目记忆层。不同SQLite档案独立。
- 固定 [dsh-reflection CONTRACT](https://github.com/DWJZ/dsh-reflection/blob/cad52449dac3dbdafe9ef14396ba45ac9ddb5633/CONTRACT.md) / [MIT](https://github.com/DWJZ/dsh-reflection/blob/cad52449dac3dbdafe9ef14396ba45ac9ddb5633/LICENSE) 有 user/project scope、显式remember/supersede、当前用户输入优先于旧memory、自动提炼另设入口；固定 [dsh-memory-tracks README](https://github.com/abckfc4/dsh-memory-tracks/blob/f2350815a9ef1a494e3ee68dd72b4bc6ef7e31b3/README.md) / [MIT](https://github.com/abckfc4/dsh-memory-tracks/blob/f2350815a9ef1a494e3ee68dd72b4bc6ef7e31b3/LICENSE) 提供原话与事实分轨、来源引用、显式反思和冲突留痕。二者仅作已有访谈取舍参考；不引入其另一个持久权威、默认全轨迹JSONL或自动模型提炼。本缺口可完全复用现有 SQLite chat_epoch 和既有 publication guard，无第三方代码、依赖、安装/模型/插件调用或许可迁移。

## 确切缺口与修复

原成功新增 notes 行从未推进 chat_epoch；实际本机文字 `Assistant.handle` 先读已提交notes+recent/epoch、释放SQLite writer再等模型，返回后取 writer 并仅在epoch相同且原publication gate现仍许可时保存 recent。若同一个私有档案从另一Assistant新保存明确用户事实，旧答复仍会在新事实之后被接受并写入 recent。**这是一场真实原存储并发的失效检查反例（模型替身给虚构旧推断），并非真实模型错误/模型语义优先级证明。**

本轮只在真正新增成功的原 `INSERT notes` 后、相同已有 `BEGIN IMMEDIATE` writer transaction 中推进一次原 chat_epoch；要求现旧epoch的更新恰一行，否则抛 sqlite3.IntegrityError 并回滚，不能出现新事实提交在旧epoch上的半成功。使用原已存在的 local publication guard 拒晚到reply（stale）；旧答复既不重发也不追加recent，已提交recent保持原样，不改变模型/外部路由。不改 notes schema、用户指令语法、编号/重复、无效、容量上限、更新/删除/forget行为。旧 memory-list 独立确认仍可借记忆版本及行摘要拒 stale；其测试另保直接**虚构**SQL插入未推进epoch时摘要仍失效的原防线。

## 软件证据（真实临时SQLite；虚构回复，不是实际真实模型）

- 测试先冻结 `2fd1337a6e46950066c6da808e68f83809f11f98` / tree `3ef1605fb76552c341501dd91fe33dfb873b6fe2`，仅 `desktop/assistant/test_memory_fact_epoch.py` 原测试blob `8d7a4a108d30beacc93ab69aabcac9db7f8ade92`。原 `session.py` blob f6feb81cef2cf6f05984016135bc82304432b124 不变，`python3 -B -m unittest desktop.assistant.test_memory_fact_epoch -v` **1/5过、4FAIL**（0.044s）。新显式事实导致的旧答复并未 stale；原epoch无推进、数据库失败约束未触及，另profile自身epoch未更新（不代表原已有跨profile泄漏）。重复/无效未退 pending 的正例过。
- 追加原同一软件条件的固定聚合：提交一轮已有近期对话后epoch1；另一原Assistant新显式事实commit返回memory但epoch仍1；延迟旧reply kind=chat 且其正文确实成为recent最后assistant行，notes1、旧reply后epoch2。两连接同一临时测试档案、模型替身、零真实账号/服务。无记录实际用户文本。
- 修正 `d4f85c7340b58fdab6b05e4e4d81d0891ebdf470` / tree `809ab4a3ad9872e39d7a2e923067c5454a94c6a0`，三文件 `desktop/assistant/session.py` `fb6af79505c67b564a8aeab07bf5cef5a5c57d43`；`desktop/assistant/test_memory_list_review_fixture.py` `323acdc77e8b91cce655c54d1949f1c9a161301c`；`desktop/assistant/test_memory_fact_epoch.py` `12a310b77caab32f7492c832575ab3652da8fa67`。原新5补真实SQLite epoch UPDATE abort 与 ignore(零行)两故障子例、另档互不影响、新note成功只推进一次、重复/无改动/无效/删除不存在条目不推进、原已提交recent不动、错误旧答复既不返回chat也不写新recent，重开数据库仍读明确事实且新一轮上下文没有本次被拒旧推断。既有64条限制等原测试继续通过。
- 精确云checkout，`PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_memory_fact_epoch desktop.assistant.test_memory_commands desktop.assistant.test_memory_edit desktop.assistant.test_memory_list_review_fixture desktop.assistant.test_delete_question_guard desktop.assistant.test_session desktop.test_local_reply_stop -q` **43/43 PASS**（1.113s，无skip）；`git diff --check 2fd1337a6e46950066c6da808e68f83809f11f98 HEAD` 无输出、干净树。包含原Assistant真实命令语法、真实SQLite完整事务、旧更正/删除及普通近期对话保护、原Host及两个owned loopback虚构模型服务的真实Stop/晚到/原路由测试；没有实际外部模型、用户档案、麦/图/输入/API Key。
 
## 不升格与后续

新的记忆只使**写入前尚待发布**、使用旧上下文的本机普通回复失效，不提前取消已经开始的本机模型计算，不撤回已显示/已提交旧对话，不向外部同步历史。锁定与保存语义不扩张；已经提交的过去推断仍是近期对话历史（不是用户确认事实），未来应按证据、来源/时间/置信度/显式锁定与更正的优先级做有界本地检索和区分，不由本轮声称能自动识别矛盾或合并两类事实。当前普通notes逻辑是profile级、原DSH进度是项目级，不能把此另档隔离的软件回归当完整用户/项目/任务记忆分层、跨模型人格、实际锁定/解锁或导出/删除所有派生数据。已提交的最近历史不作自动删除。实际隐私/用户持久化策略、真实模型语义与真实界面仍需后续本人明确的适当授权及独立验收；5.2 / 5.4 / 5.5 黄及5.3未实现状态不变。回退仅撤原session新epoch写入与此专项测试/档，不删用户数据库/既有事实/已提交历史、不重放旧响应；由主控按原证据索引合入。

独立静审确认d4f85c7精确三blob，新增成功notes后同writer事务CAS、失败不留部分、原已提交聊天/重复无效动作不变。独立首轮新5均在其只读沙箱 TemporaryDirectory setup失败（零产品代码运行），不计通过；融合线开发机的43/43为上面另一次获准的专用虚构云档案，非独立测试结果。

随后主控明确允许独立专属虚构SQLite临时空间；实际同一冻结 d4f85c7340b58fdab6b05e4e4d81d0891ebdf470 / tree809ab4a3ad9872e39d7a2e923067c5454a94c6a0，三修改blob精确一致，原独立新5命令 `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_memory_fact_epoch -v` 原样 **5/5 PASS（0.063s）**（与43联合组重叠不相加）。独立首只读setup错误保留；真SQLite两连接＋held fake reply、stale并保已提交recent、另档隔离、重复无效、ABORT与IGNORE两原子反例均通过。没有真实用户档案、模型/设备/外发。
