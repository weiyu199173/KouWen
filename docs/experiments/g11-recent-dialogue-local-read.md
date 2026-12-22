# G08/G11 · 显式查看当前本机档案最近对话

基线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。这是查看现有已提交文字对话，不是新模型入口、语音播报、记忆写入、对话自动恢复、系统任务/权限续办，或一个档案内多项目支持。

## 可发现、可使用的入口

在现有桌宠本机文字框输入「你能做什么」，本机帮助会列出「查看最近对话」。输入该确切命令（允许原有末尾标点）才读取；普通提问如「如何使用查看最近对话这一功能？」仍走原逻辑。不新增按钮、网页权限或 HTTP 路径。没有配置模型也可使用，不把查询和查看到的文字追加到最近对话或记忆。原版会把命令当普通问答：离线无模型时查不到，有模型时调用后反而会挤掉部分原本想查看的历史。

## 数据边界

- 现有已绑定且通过验证的本机 Host 捕获当前 Assistant 和已打开档案的路径，新命令不接受目录、项目或其他文件路径。SQLite 使用 `mode=ro` 查询已提交的 `recent` 和 `chat_epoch`，按先后列出已有完整文字配对，最多两轮；不读取系统任务、草稿、明确记忆、待处理/失败/已撤回内容或独立档案。角色标签使用已有正文列，保持普通文本。
- 查看中档案变更则弃掉，查询快照后再核对 epoch；若另一个窗口已明确清空或提交了更新对话，此次旧结果不显示，不自动重读。边界为第二次已提交数据库读取，不承诺读取之后发生的未来清空会改变已看过的文字。原生重启后只能读仍在所选档案库中的已保存对话；不重放任何模型回复、操作或旧批准。模拟档案切换只是未来接线防线，当前没有新增切换界面。

## 实测

- 原版 4 个新产品对照都暴露缺口（6 处断言），修后新增共 7/7，6 次重复 42/42。相关 Host/SQLite/Stop/记忆/提醒等 126/126，已有虚拟 DOM 反馈 9/9。
- 真实授权回环 Host 确认文字撤回、失败输入均不显示，新进程可无模型重读。第二窗口的事务尚未提交只读旧已提交两轮；等对方确实提交后重新明确查看才出现新轮。真实明确清空后重启为空，明确保存的独立记忆留存，两份自有档案不混。读取过程中清空/切换导致本轮作废。所有输入是固定虚构数据，模型仅本机替身用于建立测试历史，没有调用真实模型、网络平台、播放器、麦克风、系统动作或用户电脑。
- 同一套虚构历史，实际 Host 回环 POST 至状态可见跑 9 次，2.9–10.7 ms，样本中位 8.9 ms。含测试的状态轮询，不是浏览器或目标机承诺。

```sh
python3 -B -m unittest desktop.test_recent_dialogue_review desktop.test_host desktop.test_local_reply_stop desktop.test_latest_result_unknown desktop.test_result_commit_crash desktop.assistant.test_session desktop.assistant.test_memory_list_review_fixture desktop.assistant.test_memory_commands desktop.assistant.test_memory_edit desktop.assistant.test_host_draft_reminder_reference desktop.assistant.test_host_reminder_dedup desktop.assistant.test_host_reminder_by_name desktop.assistant.test_host_reminder_reschedule desktop.assistant.test_external_text_policy
python3 -B -m desktop.pet.tests.check_local_reply_bubble
```
