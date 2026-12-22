# G07/G10：撤回迟到的本机文字建议

基线 `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。桌宠之前在思考时开启「停止任务」，本机文字模型没有 taskId，按钮发出的停止却被 Host 拒绝（HTTP 409）。在真 Host、真实 SQLite、真实回环 ChatEndpoint 协议上充当迟到答复的仅是合成替身：试主动停止、试关闭 Host，两例的旧答复都仍出现，且各写入两条最近对话。这不是系统工具执行问题。

候选仅在本机模型文本通路实际开始时下发临时回复编号。桌宠「撤回文字回复」只能撤回当下所见编号。旧编号、重复、跨类型和关闭后的请求不能操作更新的回复或改动桌面授权；页面重新加载须从 Host 读取当前号码，Host 重开不继承前一进程的号码。关闭 Host 会撤回尚未交付的本机文字回复。「撤回」不代表系统执行或模型计算已经停止：连接/模型可能继续，当前 Host 等在途请求结束才允许下一轮。既有外部替身、桌面批准及明确的本地提醒/记忆路由不改，不增持久表、重试或主动执行。

**落库边界** 取得 SQLite 写事务的锁并核对 `chat_epoch` 后，文字工作线程在 Host 内原子领走发布权，才可写 recent。Stop 先到：撤回立即确认，模型完成后不显示、不落库。发布先到：撤回编号已失效，Stop 不确认（409），不会对正在提交的结果说已撤回。Host 不持有自己的锁来等待 SQLite，额外的持锁对照验证 Stop 不阻塞：8 次本机回环 HTTP 的中位 1.28 ms、最大 1.55 ms，均无旧回复入档，不是产品 UI 或模型时延。没有承诺终止模型计算、撤销已交付答复或恢复批准。

| 对照 | 验证 |
| --- | --- |
| 停掉 A、纠正 B、迟到的 A | A 不显示不入档；B 启动时沿用新的编号，A 的 Stop 请求 409，仅 B 入档 |
| Host 关闭→打开同档案 B→放行旧 Host 的 A | A 迟到线程不能写入共享档案或影响 B |
| SQLite 写槽阻塞 / 已领到发布权但尚未落库 | 前者 Stop 200 且无写；后者 Stop 409，答复随后只写一次 |
| 产品桌宠脚本与回环桥接 | 5 个真实 Host 快照、按点击发精确编号、旧 HTTP 回应不影响 B，未创建其他命令 |
| G10、Host、提醒、记忆回归 | 90/90（含 5 个新用例；约 8.9 秒总测试时间，非产品时延） |

```sh
python -m unittest desktop.test_local_reply_stop desktop.test_host desktop.test_latest_result_unknown \
  desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_host_reminder_dedup \
  desktop.assistant.test_host_reminder_reschedule desktop.assistant.test_host_reminder_by_name \
  desktop.assistant.test_session desktop.assistant.test_memory_edit
python -m desktop.test_local_reply_stop --projection | node desktop/qa/check_local_reply_stop_projection.cjs
```

仅在 Linux / CPython 3.12 和 Node 的虚拟 DOM 验证。当前环境有 Chromium 包装脚本却缺可执行文件，未实测浏览器画面或窗口重载；用两个真实回环端点验证 Host，并单独用真实 JS 接收等同重载可取得的 Host 状态。无真实应用、麦克风、联网模型或真实用户数据。
