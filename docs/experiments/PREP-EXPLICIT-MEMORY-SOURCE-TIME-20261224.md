# 明确记忆的可核来源、时间与观察修订（5.2 / 5.4，工程窄片）

以公开 main `2f4baabbd208fc2d24087895d437e28a41b1ab8e` / tree `fc6acca5d078e7bb15247700a7585ccb2b36f810` 为基线。依 START-HERE、CORE R4、TASKS、PROJECT-STATUS、Q6 对齐、[上轮明确记忆epoch补片](PREP-EXPLICIT-MEMORY-FACT-EPOCH-20261224.md)，当前 notes(id,body) 仍无来源、时间或独立修订。历史 memory_delivery 预拼及 feature/explicit-memory-fact-epoch 已检查，不是此处实现。只读原档与主线外无更改。

**获确认的最窄合同：** 同一 SQLite、同一原 notes 编号与明确本机命令，新增仅当前元数据的侧表 `note_explicit_meta`。新增成功时记录 `created_at_ms`（仅本功能确定的原创建）、`last_at_ms`（原成功候选写入后、writer事务内当前本机墙钟UTC epoch毫秒）、`last_source`（明确本机保存或更正命令）、`recorded_revision`（本功能连续观察的实际修改数，初始1）。旧无依据行无元数据、原文不改；旧行首次真实更正创建未知NULL、最后操作/时间确定、观察修订1，不假设历史总数。墙钟回拨不伪造单调墙钟或修改已知创建时刻，修订按实际事务。来源标签不证明物理本人、语义真值或模型置信度。

- 仅在原已有效新增/确切更正的同一 `BEGIN IMMEDIATE` writer 内 lazily 创建侧表/触发器并记本次元数据和原chat_epoch。逐条SQL避免executescript隐式提交；新旧所有body、元数据与epoch同成败。原startup/读取/重复/无效/容量拒绝都不自动迁移。原更正清近期、删除清近期与原epoch失效保留。
- 旧两列SQL继续可用：旧客户端如修改正文/编号、删除、INSERT/REPLACE后无法证明元数据则只撤该编号与不再有原行的side metadata（包括SQLite正常REPLACE隐含删除其他唯一冲突行），不删除notes正文、不生成旧时间。下次真实更正重新从观察1、创建未知开始。原显式删除不增加新元数据或建表；已存在元数据必须同body/epoch撤掉。本轮不留旧body历史副本、不自动恢复任何元数据；不声称完全防恶意SQLite schema修改/备份恢复或完整用户数据所有权。
- 不更改原公开读取字符串、模型上下文、用户语法、权限、自动提炼/推断/置信度、人格、UI或项目层；无外部模型／真实用户数据。已有notes普通档案级、DSH项目进度另层。沿[上轮MIT候选](PREP-EXPLICIT-MEMORY-FACT-EPOCH-20261224.md) dsh-reflection / memory-tracks 的来源分层思路，直接复用原SQLite/epoch而不加入新运行时或复制第三方代码。
- 测试真实临时虚构旧两列表、新明确写/更正/legacy未知、墙钟真正采样与回拨、旧client语法及replace/删除、DDL与元数据/epoch失败回滚、另profile隔离、普通回复不写入元数据；再原43联合回归。真实用户目录、API、设备、主控测试候选3ffa、原库与main不碰。真实GUI、正式来源可见性/锁定/迁移备份均待验；回退代码保留元数据表及失效trigger，旧读写兼容，不自动删除真实记录。

初始仅合同 checkpoint，尚未实际运行。
