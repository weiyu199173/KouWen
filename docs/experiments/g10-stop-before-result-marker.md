# G10 · 写结果代次前已停止，则不建立未知结果

基线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`，第一与第三核心。

- 实际 Host 输入虚构草稿、批准。另一个 SQLite 连接持有写锁，工人进入预记时发出 Stop，再释放锁。原版调用编辑器次数为零，却增加了结果代次。随后在新 Host 查询，先前已核实草稿变成未知。
- 手动 Stop 设置绑定本任务的 Event。取得 SQLite 写锁后，在 UPDATE 前读取停止位：已置位则不写、不调用执行器，回报已取消、本次未开始。Stop 若落在检查之后，仍可能留为 unknown。没有回写或恢复旧结果，不改变已清空、较新或既有未知记录；SQLite 原有跨窗串行和权限边界不变。
- 最新主线在 136 个相关 Git blob 核对后复现；四组固定时序中原版前三组失败，提交后保守分支通过。候选 20 轮共 80 组时序全部通过，编辑器调用 0。
- 执行 `python3 -m unittest desktop.test_result_marker_stop desktop.test_latest_result_unknown desktop.test_draft_receipt_consistency desktop.test_calculator_preflight desktop.test_result_commit_crash desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_session desktop.test_timeline desktop.test_host desktop.execution.test_editor_draft desktop.qa.check_local_validation_label desktop.grounding.test_order_pet_preview desktop.test_local_reply_stop desktop.voice.test_partials`：116 项，114 通过，2 项缺固定模型和测试音频。覆盖 REVIEW-K 已合入的回执、计算器前置、崩溃、跨窗口候选与撤回。
- 依 REVIEW-K 用真实任务回执喂给 `node --test desktop/pet/tests/*.cjs desktop/qa/check_order_pet_preview.cjs`：61/61，本机回环和虚拟 DOM。另测 5 个真实 Host 撤回状态、9 个气泡状态以及 5 个类型化拒绝、10 个正常状态、4 个异常对照。没有新发操作命令。Chromium 启动包装器的目标二进制不在环境，本轮没有实浏览器结论。
- 不保证已开窗口、已提交草稿、写标记后崩溃或 Stop 与 COMMIT 的竞态。无原生 Windows/macOS 编辑器、设备或真实个人数据。
