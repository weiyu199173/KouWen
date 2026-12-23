# 本机连续识别 QA：一次开麦 + 可核对阶段（2026-12-24）

此独立候选仅为不使用 Key/AI/电脑行动的本地连续识别测试，并非 Siri 式正式授权待命或跨模态操控验收。原 `af2cd8b97bfdaced3295e51d9f6001935b85a9bb` 在实际 Linux 本机由本人开启后返回 source_opened=true、source_reason=expired、local_complete_utterances=0、local_capture_joined=true、release_known=true、native_returned=true，真实模型/屏幕/输入为 0。本人报告未看见待命转聆听，点击无反应；未证明到底是备用唤醒命令未被接纳、状态缺失或其他条件，不能把开源当识别成功。此前严格 timed 真实 44.1k 两次在 arm 拒绝；本次 explicit ordered PCM 开源成功但仍未完成语句。

## 定向改动

- 无 KWS 的专属本机 QA：仍须本人显式打开原麦按钮；真实原 Capture + arm_sequence + Host on_open 受理后直接进入本地连续识别注意力。没有模拟唤醒、不再要求用户二次点球；正式唤醒契约不变，可选实际 KWS 路径仍只在本地声学及文本同意时唤醒。
- 原 30 个有效静音帧作为初始安全断点；有声、静音、封段、原0.9s尾静音、超长/过短、同源序号、一次源及原30s测试截止均未降低。首次开源、授权和待命阶段均非执行许可。真实控制的 timed/ClockMap 门独立。
- 原小球短标签、卡片显示本机确切 `麦已开·等音帧`、`麦已开·等安静`、`正在聆听`、`本机识别中`、`识别完成`、失败/过期；真实阶段计数由原源实际接受帧与decode回调产生。独立状态不冒称操控任务 phase；不新增确认。
- 只输出可审计的聚合计数以及固定原因：validFrames/voicedFrames/quietFrames、真实安静连续计数及gatePending/quietGatePasses、attentionAccepted、onsets/segments、decodeStarted/decodeAccepted/decodeActive、incompleteCount/incompleteReason、readerStage/retireReason。默认声音源无该诊断，独立明确启用；不记录PCM、原始采样值、ASR正文、声学ID、时间戳、Key、外部请求。仅原 Host 当时短字幕在本机RAM，关闭清理，不持久化/不发外部。
- 原 HTTP 仅本次允许声源启停/注意力，scope、系统输入、第三方工具、文字模型和历史/提醒操作仍拒。真实API原许可不可复用。

## 验证/退回

原 Host factory + 原真实受认证 loopback HTTP + 原 Capture 顺序源 + 锁版本机识别器，公开样音 44.1k 合成 driver 无 ADC/clock=0，听写开关一次后无第二注意力请求，先有声明过的有声帧使初始gate保持、确证真实安静后开门，两个公开完整段与原本机ASR结果相等，计数两次、独立关源一次、旧源/伪scope/未授权功能拒绝，SQLite未存稿。原 UI node 测试核一次开麦、两类等待、可说状态、识别、字幕、退出和无附加command。尚未真人复验，不代表真人识别已经通过。具体证据须保留实际候选树，勿用合成样音代替真实声音。

运行同一先前公开模型缓存及原生程序入口的 `--check-assets`（无麦/窗/模型）、本人明确确认后才由根协调 `--local-preview`。无需 Key 或 Node SDK；实际 30s 是本次QA限额而非正式持续待命产品。失败时按确切计数定位，不循环打开或修改设备配置；回退到既有独立候选不改变主线权限。CORE 最新正式 Siri/任务期保持唤醒/临时静音与完全关闭独立规则不改，本分支不合 main。
