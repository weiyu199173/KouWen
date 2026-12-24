# 普通云路线：固定 ASR wire 独立真实 127 TLS 验证（无真实外发）

本片复用 main `1e3560e1d2656d923ffe6cbe63086685325754a7/treef2e81bb0f645f04e1204343faaaa265a4e2514b4` 已验原源/ASR/DSH同一Host技术。用户明确要普通外部模型，Live下一版。尚未有本次原音实际外发授权，旧真人3ffa/a55等不变。不提供实际网络接收方、真实密钥、授权按钮/CLI，避免把本机fixture的许可当真实送声。这里只检验真实本地 TLS socket与固定官方 wire 形状：

- DeepSeek 官方 [ASR](https://api-docs.deepseek.com/guides/asr/) / [API](https://api-docs.deepseek.com/api/asr/) `POST /v1/tools/asr` Bearer 授权、整文件 multipart 单一 `file`。PCM16LE/16k/mono WAV、长度，响应 `request_id,text,duration_ms`。实际服务容差/错误和延迟未测。标准ASR不支撑原生流式；可选前缀是重复累积整个WAV并另计请求/时长，不能冒充真正流式。每次逐秒向上取整并非真实付费回执。与原 DSH model/search wire 独立额度，不退或自动重试。
- 唯一新 exact `LoopbackAsrHTTP` 需要实际自有 ThreadingHTTPServer 的原 TLS listener/socket identity、127.0.0.1 exact 地址与 accept 状态、证书 hostname 验证及 CERT_REQUIRED。任意端口数字/URL/其他地址/真实Key/关闭或换listener均不准。固定 synthetic sentinel 不是真凭据。HTTPConnection显式禁 auto_open，实际handshake后再核 exact snapshot/source epoch/owner/absolute deadline，不因撤回而自动重连。每个attempt一socket、最多4 handshake/POST，调用方原3活动/4尝试/980帧/32逐次进位秒，独立。严格 MIME/identity encoding/CL或chunked不混、≤8192字节，重定向/unknown status不追随、不转raw error，拒凭据raw或JSON归一后echo。Timer+轻量local watcher只在实际请求期间检查原同源全批 current，撤回或到期 shutdown 自己的socket，已发无法保证服务器取消/删除。关麦/旧epoch/过期禁止候选或原Host入场。
- 真实旧Key窗明确“不上传原音”。后续须另显式native勾选本人同意**此新开麦直接QA、初始安静后完整音频发DeepSeek**（否则保持严格物理wake后边界，ordered只证回调顺序非ADC；可能驱动初始缓冲，用户应知范围）、API可能处理保留训练评估/收费，[开放平台隐私](https://cdn.deepseek.com/policies/zh-CN/deepseek-open-platform-privacy-policy.html)，勿本人/他人隐私。此特殊直开QA不是正式Siri唤醒模式。Key由同一个新native masked输入仅在本机Python分别提供将来独立ASR+原DSH固定 relay，不由SDK/renderer/旧私有cap提取。第一真实批建议更小：1完整和至多1可选前缀、≤2 ASR/490帧14.7s/16逐次进整秒、1原DSH自然轮、不Search、不操作/屏幕/文件、不再确认跨任务。真实服务授权及实现另片。

## 精确冻结

首次实际 `75b265493a22f6da6e55fccb0d016206eb4d080c/tree9438bc1dcb9d2b21a8ab0858d38f6bc701933fbc`（本机977bad6463420fed5e718561eafa3d954b4d54a5）先A47/47，B13/13+numeric/fake-key1/1；随后A/B发现未知 watcher 清退真实边界：A用同私有TLS receiver等原local watcher callback进入受控barrier，真实 `first_status=200, first_drained=false, first_live=true, successor_status=200, actual_owned_receiver_calls=2, actual_external=0`；旧响应unknown清退却允许继任。旧树不可合。不是用户/真实provider事故。

最终 `370ee93e622896218a6f8ddbaa4ed7d429b38ae4/tree3ed55da8b7e3c9e5e2da3ce966da0992b150190a`（本机8a08343e2bc39da9d7bcc9df9638899ff62ad0c8等树），旧首为parent。仅5路径，3新增+2原fixture小接点；最终远端5blob均逐项读回核对：
- `desktop/assistant/ordinary_asr.py` 0fff8210946c0be0f008bf8e243c395155691b62
- `desktop/assistant/ordinary_asr_wire.py` be1350ec3117fd52ba22f89fdf9ce50005fbb0a3
- `desktop/assistant/ordinary_source_fixture.py` 0d762785927029ba9c5b7ace4b0d4b01834f33da
- `desktop/assistant/test_ordinary_asr_wire.py` d68e60d61fccd996c9b086d0f1de56f053f9a65d
- `desktop/qa/test_ordinary_source_wire.py` fdf0c619e21b61ccfa3bbf929e491daa2299884c

修只wire/test两文件：仅自己的旧 connection/socket身份，finally 检查 watcher 排空和socket fileno；仍未知即当前transport永久关闭、丢已读response、下次连接拒、原batch unknown不可重试/不退款，不尝试强退watcher或假称远端停止。即使watcher后来回来仍不恢复权限。真实Held socket测试也验证原 Capture 关麦导致只该连接本地退出。

## 证据

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_asr_wire desktop.qa.test_ordinary_source_wire desktop.assistant.test_ordinary_asr desktop.qa.test_ordinary_asr_host desktop.qa.test_ordinary_source_fixture desktop.assistant.test_realtime_perception desktop.qa.test_realtime_perception_host -q
```

A首8 wire，实际正常Content-Length在服务端close/EOF后又settimeout误判unknown（1红），修按已完整CL停止读取8/8；加入owned listener、no auto_open、cap/normalized sentinel（首负例拼错字符串，修测试不是削产品断言），原aktual 44.1k脚本Capture和原Host 2，13/13。主线等代码组合47/47 11.886s。B该树独立13/13 9.194s、额外1/1 .379s真实numeric only DNS/connect 127以及伪Key zero wire。随后上述实际unknown watcher红阻签，修后A新14/14 7.083s、最终联合48/48 12.303s exit0 0 skip：

- 自有TLS实际唯一POST，严格WAV真实bytes；伪path/method/field/header/Key、未获准/不当前、证书未信拒；handshake后撤回零POST；重定向/503/压缩/超长/矛盾CL/TE拒；实际chunked/UTF8合法；sentinel归一拒。
- 实际post reservation前后撤回，禁止HTTPConnection.auto_open使0实际request与不自动重连；socket body在途用户owner abort/固定截止能独立退；监听器关闭/每批最大4 handshake/POST；未知watcher held时已读response丢、安全拒后继，仅原1次私有receiver。
- 原44.1k软件Capture/FIR/VAD：同原source exact snapshot → 真实私有TLS prefix和完整WAV，实际两POST/两received原bytes，只有一个原DSH task rev1/1私有TLS模型替身 validated；0新增原电脑权限、0真实SDK/真实服务。
- 原16k软件Capture的原关麦命令时，真实私有ASR response body仍held，1.2s内源release及socket worker退出，ASR attempt1 validated0、DSH bound0、0fake model POST，不等该owned receiver release。非真人延迟或实际外部网络保证。

B 对最终370ee93e五blob逐一核；最终窄2/2（未知watcher拒后继及原Capture关麦held body实际退出），只重新验证受影响两项，不重复旧13+1。A旧watcher真红脚本实际0.937s。

原用户机、真实声学/ADC物理剪切、实际Key/API/费用、真实模型SDK、图像/系统输入/接管均未验。真实 ASR 仍完全禁用，下一步是独立本人新范围与真实轻量源准入，不能仅换成真实URL。
