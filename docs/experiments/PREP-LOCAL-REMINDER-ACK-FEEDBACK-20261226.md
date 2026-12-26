# 4.5/4.6 准备：原到点提醒的确切关闭回执（不新增调度）

当前独立父 `29bbe316cd14bf2d3b6c06e1f1de1301957e0c3e`
tree `cfd4cf4705f188a0059e681cd6474dbda9ce9739`；核正式
`adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60` CORE、TASKS、START、
PROJECT-STATUS。用户与主控指定云端继续完善，不触本人机/真实模型、
不改默认、七阶段/验收、真实 DSH/权限或档案，不用旧临时档案候选。

## 官自动化直接复用，实际接线硬门不绕

[此前锁 SDK 官方 Schedule 隔离实证](PREP-DSH-OFFICIAL-SCHEDULE-20261224.md)
已走 rc.4 的真实 SDK / 官方持久 Schedule 三次启动、同一虚构会话、
2 次本机 POST（seed 1/恢复最新 1）、原 pause/delete/CAS、错过合并和
持久 inbox 回执；不是执行成功、正式自动化开关、真实跨重启许可或计费。

公开官方 0.4.0-alpha.1 tag
[e018ed8b99eca2bef24dcd5299146e4e9ab002c4](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4)
固定公开源码（与此前实际 AppImage 30555dc7 构建身份不混）：
- [Web/Desktop 共用 bundle](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/bundle/web-app/cordis.patch.yml)
  blob d39ec79d… L149–154, L518 附近，已有正式 Schedule Host 与 ui-schedule；
  [原官自动化客户端说明](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-schedule/README.zh.md)
  blob54e4cc48… L32–46, L62–68，已有自动化任务页、原会话关联、手动建、
  草稿/CAS、暂停/恢复、删除确认及原运行记录分页，队列/运行中锁修改，
  删除保留原会话/已投递消息，回执不等于模型或外部效果完成。本人可直接
  使用原版已有正式功能；不重复创建工作台/计划表/调度员。
- [Schedule 类型](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/schedule/schedule/src/types.ts)
  blob841c6650… L405–484，durable inbox receipt 与执行状态分离；
  [Schedule 服务](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/schedule/schedule/src/index.ts)
  blobf39103d0… L502–557 / L787–798，Host-wide catalog 含所有任务，
  `involvedSessionIds` 非独有原委托身份（创建、修改、目标皆可能），
  `view/history` 可按事先已核实精确 ScheduleId 读而不激活 Session。
  不能以全表、标题、当前会话标签、时间或这一列表猜配对归属/授权；
  本轮读取真实官 catalog/history 0。
- [官服务语义](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/schedule/schedule/README.md)
  blob4fe96c2f… L181–192，真实官投递可能已有副作用，跨崩溃写序有重复可能，
  `submit` 来源是实际持久 inbox 提交，不是只读状态接口。不可默认启用
  新来源、自动续旧委托、调用/暂停/删除真实官任务。

当前已证 P7 是零工具一轮，其专属官方 preset 的 allow=[]，原 pair 一轮
收尾；无可信同一原任务的真实 ScheduleId 创任务回执/后续正式官方 Peer。
已有原历史查询如实标 observing 为先前观察、当前未知、未自动重发
(`task-briefing.js::historyStatus`)；不另造历史。未来官任务创建和自动化
人话反馈只走原官同一经核的 Session + 独立时间/范围/费用/跨重启风险授权，
从真实官创建回执绑定 schedule id/项目/revision，仅按同一 id 读状态，
晚回/未知不借权、不声称真实发送/执行；正式原官工作台保留其安全删除/
暂停/当前历史。本轮全都没有扩张或真人验证，4.5/4.6 仍黄。

## 只修仍存在的原本机到点提醒

该卡不是已退役的独立任务详情/Hermes：真实29bbe原 `index.html`
的 `#reminder` 是 dock 内与 panel 分离的原卡，`CompanionHost.snapshot`
继承原 Host 实际 SQLite due[0]，原bridge状态→原pet.js drawReminder；
现 Linux native anchor 样式仍对这张卡定位。正式 P7 单轮文本和已证单句
语音不改；本卡只处理原**已存在**的本机到点提醒，不增加新提醒创建、
定时器、新消息或官调度任务。

实际旧红：原页面真实 pet.js + bridge.js、仅碰合成DOM/controlled HTTP
应答，在原卡收件未返回时本人两次 X 加一次稍后，旧代码发送3份 POST，
应仅1份在途。新保原 `ack_reminder` exact reminderId/displayedAt、
SQLite compare-and-set、原 `snooze_due_reminder` 更新及原HTTP入口；
双方共用原真实 `sendAcknowledged`，不改 Host/DB/模型/权限：
- X 在确定 response 前只请求一次，本机原有提醒仍显示；同时稍后不能
  发第二在途请求。原HTTP200且ok才显示确认关闭、等待原权威状态。
- 确切拒绝显示未关闭、本人可再明确操作；失联/超时/坏应答未确认，
  不乐观删除、不自动重发同一动作。同一当前卡上真正未在途后仍可
  明确选择**不同**操作，保原Chromium验收“未知稍后→本人主动X”，
  由原CAS处理同id/时间，不能通过旧回执关闭别的提醒。
- 原显示 occurrence 变化即换票，旧延迟应答不修改新卡/权限/泡，
  只有成功的原 Host snapshot 可实际替换显示；既有无row本地纯
  通知的X仍仅撤视觉。小X的原布局不改、状态复用原提醒卡、键盘及
  aria-disabled，同原已有稍后控制。无额外通知、模型、任务或调度器。

## 实际受控软件

```sh
python3 -B -m unittest desktop.qa.test_paired_reminder_ack \
  desktop.assistant.test_snooze_due_reminder \
  desktop.assistant.test_reminder_reschedule_question
node --test desktop/pet/tests/test_review_text_feedback.cjs \
  desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs
```

- 原未修 UI 同断言实测 0/1：`3 !== 1`，原真实 DOM/bridge 的通道
  请求计数，合成DOM无物理显示；修后3/3 .276s，涵盖接收/晚回/
  新卡、409/未知/无重复、同卡在途互斥与不同明确动作、无不可信输入。
- 原正式 paired Host 真实 私有127 HTTP + 真SQLite虚构两条提醒后，
  原X HTTP200、重复409不会删除下一条；第二条原稍后200实际更新，
  旧X409无法删同id的已改时间，新时间实际到达再明确X200；
  原本机 P7未消耗、模型/新委托/音频/设备0，错误凭证404不改变。
  原有跨连接同时ack/snooze原CAS与旧回执拒保持。实际 Python14/14
  5.565s、实际 Node166/166 1.243s，零跳过；git diff --check过。
- 未重跑旧真实 Chromium 实机、GTK/桌面/通知外观，不将DOM测试称
  为实机。下次本人明确联试可使用临时虚构的原本机到点提醒验证
  X一次/等待确认、暂停与非任务取消语义，不需启麦/API/另建官自动化。
  未创建任何真实本机/外部提醒或自动化、未恢复旧任务、未读取任何
  用户资料。

回退仅这批前端回执小片，不改变已存在的档案、原官自动化、原DB
规则、原P7/视觉设置包、原默认与权限。真实改口/视觉/官任务、跨重启
真实授权/R7颜色不变。
