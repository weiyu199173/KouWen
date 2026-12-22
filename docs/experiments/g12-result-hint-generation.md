# G12 · 窗口暂存回执只解释同一档案的同一未知代次

基线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。第三核心，复用现有 Host「上次结果」，不是新项目系统、续办授权或记忆接口。

**原版。** 用两个实际 Host 和连接同一 SQLite 的两个 Assistant。A 读回真实执行器协议的虚构结果、保存故障；B 随后核实一份虚构编辑器草稿，或写入新结果、把结果标为未知、明确清除。A 的窗口内「已核对但未能保存」抢在档案查询前返回，永远盖过 B 的新状态。重开实例时则能看到正确档案。基线 5 组有 4 组失败，另 1 组是 A 肯定读回但同代次仍无法入档的正对照。

**候选。** A 只在本机读回通过、保存失败时在 RAM 保存档案对象、档案路径及结果代次，不保存结果正文或批准。仅结果查询在接收时快照档案对象及路径，并在开始查询和显示之前双重校验；普通消息仍按原路线调用当前 Host 的 handle，不捕获旧档案。现有只读查询从一条 SQLite SELECT 同读代次、状态及结果；仅同一档案对象/路径、该代次仍 unknown 才显示本机失败提示。新 B 的已核实/未知/清空优先；新进程、另一个窗口实例与独立档案不继承 RAM 提示。没有恢复旧记录、自动重复、模型接入、隐式写入或更改表。自然语言的弱结果引用仍执行原有拒绝规则；这个临时提示不是提醒、续办或持久化权限。

**复验。** 以下用虚构按键和编辑器驱动、真实 Host、真实 SQLite、两个同档案连接以及新启动的 Python 进程：

```sh
python3 -m unittest desktop.test_result_hint_generation desktop.test_latest_result_unknown desktop.test_draft_receipt_consistency desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_session desktop.test_host desktop.test_result_commit_crash desktop.test_local_reply_stop
python3 -m desktop.test_latest_result_unknown --fixture | node desktop/qa/check_result_query_projection.cjs
python3 -m desktop.pet.tests.check_local_reply_bubble
```

74/74 Python 通过，含旧入档 A 不回退、较新 B 草稿与已入档数值、较新未知、B 显式清除、相同代次的另一档案、实际新进程的重开查询；后两个投影验证零命令，另有 9 个气泡状态通过。另在同一 Assistant 读完旧档案、显示前暂停，只换其路径：上一版仍画旧 A，新版给出档案已变更，下一次查新 B；旧路径重新启动依然是 A，没有任何自动写入。此反例没有添加产品路径切换入口。本地模型替身未调用，没有产生隐式提醒。未操作真实编辑器或计算器。这里验证的是现有档案边界，不等于本项目已有可信的项目键或配置切换入口，也不承诺文件在应用运行期间被手工替换，或进程外强行来回切换路径时的行为。
