# 小黑洞的本机普通话语音转文字

`LocalASR(model_dir).decode_pcm16(pcm)` 接收 16 kHz 单声道的有符号 PCM16 little-endian 原始字节。0.5 到 12 秒，最多 384,000 字节，不接收 WAV 容器。返回一段可编辑的文字；空串表示未识别有效文字。模型只作转写，不解释用户意图，不发出动作，不授予权限，也不负责停机。宿主先取得麦克风许可。单次听写释放设备后解码，唤醒模式在限时采集期间识别。当前单次听写诊断由用户核对后发送；不是正式持续语音入口。取消、过期或换会话后丢弃迟到的结果。

模型目录来自宿主受信、本机文件系统的安装/测试配置，而不是 HTTP 请求或对话输入。代码不会下载、安装依赖、捕获音频、发 HTTP、写录音/转写文件或打印日志；识别后清理 Python 暂用采样数组，不声称 native 运行时物理内存擦除。引擎惰性初始化；`validate()` 可在后台确认模型就绪，不读取麦克风。每个应用实例只维护一个不并发的解码器，长录音、模型文件校验错误或引擎异常均拒绝，不换云端。应用层无需且不应添加自动重试。

## 固定上游和打包边界

只接受 sherpa-onnx 2.0.4 的本机 CPU Zipformer2 CTC 与[官方中文 2025-04-01 INT8 固定模型](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/online-ctc/zipformer-ctc-models.html#sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01-chinese)。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| model.int8.onnx | 26,342,340 | `68c9c943840f7d9cf3e8a4970ba50f404feb5277f611fa82b7e72267786fa84a` |
| tokens.txt | 13,366 | `6fed8c6c248516f38e7faa19404b57413e8ce259f1cbc1fa4aebc86eac32fdfd` |

部署时，打包或开发环境应从已验证的官方工件准备上述两个解包文件和 `requirements-asr.txt` 中的依赖。[PyPI sherpa-onnx 2.0.4 文件](https://pypi.org/project/sherpa-onnx/2.0.4/#files)和[配套原生库](https://pypi.org/project/sherpa-onnx-core/2.0.4/#files)只能作为构建候选，依赖可获得不等于目标系统运行验收。产品运行不下载。源码未包含权重、引擎 wheel、合成素材或真实语音。模型源[固定训练 checkpoint 卡片](https://huggingface.co/csukuangfj/icefall-streaming-zipformer-small-ctc-zh-2025-04-01/blob/6768aa8b65bc68e128af2ee08a7142dd0abe4be4/README.md)标为 Apache-2.0，现有 ONNX 归档自身无 LICENSE/NOTICE；发安装包前须补齐转换及第三方归属审核，不能把代码许可视为权重许可证明。

## 复验

工程根用 `python -m unittest desktop.voice.test_local_asr -v` 跑输入边界、未配置/校验失败以及结果类型等回归。若已有该项目冻结的合成素材、原生模块依赖和两份模型文件，令 `XK_ASR_FIXTURES` 指向同时包含 `asr-model/` 和 `corpus/` 的本机测试目录，会额外逐个核验模型和 WAV 摘要并实测转写；没有素材则明确跳过，不伪造结果。

云端 Linux x64 / Python 3.12.16 / sherpa-onnx 2.0.4 / NumPy 2.3.5 的实际测试：直述“现在停止”、否定“不要现在停止”、引用“请在原文中查找现在停止这四个字”、普通问句“现在几点了”以及静音/合成噪声，六条符合既有原始转写。该次初始化约 790 ms，四条短合成讲话的纯转写约 41–87 ms；不含录音、设备初始化、等待用户、网络或执行。不是识别准确率、真机延迟、构建兼容性、长期麦克风权限或紧急停止证明。Windows 10/11、macOS 14 真机、有声环境、口音和识别错误都还要实测。

## 增量预览的验证方法

打开 `--voice-partials` 时，在明确唤醒后的指令阶段，VAD 确认至少四个有声帧并积累至少八个新帧后，将新增 PCM 送进独立的识别流。每帧 30 ms。复用同一个本地模型，每句创建新流，预览不补尾静音、不调用结束接口。识别器返回的整个假设替换上次临时文字，允许改口或撤回。整句结束后仍用原来的完整 PCM 独立解码，代价是额外 CPU 工作。慢设备上需复核采集队列是否溢出。

临时文字只通过已认证的本机状态接口展示，不进入时间轴、记忆、提醒或停止匹配。预览异常时停止本句预览，保留整句识别。采集失效则按原策略拒绝整句。

在安装了固定引擎的开发环境中，使用官方归档的模型目录，保留其中的 `test_wavs/0.wav` 与 `1.wav`，从仓库根目录执行以下命令。浏览器测试另需 Playwright 和可用的 Chromium。

```sh
XK_PREVIEW_MODEL=/path/to/asr-model python3 -m unittest -v desktop.voice.test_partials
CHROMIUM_BIN=/usr/bin/chromium python3 -m desktop.pet.tests.check_voice_partials
```

模型测试先核验官方样音，再检查句末前有多次非空结果、最终转写与关闭预览时一致。Host 联调使用真实识别器和模拟设备、模拟唤醒。浏览器测试使用可控的「停止」到「不要停止」修订。以上结果不能推算真人准确率或端到端显示延迟。
