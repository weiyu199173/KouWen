# 明确记忆的可核来源、时间与观察修订（5.2 / 5.4，工程窄片）

以公开 main `2f4baabbd208fc2d24087895d437e28a41b1ab8e` / tree `fc6acca5d078e7bb15247700a7585ccb2b36f810` 为基线。依 START-HERE、CORE R4、TASKS、PROJECT-STATUS、Q6 对齐、[上轮明确记忆epoch补片](PREP-EXPLICIT-MEMORY-FACT-EPOCH-20261224.md)，当前 notes(id,body) 仍无来源、时间或独立修订。历史 memory_delivery 预拼及 feature/explicit-memory-fact-epoch 已检查，不是此处实现。只读原档与主线外无更改。

**获确认的最窄合同：** 同一 SQLite、同一原 notes 编号与明确本机命令，新增仅当前元数据的侧表 `note_explicit_meta`。新增成功时记录 `created_at_ms`（仅本功能确定的原创建）、`last_at_ms`（原成功候选写入后、writer事务内当前本机墙钟UTC epoch毫秒）、`last_source`（明确本机保存或更正命令）、`recorded_revision`（本功能连续观察的实际修改数，初始1）。旧无依据行无元数据、原文不改；旧行首次真实更正创建未知NULL、最后操作/时间确定、观察修订1，不假设历史总数。墙钟回拨不伪造单调墙钟或修改已知创建时刻，修订按实际事务。来源标签不证明物理本人、语义真值或模型置信度。

- 仅在原已有效新增/确切更正的同一 `BEGIN IMMEDIATE` writer 内 lazily 创建侧表/触发器并记本次元数据和原chat_epoch。逐条SQL避免executescript隐式提交；新旧所有body、元数据与epoch同成败。原startup/读取/重复/无效/容量拒绝都不自动迁移。原更正清近期、删除清近期与原epoch失效保留。
- 旧两列SQL继续可用：旧客户端如修改正文/编号、删除、INSERT/REPLACE后无法证明元数据则只撤该编号与不再有原行的side metadata（包括SQLite正常REPLACE隐含删除其他唯一冲突行），不删除notes正文、不生成旧时间。下次真实更正重新从观察1、创建未知开始。原显式删除不增加新元数据或建表；已存在元数据必须同body/epoch撤掉。本轮不留旧body历史副本、不自动恢复任何元数据；不声称完全防恶意SQLite schema修改/备份恢复或完整用户数据所有权。
- 不更改原公开读取字符串、模型上下文、用户语法、权限、自动提炼/推断/置信度、人格、UI或项目层；无外部模型／真实用户数据。已有notes普通档案级、DSH项目进度另层。沿[上轮MIT候选](PREP-EXPLICIT-MEMORY-FACT-EPOCH-20261224.md) dsh-reflection / memory-tracks 的来源分层思路，直接复用原SQLite/epoch而不加入新运行时或复制第三方代码。
- 测试真实临时虚构旧两列表、新明确写/更正/legacy未知、墙钟真正采样与回拨、旧client语法及replace/删除、DDL与元数据/epoch失败回滚、另profile隔离、普通回复不写入元数据；再原43联合回归。真实用户目录、API、设备、主控测试候选3ffa、原库与main不碰。真实GUI、正式来源可见性/锁定/迁移备份均待验；回退代码保留元数据表及失效trigger，旧读写兼容，不自动删除真实记录。



## 冻结实际实现与定向实证

独立代码 `f5fc0cec01e38bf80164cb010705302a977db9f4` / tree `8a9f3eb2641ea9cd22ea92ce00ef75694d60a98f`，生产仅 `desktop/assistant/session.py` blob `73194a620ff8101ceb680fc4aa98a8d313b10149`；新增 `desktop/assistant/test_explicit_note_metadata.py` blob `adfa07ab0ead9e34333828c635db74fe6d0cd039`。原notes id/body、原读取/指令/普通上下文及DSH/视觉均不改。原成功body精确新增或更新后才进入lazy侧表和真实本地time_ns取样；事务进行中的UTC毫秒样本，不是服务端或commit完成时刻。旧已有明确元数据的当次实际更正读取先前可证创建及观察修订，在原UPDATE后重新记录当前元数据；未证先前来源仍NULL创建及revision1。原已存在的明确新note epoch条件UPDATE守卫抽成小函数并复用于同一路径更正/删除，若epoch更新未达1或元数据未达确切本次记录则异常、同事务整体rollback。删除只核正文与side metadata确无此编号，不创建新metadata。既有旧先前reply stale、已提交recent新保存时仍保留、更正/删除原清近期语义不变。

