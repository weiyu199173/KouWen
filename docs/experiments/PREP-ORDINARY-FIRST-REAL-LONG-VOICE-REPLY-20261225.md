# 首次真人普通云端完整自然语句 → 原 DSH 文字答复（2026-12-25）

**已证有限闭环，不是 R7、2.2 全验收或电脑操作验收。** 真正真人试验的代码为
`e1b7db7821b5202cc15749e59001102338cffa11`，树
`8c9f528c578e7a0eb12efe769897d97fb12116b2`，主线证据登记基准
`ff7a41d3033f0d8be5a5f579d8e131053c7c6c5b`。用户明确另行同意本次新原音
与同一限定长句范围，本机掩码输入密钥，本人操作开麦；本人在约04:58:18回复
“OK”。主控实际收到进程正常退出码 **0**。未取得更细的答复正确性、自然度、
速度、视觉或长期使用评价；不保留真实目标、转写、答复文本、声音、Key、
请求身份、私人屏幕或账单。

## 本次真实聚合

| 原链路事实 | 实际观测 |
| --- | --- |
| 原独立新直开声源 | opened=true；source joined、释放已知、worker/group已知退出均 true |
| 原实际自动完整语段 | onset 1、segment 1、incomplete 0、实际硬封 50 quiet 帧，local decoder 0 |
| 官方 DeepSeek ASR | 2次实际POST、2次validated、HTTP200；累计436帧（含重复前缀，非实际纯发声长度），逐请求进整计量15秒 |
| 原最终语义受理 | complete_handed=true；原唯一 Host accepted 1、reply 1、failed 0 |
| 原锁版 DSH / 官方模型回执 | Messages attempted 1、validated 1、completed_text 1、Search 0 |
| 同一根受理与终态 | worker_completion=text、host accepted、failure none；本轮 actual relay direct |
| 电脑权限及效果 | screen 0、input 0；不读文件、不调用其他工具 |

上述两个 ASR 真实请求是一次可选累积暂稿、一次完整语段 WAV，不是原生实时
音频流。15秒为此批逐次进整本地计量（对应限额22秒之内），不是实际账单/
总费用或远端数据删除证明。真实用户的文本、内容准确程度及模型输出均未为档案
另取、另传或持久化。

## 此次相对时标（实际，不是额外回放）

worker 的同一相对起点：
proof 7523 ms，prefix taken 8536 → returned 10099 ms / caption 10100 ms，
final taken 20506 → returned 23067 ms，Host accepted 23068 → reply 28665 ms。
前缀收到至返回约1563 ms，末稿收到至返回约2561 ms，原Host受理至真实答复
约5597 ms。source 自身另一相对起点 lastVoiced 13651 → hardFinal 15147 ms，
相差1496 ms，实际 quiet count50。两个起点不同，不直接相减；
这些是本次收到帧/进程各阶段观测，不是物理ADC精确时刻，也不等于用户主观
感受到的全部延迟或普遍速度水平。

## 失败历史与范围边界

保留前两个真实失败：短档只有暂稿ASR成功但未形成完整末稿；旧长档已形成
完整末稿并提交原Host，却在 actual locked SDK 的 no-search
模型流准入前被拒（Messages0）。原 rc.4 实际无工具时省略 tools 属性，
独立修仅允许无Search profile 的 genuine absence / own[]，拒绝任何工具及
未知块。真实锁SDK自有127替身旧红转绿、原Search许可对照和30/30纯节点合同
另见 `PREP-ORDINARY-NO-SEARCH-LOCKED-SDK-FIX-20261225.md`。本档的 Exit0
是修后真人实际完整链路的新事实，而非将旧失败重写为成功。

这是**普通云端长句、单次明确直开麦、原DSH一轮纯文字答复**：19.98秒
保留语段上限、实际1.5秒静默自动收尾、可选一次约1.02秒累积暂稿、
实际最多60秒本机开麦、整批150秒，不续权、不重试、无Search/屏/输入。
不是持续待命任意多句、Siri式唤醒、全双工Live、真正流式ASR、完成后正常
声源释放与模型任务独立生命周期、多根并行、实际视觉/电脑操控/读回，
也不是跨设备兼容验收。如实保留这些未证项。本档不触发任何新的真API/设备，
后续真实测试仍需另确认其具体范围。
