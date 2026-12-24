# 普通云端模式首轮真人 API 实际验证（2026-12-25 UTC+08）

**范围与结论：** 负责人04:14明确批准本次独立原音直开麦、初始缓冲风险、官方DeepSeek ASR最多2请求/16逐次计量秒、DSH一轮纯文字、无Search/屏/输入；本人本机掩码输入Key、实际确认及亲自点击。仅保存内容无关聚合，未读取或保存原音、转写、Key、私人屏幕，未披露实际主题或账单。不是待命唤醒或操控验证，2.2红、2.3黄、R7不变。

- 初次[冻结 c323038](https://github.com/weiyu199173/KouWen/tree/c32303815b551686b56e49b84d803d6d1e02b108)，tree d9d8d82，资产锁定/临时空间/direct gate均true，无设备/服务。04:16启动0.8s exit2，原launcher过早由GI导入Gtk4；本人真实本机原顺序复现 `Namespace Gdk is already loaded with version 4.0`，正确 `_prepare_native` 先行后 Gtk3/runner true。窗口前未进入新风险确认，0音/0API。定向修[冻结 f523e439](https://github.com/weiyu199173/KouWen/tree/f523e4392ca48fca3ecec0c5b888fa56f7ca3edd)，tree bd909b5；B独立5/5。
- 04:20 修后同机独立新checkout精确SHA/tree、原始锁文件与旧受控SDK完全相同，资产检查均true。实际新本机授权窗口通过，本人开麦。04:22本人反馈一直显示“本次已结束”、话未说完，后明确本人只点一次开麦。窗口保留至150s批期限，进程正常回收但退出2。首个官方ASR实际HTTP200，validated1，原34帧≈1.02秒、向上计量2秒，**仅提前暂稿成功，不是完整指令或真正任务成功**。未观察实际字幕内容、服务计费金额/延迟。

固定聚合（无原文）：

```json
{"native_returned":true,"source_opened":true,"source_joined":true,"release_known":true,"worker_groups_inactive":true,"audio_worker_joined":true,"audio":{"source_proof_bound":true,"asr_created":true,"complete_handed_to_original_host":false,"audio_worker_failure":"audio_scope_retired","audio_worker_exited":true,"asr":{"attempts":1,"validated":1,"uploadFrames":34,"roundedUploadSeconds":2,"retired":true,"failureReason":null,"lastHttpStatus":200,"skippedPrefixBeforePost":0,"connectionAttempts":1,"postAttempts":1,"drained":true,"officialEndpoint":true}},"raw_audio_post_attempts":1,"host_accepted_turns":0,"host_accepted_replies":0,"host_failed_replies":0,"real_model_wire":{"messages_attempted":0,"search_attempted":0,"messages_validated":0,"search_validated":0,"bound_turns":0,"completed_text":0,"completed_source_receipts":0,"unverified_source_receipts":0},"termination_diagnostics":{"schema":1,"batch_closed":true,"slots":[]},"screen":0,"input":0}
```

**下一步：** 查prefix已返回→本地末稿形成/接纳→语音scope退休各事件，复现原真实形态软件（例如过长、VAD、真实source期限、捕获失败与关麦路径），补固定内容无关的source/VAD/retirement计数，区分原声源故障、真实截止、有效末稿、过早退役，不能从本次 `audio_scope_retired` 推断具体根因或责怪用户。保原短暂稿不执行、唯一末稿及一次新许可、截止预算、停止/释放门；不放宽边界或自动重试。待独立通过并锁定新候选，另获明确本人新声音外发授权后重新实测。