- Linux云隔离公开checkout精确源码，`PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_explicit_note_metadata desktop.assistant.test_memory_fact_epoch desktop.assistant.test_memory_commands desktop.assistant.test_memory_edit desktop.assistant.test_memory_list_review_fixture desktop.assistant.test_delete_question_guard desktop.assistant.test_session desktop.test_local_reply_stop -q`：**51/51 PASS（1.199s，无skip，旧43＋新增8）**；`git diff --check 2f4baabbd208fc2d24087895d437e28a41b1ab8e HEAD` 通过/工作树干净。旧43包含两真实SQLite连接的epoch/迟到/更正删除及原Host虚构本机Loopback Stop等，用于回归而非真实模型。新8实际临时SQLite（旧schema、原Assistant.handle真实语法、跨profile、受控时钟/实际时钟、真实并发、原SQLite故障）覆盖：旧读/重复/无效不创表、不回填；本机时刻不是用户传的提醒now；实际更正的稀疏来源及创建未知；墙钟回拨保持实际采样/观察revision；旧两列UPDATE/DELETE/同id REPLACE/不同冲突id的INSERT OR REPLACE及UPDATE OR REPLACE清obsolete与orphan元数据；ABORT/IGNORE的metadata insert/delete与epoch update拒绝，原body/元数据/epoch不半成；未知本机钟/首次epoch失败回滚side表及触发器；另一档案与普通model替身聊天无新增本档note/provenance；两个真实连接并发更新同一已知编号后观察修订3/epoch3/创建时刻不变。不连接任何真实用户库、设备、真实API或模型。
- 额外真实旧版代码兼容软件实证：从同checkout `git show 2f4baabbd208fc2d24087895d437e28a41b1ab8e:desktop/assistant/session.py` 取得精确旧Python源码（未安装其他运行时），同一全新临时虚构档案上加载其实际Assistant类与新助手轮流执行。旧保存→新打开验证无side表→新更正旧条目/新记住→原旧Assistant重新打开并执行旧更正、删除另一条、旧新增→当前Assistant再打开，原notes仅预期两条且metadata为空→重新明确更正一条，创建仍NULL/观察修订1。一次实际通过（0.236s）；六项聚合均true：`locked_old_code_downgrade_reopen, legacy_no_backfill, old_edit_delete_insert, stale_meta_absent, reobserve_unknown_creation, original_notes_shape`。只读公开源码与临时虚构SQLite，无真实数据、真实界面、服务或设备。

可复现旧版额外验证最短路径（从候选仓库根目录，须新私有临时虚构目录）：

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import check_output
from types import ModuleType
from desktop.assistant.session import Assistant
old=ModuleType("desktop.assistant._qa_legacy_session")
old.__package__="desktop.assistant"
exec(compile(check_output(["git","show","2f4baabbd208fc2d24087895d437e28a41b1ab8e:desktop/assistant/session.py"]), "locked-legacy-session","exec"),old.__dict__)
with TemporaryDirectory() as td:
    path=Path(td)/"fiction.sqlite"
    old.Assistant(path).handle("记住：虚构旧事实")
    current=Assistant(path)
    with current._db() as db:
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name='note_explicit_meta'").fetchone() is None
    current.handle("把第1条记忆改成：虚构新版本更正")
    current.handle("记住：虚构已知来源")
    reopened=old.Assistant(path)
    assert reopened.handle("把第1条记忆改成：旧版本再更正")["kind"]=="memory"
    assert reopened.handle("删除记忆2")["kind"]=="forgotten"
    assert reopened.handle("记住：旧版本新增")["kind"]=="memory"
    newest=Assistant(path)
    with newest._db() as db:
        assert db.execute("SELECT id,body FROM notes ORDER BY id").fetchall()==[(1,"旧版本再更正"),(3,"旧版本新增")]
        assert not db.execute("SELECT 1 FROM note_explicit_meta").fetchall()
    newest.handle("把第1条记忆改成：当前再次更正")
    with newest._db() as db:
        assert db.execute("SELECT note_id,created_at_ms,last_source,recorded_revision FROM note_explicit_meta").fetchall()==[(1,None,"explicit_local_correction",1)]
        assert [r[1] for r in db.execute("PRAGMA table_info(notes)")]==["id","body"]
