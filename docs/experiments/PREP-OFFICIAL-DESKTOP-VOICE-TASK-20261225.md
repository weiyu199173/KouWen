# 正式官桌面首条自由语音候选（独立预备，2026-12-25）

基于稳定组合 bab658a6e2cf9f28c9c5acefd5ac3dc9c5af8a12，前置实际官方 ASR 复用专项 ffe1e2ff36920ed60a96952b2d1affeccd8b4015。原正式文字真实闭环与旧 SDK 真人语音证据均未改，不把二者拼成已经实现的官桌面真人语音闭环。

## 接线

原正式 native companion 新增与文字互斥的明确 voice preview flag。独立原音范围说明确认，**不输入、不读出、不复制 Key**；同一官方 Desktop profile/credential service。本人点麦前无录音，原 Capture/quiet/VAD（50 quiet 帧自动封段）只选一个完整 WAV、无暂稿，最多 666 帧/19.98s、一次 ASR、一次 DSH 文字委托，不读屏、不操作、不启工具，60s 本机/150s 整批原权限。驱动初始缓冲可能含点击前声音，非实际 ADC 时间保证。

ASR 专属本地同 pair HMAC/精确 source epoch/ordinal/audio hash/长度/期限；生产 Unix 对端核同启动进程组/UID，二进制 WAV 仅内存传输，官方原 SpeechToText 和 provider 实现通过实际官 auth 的限定 API-key official URL 候选，拒 account/fallback/错目标。官端发候选回执绝不能自行创建任务。原 Host 从已取 exact complete receipt 一次性受理真正 `source=voice` 本地任务，保原 task/rev/request 身份，actual known 麦源释放后方进入同 official session pair 的原模型委托。用户撤回、期限、未知态关闭不自动重试。

## 真实软件证据与边界

- 原合成 Capture 44.1k、实际 FIR/VAD/quiet 自动封一句，120 retained 帧（含自然暂停、50 quiet 实际端点）；本云最初真实 Unix 测试在 `socket(AF_UNIX,SOCK_STREAM)` 创建即 PermissionError（尚未连接、0官 HTTP/任务），不是产品/硬件故障。未绕过执行环境。
- 改为测试专用显式传输及官 session/model 回执替身，不是生产 fallback：两例 2/2 (1.672s)。正例实际锁版官 ASR service/provider，唯一 owned 127 HTTP multipart 核完整真实选段 WAV、合成转写；原 Host/实际 SQLite 真 voice task 同身份、麦源 known 释放后回执替身答复。负例实际同官 provider 收件后 abort，0原 Host 任务/模型。实际新官 session 创建、真实 Messages、真 Unix peer、本机 GUI 均未验。
- 纯协议与原包 Node 13/13；原 retained CAS、风险和文字回归另保。
- `OfficialVoiceUnixPair` 为后续仅虚构/owned 模块的真实 Unix paired QA，云平台明确无法创建 AF_UNIX，不能把跳过当通过或强行绕。它仍使用 session/answer 替身，不是完整官 Desktop 实物证据。

## 下一次测试的先决条件与命令

仅公共 exact SHA256 官模块、自有127，先：
```
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<已逐SRI及实际AppImage代码核的公共模块目录> \
 python3 -B -m unittest desktop.qa.test_native_official_voice_pair.OfficialVoicePair -v
XK_VERIFIED_OFFICIAL_SPEECH_MODULES=<同目录> \
 python3 -B -m unittest desktop.qa.test_native_official_voice_pair.OfficialVoiceUnixPair -v
```

再独立实际官 Desktop 空白 profile/owned HTTP 测 Preview.5 包加载及模块解析：确认现官方 SpeechToText 与 exact `@deepseek-ai/dsh-speech-to-text-deepseek@0.4.0-alpha.1` 可用，不能自动下载 SenseVoice/启新麦/改原官配置；同官方真实 session/controller events 与唯一原 Host task 闭环，Stop 和 unknown。缺服务/模块一律拒，不另起 SDK 或接新 Key。此次未执行此安装/运行。

正式候选命令（**尚待上述原官装载/Unix/合成真实官 session 核验及本人明确本次原音许可后，主控实际执行**；不是已准真人命令）：复用已登录同一官 AppImage/Home；正常退出旧官实例，安装审定的本地官方 Plugin Manager tarball，`python3 -m desktop.qa.native_official_companion_text --appimage <原官包> --official-dsh-home <同官配置> --existing-official-app-normally-exited --confirmed-one-official-voice-preview`，不加 `--submit-once`。新风险窗无 Key 框，必须本人明确同意、亲自点麦并自由说一句。真实外发成本/延迟/界面需单验。仍未实现连续待命/唤醒、第二句/改口、真实视操或 CORE R7。

### 独立审查后窄修：未知 Stop 不随退出重试

B 在原冻结 197c88abb0cfae5c71258994be1f668fa6b85473 用上述实际原 Host/源/官 ASR 合成夹具复现：已接纳 task 的首次共享 Stop 被拒，source 退役且本机 phase=error，但 `begin_shutdown()` 再次调用同一共享 revoke，原第二次成功，错误地转为 done（1 项红，0.863s；无真实服务/设备）。根因仅原 Host 正常 Natural 判定没有纳入新官 voice。

窄修保留同一 task 对象归属判断，仅将它纳入原 exact unknown-stop marker；自动退出/跨档选择不反复改写该未知结果。明确用户另一次同 task、同 revision Stop 仍可走原始核对，不代替新语句或自动重试。修后新官 voice 2/2（1.617s），与原官 voice 正反和已有 Natural 单/双根 5 Stop 对照联合 9/9（3.524s，无 skip）。仍未证明真官 Desktop/Unix/模型。
