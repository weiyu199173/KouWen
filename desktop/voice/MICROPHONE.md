# 本机麦克风适配器

这是 Windows/macOS 共用的 PortAudio 输入。没有语音上传、录音文件、常驻自动打开、全局音频流接管或云回退。只打开系统当前选择的默认输入设备；不会找别的麦克风，也不会改默认设备、绕过权限或打开独占设置。若系统配置的默认输入不是实物麦克风，应先在系统设置选择正确输入。

- 接入：用真实用户点击或明确开启语音的本机入口，启动工作线程，再调用 `Capture.start(authorized=True, cancelled=event)`。不要把网络请求、模型返回、历史偏好或仅显示“在听”当成麦克风许可。
- `read_chunk(0.2)` 返回 960 字节、小端 PCM16、16 kHz 单声道的 30 ms 帧，无帧则为 `None`。支持默认 44.1/48/96 kHz 等常见输入速率，本地低通后降采样，不改系统采样率。不支持或中途断开须明示。16 帧队列上限，输入丢帧、缓冲溢出或设备故障都放弃本次识别，不能提交半截指令。
- `arm_timed()` 的本地语音定时入口仅接受已审查的 16、44.1、48 kHz 采集格式；44.1 kHz 已有低通有理相位转换新增保守时间证明，不改变默认设备采样率。原 `arm_timed(pointing=True)` 仍仅 16/48 kHz。见[44.1 kHz 专项复核记录](../../docs/experiments/PREP-2.3-TIMED-44100-20261224.md)。缺时间、断帧、设备实际格式不一致仍拒绝，不回退读裸音频。
- 单次上限 30 秒。取消先设外部 Event，并对已有 Capture 调 `request_stop()`，立即停止交付/清空队列，然后工作线程调用 `close()` 释放设备。没有 Capture 句柄时，仍由外部 Event 拦住迟来的系统权限响应。已返回 PCM 不撤回，调用方也要在取消时清空自己的识别上下文。停止后的设备释放确认由工作线程返回；若系统阻塞或关闭失败，继续显示“正在停止/释放未确认”，不打开重叠会话。
- [sounddevice 官方安装说明](https://python-sounddevice.readthedocs.io/en/latest/installation.html) 列出 Windows/macOS 平台 wheel 自带 PortAudio。macOS 签名应用的 Info.plist 必须有清晰的 `NSMicrophoneUsageDescription`，沙盒打包还需检查对应录音 entitlement；Windows 按系统桌面应用麦克风权限。应用不代替用户授予系统权限。
- 从项目根目录：`python -m unittest desktop.voice.test_mic -v`。云端测试只替换 PortAudio 驱动，明确没打开实体麦克风。需在 Windows 10/11、macOS 14（Intel 与 Apple Silicon）走真实产品入口，验证开启权限、拒绝、暂停授权对话、拔设备、蓝牙切换、普通讲话与噪声，以及“关闭后系统麦克风标志消失”。尚未通过该真机门槛，暂不能称常驻语音功能已交付。
