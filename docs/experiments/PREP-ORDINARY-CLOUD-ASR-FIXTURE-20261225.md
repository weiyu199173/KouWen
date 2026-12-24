# 普通模式云端 ASR 全段 multipart 接缝（本机替身，2026-12-25）

## 决策和来源

用户 03 时明确：低性能本机需要把感知交外部模型，先突破普通云端路线，Live 留下一版；DeepSeek/原 DSH 仍为唯一主控。此片不是新的 Agent、模型语义、语音操作授权，或已开通云服务。外部实际音频、账户/Key、费用、接收方与有效期限必须另经本人明确授权。原真实 3ffa/a55 等冻结批次不变。

- DeepSeek 官方 [ASR guide](https://api-docs.deepseek.com/guides/asr/) / [API](https://api-docs.deepseek.com/api/asr/)：POST `/v1/tools/asr`，完整 multipart 文件 `file`，WAV/PCM 等输入规范，最大 8 MiB / 120 s，未提供流式 ASR。响应 request_id/text/duration_ms。所读文档说明每个请求时长向上取整秒；实际资费/真实 duration 容差与服务行为另验。不能把多次上传完整累积 WAV 称为流式。
- Freefall 固定源码 [5b2430c audio/stt.py](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/audio/stt.py) 的普通 DeepSeek 适配使用整 WAV multipart 请求；其累积 early transcript 与桌面 PTT 路径不是原生 WS token/audio stream。（以仓库固定 SHA 实际读取源码为准；如链接路径变化按 SHA 查原文件。）本片不抄其模型/调度器，不开 Live。
- 原 `desktop/voice/controller.py MAX_FRAMES=245`（7.35 s），原 30 ms mono PCM16LE/16k；不扩大端点。C 的 ordered frame fixture 只证回调接收序，不证物理 ADC 时刻、FIR 前史或实际待命前缓存。原实时中立适配 12927b50203b2252115b68e22a229d0fcca16e87 只作为共用 Activity/Transcript 的受控证据。

## 精确代码冻结

`08d88547a3568ec7a04808ec69be6a9bf08a85f1` / tree `4a277e81c743e651dae45342655177d7e60a4806`，本机等树 d79eaa17fb7895c91182c7649cc9c041ea63cc36，parent 上述中立适配。三新 blob：

| 文件 | blob |
|---|---|
| desktop/assistant/ordinary_asr.py | 9292293a72cb3b3925b9c4ca8a0f5fb6b1cbc4c6 |
| desktop/assistant/test_ordinary_asr.py | a16259d6258d305b2ae095828c5462be0b6f431b |
| desktop/qa/test_ordinary_asr_host.py | 836cef817997920fc56633e911a348b62b432c21 |

固定 `MemoryAsrHTTP` 只是内存 receiver，无 socket/真实 host/真实 Key，synthetic sentinel 不是真凭据；严格一个 canonical multipart file，WAV header/PCM 不含其他字段或文件路径。受托本机 immutable snapshot（完整和前缀不同），一次可选 ≥34 帧前缀，完整封段后旧暂稿不显示；最多 3 个 activity / 4 次不可退尝试 / 980 帧共 29.4s（含重复上传的前缀）/ 最多 32 秒逐请求向上取整合计。可选前缀给当前完整段留最坏情况额度。汇总 `uploadMs` 是上传素材时长，`roundedUploadSeconds` 是每次各自向上取整的保守本地额度；不是实付费用。未知/错误/断连/同 ID 重复拒并闭锁，不自动重试或回落本地指令 decoder；已送不能撤回远端，本片其实没有远端。只有当前 owner、源/epoch/activity/真正完整局部边界与独立 receipt 核验才能取得一次标准 Transcript 候选，原 Host 的已有 scope/turn 门仍另核。

## 实证与限制

`env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_asr desktop.qa.test_ordinary_asr_host desktop.assistant.test_realtime_perception desktop.qa.test_realtime_perception_host -q`

首次纯普通 13/13。首联合 27 中 1 红：旧本机 TLS 模型夹具仅认可固定的合成创作语句，测试另选了语句，真实替身 POST1/validated0/模型回执0；不是外部调用、不是通过。按既有测试 fixture 目标修正，最终 27/27 0.625s（普通13+原Host1+中立13）。B 独立 08d88547 同树 14/14 0.212s。Host 场里 *合成* trusted mark/complete receipt，经原 Host/真实临时 SQLite/私有 TLS 1M validated，0S/业务权限；原 locked SDK exchange 在此替身，非真实 SDK、云ASR、真实麦/屏/GUI/操作。无原音/密钥/用户档案。旧候选边界说明：本片没有实际 C 段收束与 PCM/时间绑定；其实际源接合另联合候选，并加强包序数一致及 witness 返回后绝对截止。不得将旧单片软件绿说成实际真人云端 ASR。
