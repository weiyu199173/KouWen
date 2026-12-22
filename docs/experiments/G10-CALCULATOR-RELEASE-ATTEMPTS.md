# G10 · 计算器接口释放异常时，不隐藏已经尝试的按键

基线：`8f127e2bd648860cd26195b929c06493214008ea`。实质变更是既有计算器调用的结果核验和宿主反馈，不新增设备调用、键鼠动作、自动重试或授权入口。

## 问题、改法和用户结果

Windows 计算器适配器在线程退出时通过 `Native.close()` 释放 COM。执行器以前在 `finally` 里让该异常覆盖整个结果。宿主收到空泛异常，虽然标记失败/未知，却把已尝试按键数默认写为 0，已读到预期显示和接口是否释放也无法区分。

现在释放抛异常时保留已尝试按键，明确给出「接口释放未确认」。宿主显示尝试次数，不将这些按键列为送达；若停止，更不能按收到请求宣称已停。新术语 `attemptedKeyCount` 是原生调用前锁存的尝试次数，旧 `submittedCount` 保留兼容。即使释放前已曾读到匹配显示（`displayMatchedBeforeRelease`），也不附最终结果或有效读回证明、不入核实结果档案，不报告已停止，不自动重试。错误详情固定，不泄露系统异常原文或按键内容。

原共享执行锁在关闭调用结束前仍由原任务持有；退出/异常后释放锁的机制不变。并未引入自动重放，也不为了验证释放再次尝试关闭。接口确实未释放、应用状态无法读取时，先由用户检查目标系统，不能据此宣称完成。

## 验证及边界

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest desktop.execution.test_calculator desktop.execution.test_editor_draft desktop.test_host desktop.test_timeline desktop.test_result_commit_crash desktop.test_result_marker_stop desktop.test_draft_receipt_consistency`：79 项通过。具体受控故障包括匹配读回后关闭失败、用户叫停后关闭失败、按钮调用先失败且关闭再失败、真实宿主调度和回执中 Stop 处于停止中而最终释放未知。每类只调用一次关闭，原锁仍阻挡关闭回调里企图启动的下一个独立任务，异常之后锁仍可供另一次人工请求使用。

输入和设备均为合成替身。覆盖生产执行器/宿主代码，不证明真实 Win/macOS 发生了释放错误、已经取得真实显示或完成安装。未触及 Windows/macOS 原生模块、网页、监视权限、确认卡或 D3 历史稿。
