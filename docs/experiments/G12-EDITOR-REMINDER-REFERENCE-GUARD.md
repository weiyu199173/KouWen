# G12 · 已核实草稿后，指代提醒不套用档案旧结果

基线主线 `e56d874600a183a81d4884b2e1f1d7ddb839284d`。先前独立 QA 已在真实 Host＋SQLite 复现：刚读回新编辑器草稿，但「明早九点提醒我核对这个结果」会使用档案里更早的结果。这一小改动只负责澄清，不创建新来源类型或改原有句式。

## 变化与明确范围

- 主线已有 Host 独立读回检查通过，且得到的是未写入 `results` 的编辑器草稿时，记住一个本次 Host 内的布尔状态。普通文字或帮助不会刷新来源；另一个可引用的核实结果**成功入库**时清除该状态。没有额外保存草稿内容、编号、操作许可或结果本身。
- 只有 Assistant 的**原有提醒解析器实际找到结果指代，且原先会用既有结果替换**时，在这个状态下改为「请明确说要提醒哪件事」，不写提醒。已有句式、原校验顺序和已有去重逻辑不变。没有旧结果按原提示；未核实、拒绝或未进入操作均不产生新来源。
- 明确的提醒正文、改期、查询结果、原有可引用核实结果及其他文字路由不变。Host 忙或待授权时仍按原顺序拒绝新的文字请求。未添加数据库字段、迁移、时钟同步、自动动作或授权转发。

**不是跨重启来源跟踪。** 新 Host 不继承已核实草稿信息，也不继承操作许可。如果它只看到旧档案结果，仍按原来处理；不声称这时能识别原草稿。本改动只依据同一个 Host 看到的成功核实顺序，不为并行其他进程做持久来源排序。若未来需要跨启动/并行对齐，需另行设计无需复制草稿正文的可信来源关联。

## 验证

Linux 云端、CPython 3.12.16。用临时合成档案、真实 Host 文字路由、审批、工作线程和真实 SQLite。替换实际编辑器读回、兼容结果读回及测试时钟；不运行应用、麦克风、通知、网络或模型。这里的核实回执只验证 Host 路由，不冒充 Win/Mac 设备结果。

| 测试路径 | 结果 |
|---|---|
| 主线负对照，刚核实编辑器后的四种现有指代 | 四次未澄清，第一条实建旧结果提醒；按去重后三次显示已有 |
| 候选，保留旧结果且刚核实编辑器；含中间一次帮助 | 四种指代均要求明确正文，新增提醒 0 |
| 确认明确正文，查询、改期 | 一条精确提醒，能查询和改期；旧结果保持原样，草稿未写档案 |
| 未核实草稿、旧结果缺席、待审批或执行中 | 已有默认行为不变，无权限外操作 / 新数据 |
| 后续兼容结果通过核实并成功入库 | 对它的原结果指代提醒照常 |
| 新 Python 进程重新打开档案 | 拒绝旧审批；不知旧草稿来源，保持原有效果，不冒充跨次保护 |

```sh
python3 -m unittest -v \
  desktop.assistant.test_host_draft_reminder_reference \
  desktop.assistant.test_host_reminder_dedup \
  desktop.assistant.test_host_reminder_by_name \
  desktop.assistant.test_host_reminder_reschedule \
  desktop.test_host.HostTest.test_editor_decline_and_unverified_write \
  desktop.test_host.HostTest.test_editor_opt_in_required \
  desktop.test_host.HostTest.test_editor_scope_approval_and_receipt_do_not_store_draft \
  desktop.test_host.HostTest.test_unverified_result_not_recorded
```

6 项新增＋24 项原有＝**30/30**（5.003 秒，含多个本地子进程）。在原主线副本复跑新保护断言预期失败，抓到四种回退旧结果。若要保留前轮只读 QA 的负对照，仍须把“主线会写旧结果”的断言固定在原基线，不能与此改动一起当作新行为断言。只需回退 Host 与 Session 两处逻辑及本回归，不存在数据库降级动作。
