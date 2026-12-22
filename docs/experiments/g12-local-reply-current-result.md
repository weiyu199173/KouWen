# G12 · 本机文字回复也要核对所引用的结果代次

候选基线为 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。独立用 `247c505ae507c45ab234219c5dc08e414df23469` 检查兼容，不合并、不修改其他分支。不同于 `89e5317` 的「上次结果」直接查询，以及 `247c505` 的手动停止/写锁组合；也不是 [#118](https://github.com/weiyu199173/xukong-kouwen/pull/118) 的跨天账本或 [#144](https://github.com/weiyu199173/xukong-kouwen/pull/144) 的恢复按钮。

## 实际问题与修复

同一档案的窗口甲收到一个普通本机文字命令，模型替身当时上下文里有已核实的 A。在回答返回前，窗口乙明确批准了新一轮操作并改变该档案的权威结果代次；新操作可以是未知，也可以完全和 A 同文。原来最终提交只检查 `chat_epoch`。结果代次变化不改变该值，旧回复仍能显示「完成」并写入 `recent` 两行。用真实新进程打开同一档案时，这份新写入的过期回复会重新进入模型上下文，虽然直接查「上次结果」已经能正确报告未知或新结果。

在既有 SQLite 事务读取本机结果的代次、状态和正文。只有本轮实际把已入档结果交给本机模型，才在已有的发布写锁中检查该代次仍为同一「已保存」。已变更时返回 stale，不显示旧文字、不写入最近对话、不重跑模型。无结果引用的普通本机聊天照常；档案乙的变动不影响档案甲。保留已有对话 epoch、手动 Stop、记忆/提醒授权和直接结果查询。不改数据库格式，不创建操作或继承批准。即使底层模型尚在运行，也没有越权调用新服务或替用户执行操作。

## 验证

四个新增用例全是自有虚构文本、已明确批准的内存计算器替身、可控的本机模型替身、真实 Host、真实 SQLite 及实际新进程。主线有两个用例失败（每个三处断言：旧 UI、两行 recent、重启模型上下文）；候选 4/4，通过 8 轮 32/32。正式 Host/本机回复、结果/暂停、对话、记忆、提醒与外部文字默认守卫等相关组 117/117，已有真实 Host 至虚拟 DOM 9/9。与 `247c505` 的合用对照 18/18；额外实证 B 已获批准但在 SQLite 写门前停止时不改结果代次，甲仍能完成引用有效 A 的回复。无真实系统应用、硬件、外网模型、执行重放或自动续办。事务检查点前已变更的结果使旧回复作废；不追溯删除历史上曾合法保存的对话，不把此修补视为真正的项目切换或跨天任务恢复。

```sh
python3 -B -m unittest desktop.test_result_context_publication desktop.test_host desktop.test_local_reply_stop desktop.test_latest_result_unknown desktop.test_result_commit_crash desktop.assistant.test_session desktop.assistant.test_memory_commands desktop.assistant.test_memory_edit desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_host_reminder_dedup desktop.assistant.test_host_reminder_by_name desktop.assistant.test_host_reminder_reschedule desktop.assistant.test_external_text_policy
python3 -B -m desktop.pet.tests.check_local_reply_bubble
```
