# 5.4 旧 SQLite 客户端别名 ID 变更后的明确记忆来源：独立复核

2026-12-25 UTC+08。主控已合分页候选 main af18e70e476006d870a7e14621955fb9891a9f31/tree d710f54dbea6f57181c433310bbd840ce7a06ec7；本独立分支只从此 main 保存回归和记录，不修改生产或主干。C 明确记忆来源/时间候选 [f5fc0cec01e38bf80164cb010705302a977db9f4](https://github.com/weiyu199173/KouWen/tree/f5fc0cec01e38bf80164cb010705302a977db9f4)，tree **8a9f3eb2641ea9cd22ea92ce00ef75694d60a98f**，session.py blob73194a620ff8101ceb680fc4aa98a8d313b10149，原新测试 adfa07ab0ead9e34333828c635db74fe6d0cd039。使用同一云精确clean checkout，Python3.12.16，实际软件，无用户资料或设备。

## 原51项实际通过，独立反例阻合

原真实两列表 `notes(id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT UNIQUE NOT NULL)` 保持不变，明确新增/真实更正才在原事务懒建侧表/触发器并保存来源、实际UTC wall clock观察时刻、从有证据开始的记录修订数（不是完整过去次数或实际物理用户身份）。旧未知记录不自动回填，打开/查看/无效及重复命令不产生新来源；本机替身普通模型正文不会发起显式保存，别profile隔离。新事实与epoch同BEGIN IMMEDIATE，旧尚未提交的过期回复不进recent、已提交不误删；DDL/写metadata/epoch失败整体回滚，删除/更正沿旧既定recent语义。

实际运行：
```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
  desktop.assistant.test_explicit_note_metadata \
  desktop.assistant.test_memory_fact_epoch desktop.assistant.test_memory_commands \
  desktop.assistant.test_memory_edit desktop.assistant.test_memory_list_review_fixture \
  desktop.assistant.test_delete_question_guard desktop.assistant.test_session \
  desktop.test_local_reply_stop -q
```
**51/51，1.272s，exit 0**（C新8+旧43），无跳过。仍仅合成证据。独立实际反例 **1 test / 3 failed subcases，0.034s，exit 1**，原未修实现存在真实软件缺口，已交C定向修。

[独立测试](https://github.com/weiyu199173/KouWen/blob/789fcde83fe2ec7dc2a60313dcfca1d0c59b480f/desktop/assistant/test_explicit_note_aliases_independent.py)，blob **3ecb0ba91229858ddfb8c1a2c588120004e93015**。原 `AFTER UPDATE OF id,body ON notes` 依实际 SQLite UPDATE 语法目标列名触发，虽INTEGER PRIMARY KEY为rowid别名，旧客户端可通过 `rowid` / `_rowid_` / `oid` 写真实id，三种均不会触发旧声明。在完全虚构临时profile，另一个真实 sqlite3 连接仅知原两列表（recursive_triggers OFF），对3条不同虚构事实先将id1→11、id2→1，再对新id1明确更正。期望原来源退休，新更正的创建时间未知NULL、已观察修订1；实际三别名都错误继承原id1的创立时间(固定合成时刻1760000000001)及修订2。无关id3的原来源应该保留；旧 no-op body UPDATE 保持原事实。测试最后还要求 `UPDATE OR REPLACE` 同 alias跨ID碰撞同时退休被改变和被隐式删的旧metadata，初例在前一个断言已失败，后半未执行，不写成通过。

建议仅触发器声明改 `AFTER UPDATE ON notes`，保留 `WHEN OLD.id IS NOT NEW.id OR OLD.body IS NOT NEW.body` 真实值变化门及原删除/孤儿清理，不在old profile启动时自动迁移，更不回填历史。候选未合、未触真实DB，不能拿任意SQLite完整写权限攻击者当可信来源，但应阻正常旧两列表写法误继承。待C实际最终候选后原独立断言原样复验。

## 未验范围

仅实际SQLite软件、原受控Host、不启真实API/设备/用户档案/SDK；不是完整记忆来源展示、语义提炼、锁定、推断、项目分层或本人身份认证，不改变5.4/R7及3ffa首验。


## 精确修后独立复验

C 公开修候选 [abf14f1808d08e8f0e98d428017c6a987a3b9faf](https://github.com/weiyu199173/KouWen/tree/abf14f1808d08e8f0e98d428017c6a987a3b9faf)，tree **cdcde9e78a1843c03c9fa8bc2b5402c7ca309fbb**，session.py blob **656bb00cda51f3140f1127db3b8a93526245511e**，专用测试 blob **962745002acf6ac1a705307c9a8f72b67d5dedec**。实际源 diff 唯一生产行把 `AFTER UPDATE OF id,body ON notes` 改 `AFTER UPDATE ON notes`，仍保留真实 `WHEN OLD.id IS NOT NEW.id OR OLD.body IS NOT NEW.body` 检查，未新增程序调用、授权、自动迁移或推断。

以该精确新云checkout，实际从独立冻结 [789fcde8](https://github.com/weiyu199173/KouWen/blob/789fcde83fe2ec7dc2a60313dcfca1d0c59b480f/desktop/assistant/test_explicit_note_aliases_independent.py) 导出同 test blob 3ecb0ba91229858ddfb8c1a2c588120004e93015、未改任何断言，执行 `PYTHONDONTWRITEBYTECODE=1 python3 -B - -v < test_explicit_note_aliases_independent.py`，**1/1，0.030s，exit 0**（三个别名 subcase 均完成、非三项另累计）。每个真实虚构SQLite的两步旧ID ABA→新显式更正，创建时刻保持 unknown NULL、仅首个实证修订1；未变id3的来源/创建时刻和修订维持。随后旧SQL UPDATE OR REPLACE碰撞故意隐式删另一原id，两个受影响的metadata确实删除、无孤儿和继承，原notes的真实结果仍对应3、11。三种 alias 明确都通过。

再定向 `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_explicit_note_metadata.ExplicitNoteMetadataTests.test_legacy_rowid_alias_changes_cannot_reuse_another_notes_provenance -v`，**1/1，0.022s，exit 0**。C 对同修后树实际记录 52/52（原43+先8+修复专项1，1.263s），B 未重复其完整52（B此前独审原51/51，及独立真实三红和两项修后定向）。旧红保留、不用新测试替换旧失败；本片未修改实际用户档案，不声称能防直接任意篡改侧表/禁用SQLite触发器的数据库所有者，也不是sqlite数据具有加密或不可篡改证明。真实设备/API/用户资料0，正式记忆分层、本人体验/5.4/R7仍待验，各自提交与合并由主控审核。
