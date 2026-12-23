# 2.3 准备证据：同一采集源的真实本地语音草稿（2026-12-24）

**边界与恢复位置**：代码候选基线 `25ad5d1b8419ce8c64c2caf96f8c96b1a06c0b44`，独立提交
`321d7935667a85aaef7c19e0aa2c0592fd932e50`（tree
`18411e9d041ea2b7644c70500f3f1da717c08166`；
`experiment/timed-local-point-speech-20261224`）。
只增加 `desktop/dsh_visual/point_voice.py` 与 `test_point_voice.py`。
这不是已接入正式桌宠的新语音/指认入口；不改变 CORE、阶段验收、真实设备/模型授权，不改变默认启动。
2.2 / 2.3 / R7 原正式准入均未因本证据签核。回滚只撤上述两个新增文件及本记录即可；无档案迁移、第三方资产、持久化录音或依赖版本变更。

## 上游可复用事实（锁定 DSH 0.3.0-rc.4）

已读实际锁包，而非据社区功能介绍直接开权限：

- `dsh-experimental-voice-input-bundle/cordis.patch.yml`：默认 `auto`，
  `autoOrder=[deepseek-asr,sensevoice-local]`；有凭据时优先云端。不可将此 bundle 原样挂到当前本地听写入口。
- `dsh-experimental-api-speech-to-text/README.zh.md`：受认证 Web Remote
  接收完整的规范化 16k 单声道 PCM16 WAV/base64，非本轮要求的源时钟连续采集。
  `dsh-experimental-client-ui-voice-input/src/client/audio.ts`：浏览器
  MediaRecorder/getUserMedia 管线，没有现有原生 ADC、指针/画面源时钟绑定。
- `dsh-experimental-speech-to-text-sensevoice`：官方本机 SenseVoiceSmall INT8
  + Silero VAD，约239 MB 模型，受管串行 worker、准备/下载完整性和取消生命周期。
  后续优先复用此组件的 provider/模型准备和有限 worker 生命周期思路，
  不自动联网、不从正在进行的录音切换识别器。SDK-minimal 目前未挂这些插件。
- 当前已有 `desktop/voice/mic.py`：PortAudio 的真实采样时刻
  `inputBufferAdcTime` 与同源 `stream.time`（16k/48k 严格时序），不是回调到达时间。
  保留已有单 capture、30ms帧、有界队列、明确撤回、独立硬件释放回执。
  当前 `LocalASR` 自带已锁 Sherpa-ONNX 在线 Zipformer CTC 模型及
  `PartialStream`；正式听写保留仅唤醒后的临时字幕和独立完整最终解码。
  本轮用已有最终解码和同一 ADC 证据，不额外引入云 provider 或另一个读者。

