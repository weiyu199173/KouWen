# G10 · 编辑器成功回执不能靠截断计数得出

基线 `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`（第一核心、第三核心）。改动位于实际 Host 处理已审批编辑器任务的终态。不是外部行动授权、桌面观察或模型服务接入。

- **反例。** 已批准一份虚构草稿；注入本机替身回执，保留正确的程序名、证据标签及 UTF-16 长度，只将 `submittedCount` 从 1 改为 2。原 Host 用裁剪为 1 的显示计数作为证据，界面误报已核实；同一 SQLite 档案重开后仍提示“已核对编辑器草稿”。只改为 `sent=False` 或 `stopConfirmed=True` 也可重现。没有启动真实编辑器。
- **做法。** 提交计数只接受精确整数 0/1，与原始布尔发送标志相符。未知或互相矛盾时对外返回 JSON null，不伪报 0 次。只接受明确已尝试打开、已启动、已核验初始空文档、只发送一次、本适配器未宣告停止的匹配成功回执。停止或不可用也不能与已核实证据冲突。Host 在等待生产适配器退出时收到晚到 Stop 不会改写已经完成的真实结果。原执行权限、操作次数和自动重试策略未变。
- **依据。** `desktop/execution/editor_draft.py` 的正常路径在单次系统调用前置 `sent=True/submittedCount=1`；准确读回后才设置 `evidence/length`；释放失败会删除这两个字段。此更改不宣称这个适配器此前会自己产生“2 次”。
- **复验。** `python3 -m unittest desktop.test_draft_receipt_consistency desktop.test_latest_result_unknown desktop.assistant.test_host_draft_reminder_reference desktop.test_local_clarify_label desktop.execution.test_editor_draft desktop.test_host`：Linux 托管环境 64/64 通过，包括真实 Host 命令、审批、档案、重开查询与假驱动。新增 17 组不一致回执在候选全部通过，原版违反其中 15 组至少一项断言（包括错误的次数显示，不是 15 次误报成功）；每个变体恰好调用一次替身，查询不会重试。`python3 -m desktop.pet.tests.check_local_reply_bubble`：9 个反馈场景通过（虚拟 DOM）。用例不把执行阶段通知本身当作成功。
- **局限。** 这是进程内受信任本机适配器与 Host 的功能契约，不是来源认证。无法证明提供整组错误但内部一致事实的驱动真的读过屏幕，也不能把试指版本变成执行许可。没有验证 Windows/macOS 原生装置；不更改旧档案、不回溯既存回执。后续客户端兼容应把次数 null 显示为未知，不能当零。
