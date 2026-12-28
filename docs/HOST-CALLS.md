# 公开入口调用核对 · 2026-12-28

基线 `bf28a271869256a2b06810fd89e0effff4c6af06`。依据公开源码与隔离测试，冻结版差异见[恢复记录](STAGE9-RECOVERY.md)。以下命令与开关用于识别入口，不授予麦克风、真实外发或输入权限。

## 哪条链路实际相连

| 入口 | 可追踪的调用和限制 | 接下来的接入点 |
|---|---|---|
| README 中的 `python3 -m desktop.host --native` | [host.py](../desktop/host.py) 的 main 创建 Assistant、Host、make_server，调用 serve_native。配置 voice_model_dir 才走 configure_voice → VoiceController → mic.Capture 与 LocalASR，可选 LocalKWS。Linux 原生 dsh_text_only 拒绝此语音配置 | 旧本地路径不具备统一云语音。保留互斥，不能同时再开一个采集器 |
| [官方配对预览](../desktop/qa/native_official_companion_text.py) | main 创建 OfficialDesktopLink 与 CompanionHost。在 confirmed-one-official-voice-preview 下，wait_voice_provider → present_native_desktop_audio_approval → prepare_direct_audio_session → OrdinaryAudioWorker.start。点击前设备仍关闭 | 这里已有官方服务和一次完整转写，只允许一次获准交互。临时档案与 QA 进程不能改名当正式启动器 |
| [有序采集](../desktop/voice/continuous.py) | ContinuousSpeechSource._read_loop 使用原 Capture、顺序帧与 _DirectAudioLane，发布 proof 与 snapshot。[OrdinaryAudioWorker._run](../desktop/qa/native_ordinary_cloud_dsh.py) 绑定授权，复查来源，再由 OfficialDesktopAsrAccess.send_snapshot / take_final 返回受约束的终稿 | 官方配对授权 prefix_allowed=False。独立旧实验允许前缀，两者不能混算。新持续授权需绑定每个语段、期限、撤权及释放证据，不复用旧的一次性票据 |
| [任务交付](../desktop/assistant/continuous_voice.py) | _on_ordinary_direct_final → _accept_final。CompanionHost._ask_dsh_locked 仅接受受约束的新语音请求，reserve_official_voice 后交 Host._ask_dsh_locked → bind_voice_task → gateway.ask | 当前转写与 DSH 委托耦合。优先拆出终稿交付与 D 路会话预留边界，A/C 不提前预留或创建 Session。保留配对、年龄、撤权和请求去重 |
| [电脑引擎](../development/computer-engine-next/computer_engine/runtime) | AppComputerBinding 选模式，SpeechDelivery.emit 缓存旧模式，经 Ingress → OwnerComputerRoute → ComputerSession.receive → VoiceRuntime.transcript → session.start。WindowsOwnerMicrophone 使用 NativeMicPump。另一个入口 python3 -m desktop 调用 desktop.control.cli.main | 未发现默认 Host 直接接入这组类。需从同一 owner 取帧，首动作复用授权及读回。不能把文本再送到 start 重做首规划。候选帧租约与 ComputerSequence 仍在独立分支 |
| [桌宠反馈](../desktop/pet/web/task-briefing.js) | Host.snapshot 按 taskId、revision、turn 投影 dshTextTurn 和 dshNaturalTurn。plainCompleted 对原一次性官方语音仍要求 known、关麦与计数一致。pet.js 同时据此控制 Stop 可见性，orb-motion-contract.mjs 决定完成动作 | 新持续路径单独接入按任务核验的终态，保留旧一次性约束。不能只删关麦判断，否则可能隐藏其他活动任务的 Stop |

## 本轮改动及可复现范围

- `c73867b` 修复公开引擎的音频连续性。WebSocket 乱序或重复帧丢弃，前向跳号清残帧并取消普通 VAD 未封口语段。队列背压期间关麦再开不会处理旧批次余下事件。取消只撤回尚未交付的对应转写，不撤销已提交动作。原生无序号接口仍需上游提供丢帧信息。
- `c782a79` 改动上述官方配对预览和原云语音实验共用的采集通知。proof 和 snapshot 发布、停止时唤醒同一工作线程；保留 20 ms 超时复查。通知不携带 PCM，不代替凭据检查。未测真实耗时。
- 可分别 revert 对应提交回退；恢复正式运行仍按 R9 清单。没有启用新设备、增设常驻进程或把 QA 配置设为默认。

### 引擎

在 development/computer-engine-next 目录运行以下离线检查。UP 指向干净的 Freefall 9c899c04a16f013cac4e5ec325580dcf4c4253e4 检出，使用原有依赖。由仓库准备源码后从隔离目录运行，防止当前目录遮蔽准备好的包。

```bash
engine=$PWD
stage=$(mktemp -d)
export UP stage
python3 -B -c 'import os; from computer_engine.runtime import prepare_engine as p; p.UP=p.Path(os.environ["UP"]); p.prepare(p.Path(os.environ["stage"])/"engine")'
(cd "$stage" && HOME="$stage" PYTHONPATH="$stage/engine/src:$engine" python3 -B -m unittest discover -s "$engine/tests" -p '*regression.py')
```

本次 46/46，包括新增 5 项。原 41 项与冻结 67 项、独立候选 59 项各自有适用版本。

### 桌面

从仓库根目录运行。XK_VERIFIED_OFFICIAL_SPEECH_MODULES 指向隔离 node_modules 的绝对路径。探针按 [固定摘要](../desktop/qa/official_speech_provider_probe.mjs)核验三个 lib/index.js。复验 Node 24.22.3，@deepseek-ai 下 cordis 4.2.1，dsh-experimental-speech-to-text 与 dsh-speech-to-text-deepseek 0.3.0-rc.4，dsh-deepseek-auth、dsh-credentials、dsh-error、dsh-launch-environment 0.4.0-alpha.1。这仅是本地探针组合，不能代替正式锁文件。

```bash
python3 -B -m unittest -v desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_long_source desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_official_voice_pair desktop.qa.test_official_speech_source_probe desktop.voice.test_continuous
```

本次 43 项通过，2 项可选本地模型样本因未配置 XK_POINT_ASR_MODEL 跳过。使用合成音频和本地接收端，未对真实账号、云转写准确率、连续硬件释放或操作耗时作出结论。