参考官方来源：[DSH voice input](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/voice-input.md)、
[Sherpa 模型文档](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-ctc/zipformer-ctc-models.html)、
[python-sounddevice Stream 时钟](https://python-sounddevice.readthedocs.io/en/latest/api/streams.html)。
这些链接供来源复核；源码结论以本项目锁包为准。

## 实际接口与不扩权

仅在原、独立已获准的 `PointFeed.begin(app,task,live,present)` 产生精确 `PointTurn` 后，
本机语音 owner 可先预热原 `LocalASR.validate()`（应在硬件采集之前），构造
`PointSpeechReader(turn,asr)`。不得从 HTTP/模型/普通 VAD 建立 scope 或启用设备。

同一 owner 串行推进 `step(timeout)`，直接调用已有 `Capture.read_timed(scope)`；
原观察器与既有 `Utterances` 收到同样30ms PCM，停顿和采样边界必须一致，不可拼接缺帧，
不能利用识别返回时刻反填历史。最终识别非空时才交一个内存 `PointSpeechDraft`
（同 capture_id、utterance、origin 和实际 task/app/board/scope 对象），默认无判词，无图，
不会触发任务或输入。只在原 owner 已处理 Stop/改口/歧义并复核原授权后，
对**同一个草稿对象**调用 `resolve(draft,"read_only_reference",owner_current=...)`；
无重新铸造身份。返回仅原本机 read-only 判词收件，不是画面或操作成功；
原 PointTurn 与 Host 分别再检查时序配对、来源、页签和范围。

草稿本机路由窗口最长3秒，仍受原设备/指认范围寿命约束，不独立续权。
新有声帧（识别返回前或草稿审核中）、队列溢出/断帧、已失效或超期、普通起声、
明确 Stop/歧义/否决、旧身份均退休并拒绝判词；不自动解读新命令。
owner 应持续读帧至原结果寿命结束；旧 PointTurn 生成本地合成图后正常关闭，
此时仅可继续原 Capture 的无新授权监测，保持原私页已核实状态可读。
后起声/撤回使 Capture 原许可失效，原 Host 仍独立检查私图和任务身份。
`cancel()` 先阻断原 Capture 读取，退休原见证，硬件关闭/回执仍由原 owner 处理。
不得误把 cancel 当硬件已释放，不得用后续语音续许可。此处无模型调用、屏幕采样、
系统输入、真实任务 Stop 路由；后续接原 VoiceController 的 owner 和 Stop/改口路由，
不能让 ASR 或 label 自动判为 read-only。

## 本次真实本地 ASR 资产与结果

独立 Linux 云端，Python 3.12.16，`sherpa-onnx==2.0.4`、
`sherpa-onnx-core==2.0.4`、`numpy==2.3.5`（锁版本机测试，不改正式依赖）。
原项目 `LocalASR` 逐文件校验本地模型；此次从
[官方固定 release](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01.tar.bz2)
取包，在隔离环境校验：

| 文件 | SHA-256 |
|---|---|
| release tar.bz2 | b3b309f7ce4a737195fcc6963ea19b0653a7d3401580af5ae0d3e284cbb71f0b |
| model.int8.onnx | 68c9c943840f7d9cf3e8a4970ba50f404feb5277f611fa82b7e72267786fa84a |
| tokens.txt | 6fed8c6c248516f38e7faa19404b57413e8ce259f1cbc1fa4aebc86eac32fdfd |
| test_wavs/0.wav | 668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250 |
| test_wavs/1.wav | 30edbabea84ca4c076f5b43bb44495f436f6711319c32a200d3fc5c67c1fee1d |

[固定训练 checkpoint 卡](https://huggingface.co/csukuangfj/icefall-streaming-zipformer-small-ctc-zh-2025-04-01/raw/6768aa8b65bc68e128af2ee08a7142dd0abe4be4/README.md)
元数据为 Apache-2.0。此次 release tar 未含 LICENSE/NOTICE，公开样音可用作本地工程
校验并不等于可重新分发。本仓不复制权重、token文件、样音、样音私有转写、
外部训练数据或未经许可的资产。正式打包/分发时另核完整上游许可、NOTICE 与样音权利。

真实引擎预热的一次测量约 794ms；两段官方测试音（89,784 / 82,449 samples，
16k 单声道 PCM16）分别经原 VAD 成为 184,320 / 173,760 bytes 的完整段，
实际识别 27 / 26 字符，预热后一次 final 解码 167 / 168ms。
真实 draft 与独立解码**完全相同分段 PCM**的结果一致，未打印或记录正文。
第二段与整 WAV 的完整解码文本不同，故不能宣称相对全文准确率、固定命令词识别、
真实麦克风实时性、人的真实意图、任何实际电脑操控或真实模型效果。
硬件仅以已有 PortAudio 测试驱动替代，ADC 时钟按采样帧推进而非真实墙钟，
原 Capture 和原指认证据、序列、VAD、CPU ASR 均实际执行。独立人造确定性指认句
验证真实 PointTurn 可返回合成自有板原 before/after 双图，真实公开样音不声称
指认或授权；两段公开样音均走无判词/拒绝分支。现有 480ms 采集队列不放宽；
识别/审核过慢即降级拒绝，真实设备性能仍须另外测试。

## 验证与可复现

在仓根，手工为工程环境安装锁依赖与上述哈希文件；应用不得自行下载。
```sh
XK_POINT_ASR_MODEL=/path/to/verified/model \
XK_PREVIEW_MODEL=/path/to/verified/model \
python -m unittest -q desktop.dsh_visual.test_point_voice \
  desktop.voice.test_mic desktop.voice.test_partials \
  desktop.dsh_visual.test_point_sources desktop.dsh_visual.test_reference_evidence
```

- 19/19 新专项，含两段真实公开样音；冻结树连同原 Capture、原临时字幕、原 Host
  私页指认/证据共 76/76（28.5s）。没有公开样音目录则仅跳过固定音源真实ASR这一项；
  不应把跳过当真实识别通过。
- 负例：非同一草稿对象、相同可见值但替换 task、原 revision 改变、超期、页失去、
  缺 ADC、竞争读者取走静音帧、缓冲溢出、过长/过短、识别期间新起声与撤回、
  owner 检查时新的音帧、明确 Stop/纠正；均不产生许可。合成正例无自动 verdict、
  同一原始观察器结果关闭后的生命期与后续起声撤回核实。
- 不曾获取用户机器或真实麦克风/私人音频、录屏、系统输入、外部 API/Key，
  不曾写入主分支或启用正式能力。公开样音、模型文件留在隔离工程缓存，不入库。
- 下一小目标：原生 Linux 明确选择、默认关闭的本机听写入口，原 VoiceController
  启动/停止、局部字幕、草稿核对及手动填入路径，共享原短时权限/释放回执；
  仅虚构设备或公开音源工具验证，再由用户明确真实设备测试范围，不能先开放麦克风。
  继续原生授权身份、同屏/改口/停止、实际目标平台时钟及完整闭环验证，
  不把本轮隔离构件、Linux 草稿或虚拟音源误签为正式 Win/mac 验收。
