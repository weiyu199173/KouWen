# G12/G10：跨窗口的最近结果与写锁内的手动停止

- 主线基线：`9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。
- 本组合的唯一候选父：G12 `89e53177068e4b935879c8f2670a88a95e1c340f`；接入 G10 `0007f80e4add8b3ae0b1be8d3836b182106c8688` 的停止代次补丁。两个来源分别直接基于同一主线。
- 实际入口是 Host 的文字命令、手动批准、停止与「上次结果」；所有测试输入、档案、回执和执行器都是自有固定夹具。

## 为什么必须合用

G12 从单次已提交快照读取最近代次。仅当当前窗口、该档案对象和路径、当前未知代次全部一致时，才用该窗口确有读回但保存失败的提示；不会用提示写入提醒或交给模型。G10 把当前任务的停止标记带进 SQLite 写锁检查。等到写锁时如果停止已经可见，就不做代次 UPDATE、不运行执行器，只返回本任务未启动。组合点在 `profile.begin_result_attempt(cancelled=cancel.is_set)`：继续使用 G12 捕获的档案和 G10 捕获的任务停止标记。

若停止晚于锁内检查，结果代次仍按已写入的状态处理：已提交的新「未知」不可回滚为旧「已核对」，也不能由旧窗口的临时提示代填。当前 UI 查询仍同时验证档案对象和路径；非查询走原业务入口。这不是给任务续办授权。没有改变审批、隐私、工具执行、重试或档案切换机制。没有新增 DB 字段。

## 对照结果

| 用例 | 仅 G12 | 仅 G10 | 合用 |
| --- | --- | --- | --- |
| A 已读回但保存失败；B 等 SQLite 写锁时手动停止 | 锁释放后仍 UPDATE，A 的代次改变 | 代次保留 | 代次、状态、正文逐项不变；发起窗口仍提示 A 未保存，另一窗口与真实新进程仅说未知 |
| A 留有未保存提示，另一窗口已经记录 B；下一任务等写锁时停止 | 仍 UPDATE，已入档 B 错成未知 | B 仍入档，但是 A 窗口误显示过时提示 | B 入档状态不变，两个窗口与真实新进程都读到 B |
| B 已提交新的未知代次但尚未调用执行器，随后停止 | 保守为未知 | A 窗口误显示旧的已核对提示 | 未知保留，所有窗口与新进程均不把旧 A 当作 B |

上述三个新用例中，停止或查询没有调用任何本机系统执行器、没有写入提醒、没有调用模型。已入档数据用显式批准的固定计算器替身生成；编辑器替身被调用会令测试失败。另留有上游对明确清除、跨档案隔离、查询中路径改变、进程中断的覆盖。

## 复验

新增组 Linux/CPython 3.12 连续 8 次共 24/24。仅 G12 有两个用例失败（6 个断言，含持久代次改变和发出了 UPDATE）；仅 G10 有两个用例实际返回旧提示而失败。组合后的 Host、SQLite、时间轴、记忆、提醒和回执相关组 116/116（含 3 个新用例），桌宠真实 Host 到虚拟 DOM 9/9，Node 虚拟页面相关测试 49/49。

```sh
python3 -B -m unittest desktop.test_result_state_composition desktop.test_result_hint_generation desktop.test_result_marker_stop desktop.test_latest_result_unknown desktop.test_result_commit_crash desktop.test_host desktop.test_timeline desktop.test_draft_receipt_consistency desktop.test_calculator_preflight desktop.assistant.test_session desktop.assistant.test_memory_commands desktop.assistant.test_memory_edit desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_host_reminder_by_name desktop.assistant.test_host_reminder_dedup desktop.assistant.test_host_reminder_reschedule
python3 -B -m desktop.pet.tests.check_local_reply_bubble
node --test desktop/pet/tests/*.cjs
```

限制：记录的是结果判定和持久代次，不是原生应用、全流程跨日恢复或任意运行中档案替换。合并产品前仍需主控在目标平台复验系统执行器的真实停止边界；未来若实现项目检查点，应继续将「查询已有证据」与「授予下一步操作」分开。