```

仍未实测真实原生界面、本人身份、真实设备、真实用户档案迁移或完整备份/恢复/导出，未新增实际外部模型或来源认定/可信度推理。该侧表只供未来原UI经确认的本地来源查看使用；不改变已有普通记忆输出、不自动外发。当前语义不是全部历史修订、物理用户认证、用户锁/项目分层/自动提炼/真实来源界面，正式 5.x/R4/R7 状态不变。主控可在精确复核后合窄片；回滚不删除已有用户数据、不反向重放旧动作。

**原清除/迁移路径静审：** 锁树生产 `notes` 的INSERT/UPDATE/DELETE及两读取均在原session.py；清除对话/忘掉上次结果只清recent/results/epoch，Host「清除 DSH 任务记录」属于独立账本，不触notes，当前没有实际清空全部notes或记忆/档案导入、导出、备份、恢复的产品入口。旧两列SQL与实际旧Assistant交替小库验证通过，不等于完整数据升级/恢复。还未验证真实旧快照重现已删数据、派生索引清退或整库备份/导出与恢复规则，后续必须独立核验；不为本片启动真实迁移、恢复或删资料。既有「查看记忆」本机文字路径仍原样，后续来源可见性仅通过原入口、安全只读快照另切片办理。

## 独立红例与最终精确收窄（历史原51保留）

独立在原 `f5fc0cec01e38bf80164cb010705302a977db9f4` / tree `8a9f3eb2641ea9cd22ea92ce00ef75694d60a98f` 的51项又通过（1.272s），但另新增实际SQLite旧客户端别名反例：`UPDATE OF id,body` 不匹配 INTEGER PRIMARY KEY 的 `rowid` / `_rowid_` / `oid` 旧写法，故两个已有编号中先1→11、再2→1后，原另编号的已知创建时刻与观察修订可能错误继承给新正文。独立三个别名子例均真实红（1 test / 3 failed subcases，0.034s；后半跨ID REPLACE断言当时未到达）。独立冻结 [789fcde](https://github.com/weiyu199173/KouWen/commit/789fcde83fe2ec7dc2a60313dcfca1d0c59b480f) / [test_explicit_note_aliases_independent.py](https://github.com/weiyu199173/KouWen/blob/789fcde83fe2ec7dc2a60313dcfca1d0c59b480f/desktop/assistant/test_explicit_note_aliases_independent.py) blob `3ecb0ba91229858ddfb8c1a2c588120004e93015`。融合线用同一原 `_ensure_note_meta` 另实际SQLite `:memory:` 符合红例（1→101、2→1后旧meta仍1与2，当前编号1是原2正文却拿到原1创建1000）。二者都完全虚构。

修 `abf14f1808d08e8f0e98d428017c6a987a3b9faf` / tree `cdcde9e78a1843c03c9fa8bc2b5402c7ca309fbb`，唯一生产变化是原trigger声明 `AFTER UPDATE OF id,body ON notes` → `AFTER UPDATE ON notes`，保留 `WHEN OLD.id IS NOT NEW.id OR OLD.body IS NOT NEW.body` 与同一失效清理/事务/源时间，不因同值UPDATE无故废旧。新production blob `656bb00cda51f3140f1127db3b8a93526245511e`、新增别名ABA专项test blob `962745002acf6ac1a705307c9a8f72b67d5dedec`，未触其他生产或用户数据。先前候选未合并或发给用户作为真实迁移，无已部署本片需改trigger；所有旧f5fc只用临时虚构库。故没有另行升级覆盖真实trigger的操作。

- 同一联合命令在修后精确隔离checkout **52/52 PASS（1.263s，无skip）**，包含原43、先8、另新1的三别名ABA完整反例（先变ID、另记录复用旧ID，再明确更正必须created_at=NULL/观察revision1）；`git diff --check` 无输出、干净树。新代码没有削弱任何原断言或新增迁移权限。
- 独立复验同一旧红冻结test **1/1 PASS（0.030s，三别名及之前未到达的旧 UPDATE OR REPLACE 跨ID清理全部实际通过）**，独立另运行本候选新增别名专项 **1/1 PASS（0.022s）**。旧51与原三个红保留，重叠项不相加。唯一生产diff由独立核为通用AFTER UPDATE而WHEN及余门不变。未用真实用户档案、设备或外部服务，不再扩大修改。

## 与实际已合入分页基线联合回归（2026-12-25）

主控独立组合 `integration/explicit-memory-source-20261225` 精确 `ec91dfc270018bd4a5dd62139535b965222cce93` / tree `607684c55ffaa7310d8292eca453747059545782`，正常非force快进main并读回同提交。冻结父主线 `61b7f6d7bf4d8cedd16a03f9d80a30a00dba1f971`（包含实际已合分页和真人失败档），本片最终3 blob与独立alias及原分页准确源码未变。C在云另一临时公开worktree实际按该精确树（非旧分支）执行：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u DBUS_SESSION_BUS_ADDRESS \
  PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_explicit_note_metadata \
  desktop.assistant.test_memory_fact_epoch \
  desktop.assistant.test_memory_commands \
  desktop.assistant.test_memory_edit \
  desktop.assistant.test_memory_list_review_fixture \
  desktop.assistant.test_delete_question_guard \
  desktop.assistant.test_session desktop.test_local_reply_stop \
  desktop.assistant.test_explicit_note_aliases_independent \
  desktop.assistant.test_task_history_pagination \
  desktop.assistant.test_task_history \
  desktop.assistant.test_native_voice_team_history_independent \
  desktop.assistant.test_task_history_page_independent -q
```

**75/75 PASS，2.823s，0 skip，exit0，git diff --check通过，工作树干净**。原记忆43＋新增9=52，B独立三个SQLite rowid别名及旧REPLACE的1项，分页原17＋独立5=22（原分页合并27中另5是本次52内的memory epoch，避免重复计数）。这是组合精确树的联合回归，不与前轮测试累加；真实SQLite/原Host自有127 HTTP，均临时虚构内容，未读写真实用户档案，未启动实际GUI、设备、API或模型，不改变3ffa、R4/R7阶段验收。后续原「查看记忆」来源可见性另片，原4000字符详情显示限制及完整64条页面、锁定、完整所有权/备份恢复等仍非验收。
